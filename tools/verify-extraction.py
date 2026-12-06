#!/usr/bin/env python3
"""Verify a snapshot inputs and their hashes before building."""
import importlib.util
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent.parent
# The extractor is copied to the snapshot so that the same record function is used.
spec = importlib.util.spec_from_file_location("extract", root / "tools/extract.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
expected = json.loads((root / "EXTRACTION.json").read_text())
if expected.get("schema") != 1:
    raise SystemExit("Unsupported extraction manifest")
actual = module.records(root)
if actual != expected["files"]:
    changed = sorted(set(actual) ^ set(expected["files"]) |
                     {k for k in actual.keys() & expected["files"].keys()
                      if actual[k] != expected["files"][k]})
    raise SystemExit("Snapshot input mismatch: " + ", ".join(changed[:30]))
print(f"Verified {len(actual)} snapshot input entries")
