#!/usr/bin/env python3
"""Read-only upstream HEAD discovery. No installation, GitHub REST calls or pushes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")

def load_registry(path=ROOT / "upstreams" / "registry.json"):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schemaVersion") != 1:
        raise ValueError("unsupported registry schema")
    seen = set()
    for row in data["sources"]:
        if row["id"] in seen or not REPO.fullmatch(row["repo"]):
            raise ValueError("duplicate ID or invalid repository")
        seen.add(row["id"])
        if row["url"] != "https://github.com/" + row["repo"] + ".git":
            raise ValueError("noncanonical upstream URL")
        if row["status"] == "reference-only" and (row["mirror"] or row["redistributionApproved"]):
            raise ValueError("reference-only source must not be mirrored")
    return data["sources"]

def parse_head(stdout):
    for line in stdout.splitlines():
        fields = line.split("\t")
        if len(fields) == 2 and fields[1] == "HEAD" and SHA.fullmatch(fields[0]):
            return fields[0]
    raise ValueError("missing valid remote HEAD")

def check(row):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    try:
        result = subprocess.run(
            ["git", "-c", "credential.helper=", "ls-remote", row["url"], "HEAD"],
            capture_output=True, text=True, timeout=30, check=True, env=env,
            cwd=ROOT,
        )
        head = parse_head(result.stdout)
        return {"id": row["id"], "candidateHead": head, "approvedCommit": row["approvedCommit"],
                "status": "unchanged" if head == row["approvedCommit"] else "review-required"}
    except (subprocess.SubprocessError, OSError, ValueError):
        return {"id": row["id"], "status": "unavailable", "approvedCommit": row["approvedCommit"]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--source")
    args = parser.parse_args()
    rows = load_registry()
    if args.source:
        rows = [r for r in rows if r["id"] == args.source]
        if not rows:
            parser.error("unknown source")
    if args.validate_only:
        print(json.dumps({"valid": True, "count": len(rows)}))
        return 0
    plan_path = ROOT / "upstreams" / "collection.json"
    baseline = {}
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        baseline = {r["id"]: r["commit"] for r in plan["sources"] + plan["excluded"] if r.get("commit")}
    results = []
    for i, row in enumerate(rows):
        if i:
            time.sleep(2)
        # Compare against the reviewed collection pin, not an empty stable lock.
        result = check(dict(row, approvedCommit=baseline.get(row["id"], row["approvedCommit"])))
        result["collectionPin"] = result.pop("approvedCommit")
        results.append(result)
    print(json.dumps(results, indent=2))
    return int(any(r["status"] == "unavailable" for r in results))

if __name__ == "__main__":
    raise SystemExit(main())
