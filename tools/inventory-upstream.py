#!/usr/bin/env python3
"""List downstream commit subjects and paths; classifications require review."""
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
repo = Path(os.environ.get("FOUNDATION_UPSTREAM_REPO", root / "references/naiveproxy"))
commit = "d04efe1ea4477c2db24a7d0e2f068b3bee931e45"

def git(*args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)

parents = git("rev-list", "--max-parents=0", commit).splitlines()
if len(parents) != 1:
    raise SystemExit("Expected a single import root")
base = parents[0]
print("# Upstream commit inventory (review pending)\n")
print(f"Import root: `{base}`; release commit: `{commit}`.")
print("Commit subjects express upstream intent, not an audited decision. "
      "Files and commit history are a review index, not a substitute for "
      "comparing the import with the complete Chromium archive.\n")
for sha in git("rev-list", "--reverse", f"{base}..{commit}").splitlines():
    subject = git("show", "-s", "--format=%s", sha).strip()
    paths = git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).splitlines()
    print(f"## `{sha}` {subject}\n")
    print("Files: " + (", ".join(f"`{p}`" for p in paths) if paths else "none"))
    print("\nClassification, decision, justification and validation: **pending review**.\n")
