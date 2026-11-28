#!/usr/bin/env python3
"""Build a pinned source-only preview. Never import or run upstream code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "upstreams" / "collection.json"
SHA = re.compile(r"[0-9a-f]{40}")
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MAX_BYTES = 64 * 1024 * 1024


def safe_path(value):
    return (
        isinstance(value, str) and bool(value)
        and not value.startswith("/") and "\\" not in value
        and all(part not in ("", ".", "..", ".git") and ":" not in part
                for part in value.split("/"))
    )


def validate_plan(plan):
    if plan.get("schemaVersion") != 1 or plan.get("kind") != "source-collection-preview":
        raise ValueError("unsupported collection plan")
    seen = set()
    for row in plan["sources"]:
        if not ID.fullmatch(row["id"]) or row["id"] in seen:
            raise ValueError("invalid or duplicate source ID")
        seen.add(row["id"])
        if not REPO.fullmatch(row["repo"]) or not SHA.fullmatch(row["commit"]) or not SHA.fullmatch(row["licenseBlob"]):
            raise ValueError("invalid source pin")
        if row["license"] not in ("MIT", "Apache-2.0"):
            raise ValueError("source license not approved for this preview")
        paths = row["paths"]
        if not paths or len(set(paths)) != len(paths) or not all(safe_path(p) for p in paths):
            raise ValueError("invalid source scope")
        if row.get("licenseEvidence") == "plugin-manifest":
            if row["repo"] != "openai/plugins" or row.get("scope") != "plugins/game-studio" or row["license"] != "MIT" or ".codex-plugin" not in paths:
                raise ValueError("invalid plugin license scope")
        elif "LICENSE" not in paths or row.get("scope"):
            raise ValueError("missing root license or unsupported scope")
        if row["license"] == "Apache-2.0" and row["id"] == "gamedev" and "NOTICE" not in paths:
            raise ValueError("required NOTICE missing")
    if not seen:
        raise ValueError("empty collection")
    if any(row["id"] in seen for row in plan["excluded"]):
        raise ValueError("excluded source included")


def extract_source(archive, destination, paths):
    with tarfile.open(archive, "r:") as bundle:
        seen = set()
        size = 0
        for member in bundle:
            name = member.name.rstrip("/")
            if not safe_path(name) or name in seen:
                raise ValueError("unsafe or duplicate archive member: " + name)
            seen.add(name)
            if not any(name == p or name.startswith(p + "/") for p in paths):
                raise ValueError("member outside reviewed scope: " + name)
            if not (member.isdir() or member.isfile()):
                raise ValueError("unsupported archive member: " + name)
            size += member.size
            if size > MAX_BYTES:
                raise ValueError("source archive exceeds size limit")
        bundle.extractall(destination, filter="data")


def collect(row, destination):
    with tempfile.TemporaryDirectory(prefix="skill-source-") as name:
        work = Path(name)
        env = {key: val for key, val in os.environ.items()
               if key in ("PATH", "SYSTEMROOT", "SystemRoot", "WINDIR", "TMP", "TEMP", "TMPDIR")}
        env.update(HOME=name, USERPROFILE=name, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                   GIT_LFS_SKIP_SMUDGE="1")
        def git(*args):
            return subprocess.run(
                ["git", "-c", "credential.helper=", "-c", "protocol.allow=never",
                 "-c", "protocol.https.allow=always", "-c", "core.hooksPath=" + os.devnull, *args],
                cwd=work, env=env, check=True, timeout=300,
                stdout=subprocess.PIPE, text=True,
            ).stdout.strip()
        git("init", "--quiet", "--template=")
        git("fetch", "--quiet", "--depth=1", "--no-tags", "--no-recurse-submodules",
            "https://github.com/" + row["repo"] + ".git", row["commit"])
        if git("rev-parse", "FETCH_HEAD") != row["commit"]:
            raise ValueError("commit mismatch")
        plugin = row.get("licenseEvidence") == "plugin-manifest"
        selected = "FETCH_HEAD:" + row["scope"] if plugin else "FETCH_HEAD"
        evidence = (row["scope"] + "/.codex-plugin/plugin.json") if plugin else "LICENSE"
        if git("rev-parse", "FETCH_HEAD:" + evidence) != row["licenseBlob"]:
            raise ValueError("reviewed license evidence changed")
        if plugin:
            metadata = json.loads(git("show", "FETCH_HEAD:" + evidence))
            if metadata.get("license") != "MIT" or metadata.get("author", {}).get("name") != "OpenAI":
                raise ValueError("unexpected plugin license or author")
        archive = work / "source.tar"
        git("archive", "--format=tar", "--output=" + str(archive), selected, "--", *row["paths"])
        destination.mkdir(parents=True, exist_ok=False)
        extract_source(archive, destination, row["paths"])
        if plugin:
            # Upstream manifest declares MIT, but no standalone copyright notice was supplied.
            # Keep the declaration verbatim and add a clearly identified reference, not a fabricated upstream notice.
            (destination / "LICENSE-REFERENCE.md").write_text(
                "OpenAI Game Studio (author: OpenAI, as declared in the preserved upstream plugin manifest).\n"
                "The upstream manifest declares MIT. No standalone upstream LICENSE was found at the pinned revision.\n"
                "MIT license terms: https://opensource.org/license/mit\n"
                "This reference is supplied by AI-Game-Studio; it is not an upstream copyright notice.\n"
                "Brand assets are excluded.\n\n" + (ROOT / "docs" / "MIT-terms.txt").read_text(encoding="utf-8"),
                encoding="utf-8")
        elif not (destination / "LICENSE").is_file():
            raise ValueError("LICENSE not present in archived scope")
        count = sum(1 for p in destination.rglob("*") if p.is_file() and p.name == "SKILL.md")
        if not count:
            raise ValueError("source contains no skill definitions")
        return count


def pack(bundle, target):
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(bundle.rglob("*")):
            if file.is_symlink():
                raise ValueError("unexpected symlink in bundle")
            if not file.is_file():
                continue
            member = zipfile.ZipInfo("AI-Game-Studio/" + file.relative_to(bundle).as_posix(),
                                     date_time=(2020, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = (stat.S_IFREG | (file.stat().st_mode & 0o777)) << 16
            member.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(member, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    validate_plan(plan)
    if args.validate_only:
        print("Collection plan valid:", len(plan["sources"]), "sources")
        return
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    bundle = out / "bundle"
    bundle.mkdir()
    manifest = dict(plan)
    manifest["sources"] = []
    for row in plan["sources"]:
        print("Collect:", row["id"], row["commit"], flush=True)
        count = collect(row, bundle / "sources" / row["id"])
        manifest["sources"].append(dict(row, skillFiles=count))
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (bundle / "README.md").write_text(
        "# AI-Game-Studio v0.1 source collection preview\n\n"
        "This is a source collection, not a tested universal AI installer. "
        "Each sources/<id> directory retains upstream paths and original license notices. "
        "Read the upstream README and SKILL.md; enable only the selected skill in a compatible client. "
        "Do not execute bundled scripts or use credentials until reviewed. Some demo assets, "
        "test fixtures and optional components are intentionally omitted; see manifest.json. "
        "No shared router, automatic paid generation, or verified game production capability is claimed.\n"
        "Six source collections are included. For the seventh, run python download-external.py or see EXTERNAL.md.\n",
        encoding="utf-8")
    (bundle / "download-external.py").write_bytes((ROOT / "scripts" / "download_external.py").read_bytes())
    (bundle / "EXTERNAL.md").write_bytes((ROOT / "docs" / "external-sources.md").read_bytes())
    target = out / "AI-Game-Studio-v0.1-source.zip"
    pack(bundle, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (out / "SHA256SUMS").write_text(digest + "  " + target.name + "\n", encoding="ascii")
    (out / "collection-id.txt").write_text(digest[:16] + "\n", encoding="ascii")
    print("Collection:", digest[:16], "sources:", len(manifest["sources"]))


if __name__ == "__main__":
    main()
