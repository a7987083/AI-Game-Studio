#!/usr/bin/env python3
"""Verify Git ZIP trees or collect pinned private source backups; never install."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"[0-9a-f]{40}")


def git_object(kind, data):
    return hashlib.sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()


def tree_hash(tree):
    rows = []
    for name, value in tree.items():
        directory = isinstance(value, dict)
        mode, digest = (b"40000", tree_hash(value)) if directory else value
        rows.append((name + (b"/" if directory else b""), mode + b" " + name + b"\0" + digest))
    return git_object(b"tree", b"".join(value for _, value in sorted(rows)))


def zip_tree(path):
    tree, roots, seen = {}, set(), set()
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            name = entry.filename.rstrip("/")
            parts = name.split("/")
            if not name or "\\" in name or any(p in ("", ".", "..") for p in parts) or ":" in parts[0]:
                raise ValueError("unsafe archive path")
            roots.add(parts[0])
            if entry.is_dir():
                continue
            if len(parts) < 2 or name in seen:
                raise ValueError("duplicate path or missing archive root")
            seen.add(name)
            mode = entry.external_attr >> 16
            git_mode = b"120000" if stat.S_ISLNK(mode) else b"100755" if mode & 0o111 else b"100644"
            node = tree
            for part in parts[1:-1]:
                node = node.setdefault(part.encode(), {})
                if not isinstance(node, dict):
                    raise ValueError("conflicting paths")
            key = parts[-1].encode()
            if key in node:
                raise ValueError("conflicting paths")
            node[key] = (git_mode, git_object(b"blob", archive.read(entry)))
    if len(roots) != 1 or not seen:
        raise ValueError("expected one nonempty archive root")
    return tree_hash(tree).hex(), len(seen)


def verify_zip(path, expected):
    actual, count = zip_tree(path)
    if actual != expected:
        raise ValueError(f"Git tree mismatch: {actual} != {expected}")
    return {"tree": actual, "files": count, "sha256": file_sha256(path)}


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(row, dest):
    repo, commit, expected = row["repo"], row["commit"], row["tree"]
    scope = row.get("scope", ".")
    source_id = row["id"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not HEX.fullmatch(commit) or not HEX.fullmatch(expected):
        raise ValueError("invalid source pin")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", source_id):
        raise ValueError("invalid source ID")
    if scope != "." and (not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", scope) or any(p in (".", "..") for p in PurePosixPath(scope).parts)):
        raise ValueError("invalid scope")
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"{source_id}-{commit}.zip"
    manifest = target.with_suffix(".json")
    if target.exists() or manifest.exists():
        raise FileExistsError("backup exists; refusing overwrite")
    with tempfile.TemporaryDirectory(prefix="studio-source-") as tmp:
        work = Path(tmp)
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "SystemRoot", "WINDIR", "TMP", "TEMP", "TMPDIR")}
        env.update(HOME=tmp, USERPROFILE=tmp, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
        def git(*args):
            return subprocess.run(["git", "-c", "credential.helper=", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", *args], cwd=work, env=env, check=True, timeout=300, stdout=subprocess.PIPE, text=True).stdout.strip()
        git("init", "--quiet", "--template=")
        git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", "--depth=1", f"https://github.com/{repo}.git", commit)
        if git("rev-parse", "FETCH_HEAD") != commit or git("rev-parse", f"{commit}^{{tree}}") != expected:
            raise ValueError("fetched revision/tree mismatch")
        selected = commit if scope == "." else f"{commit}:{scope}"
        selected_tree = expected if scope == "." else git("rev-parse", selected)
        if git("cat-file", "-t", selected_tree) != "tree":
            raise ValueError("scope is not a tree")
        output = work / "source.zip"
        git("archive", "--format=zip", f"--prefix={source_id}/", f"--output={output}", selected)
        evidence = verify_zip(output, selected_tree)
        info = {"id": source_id, "repo": repo, "commit": commit, "rootTree": expected, "scope": scope, **evidence, "redistributionApproved": False, "purpose": "private-source-backup"}
        # Exclusive creation avoids replacing an earlier backup even on a race.
        with target.open("xb") as stream, output.open("rb") as original:
            import shutil
            shutil.copyfileobj(original, stream)
        with manifest.open("x", encoding="utf-8") as stream:
            json.dump(info, stream, indent=2)
        return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("zip", type=Path)
    verify.add_argument("tree")
    fetch = sub.add_parser("collect")
    fetch.add_argument("source")
    fetch.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "verify":
        result = verify_zip(args.zip, args.tree)
    else:
        data = json.loads((ROOT / "audit" / "source-pins.json").read_text(encoding="utf-8"))
        row = next((r for r in data["sources"] if r["id"] == args.source), None)
        if row is None or row["id"] == "game-dev-skills":
            parser.error("unknown source or reference-only source")
        result = collect(row, args.dest)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
