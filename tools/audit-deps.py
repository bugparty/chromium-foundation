#!/usr/bin/env python3
"""Audit the GN closure of the Foundation executable; this is not an extractor."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
TARGET = "//foundation:foundation_smoke_test"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("configuration", choices=("debug", "release"))
    args = parser.parse_args()
    tree = Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation"))
    src = tree / "src"
    out = "out/Debug" if args.configuration == "debug" else "out/Release"
    data = subprocess.check_output(
        [str(src / "gn/out/gn"), "desc", out, "*", "--format=json"], cwd=src)
    graph = json.loads(data)
    pending, seen, missing = [TARGET], set(), set()
    while pending:
        label = pending.pop()
        if label in seen:
            continue
        seen.add(label)
        if label not in graph:
            missing.add(label)
            continue
        pending.extend(graph[label].get("deps", []))
    if missing:
        raise SystemExit("GN graph contains unresolved labels: " + ", ".join(sorted(missing)))
    bad_targets = sorted(label for label in seen if label.split("(")[0] == "//net:naive"
                         or label.startswith("//net/tools/naive"))
    bad_sources = sorted({source for label in seen
                          for source in graph[label].get("sources", [])
                          if source.startswith("//net/tools/naive/")})
    print(f"{TARGET}: {len(seen)} targets in GN dependency closure")
    if bad_targets or bad_sources:
        print("NaïveProxy application targets:", bad_targets)
        print("NaïveProxy application sources:", bad_sources)
        return 1
    print("No NaïveProxy application target or source in the GN dependency closure")
    print("This is not a symbol audit or a complete extraction dependency inventory.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
