#!/usr/bin/env python3
"""Read one unique key from the data-only upstream lock file."""
import pathlib
import re
import sys

if len(sys.argv) != 3 or not re.fullmatch(r"[a-z0-9_]+", sys.argv[2]):
    raise SystemExit("usage: lock-value.py LOCK KEY")
items = []
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    if not line or line.startswith("#"):
        continue
    key, sep, value = line.partition("=")
    if not sep or not re.fullmatch(r"[a-z0-9_]+", key):
        raise SystemExit(f"invalid lock line: {line!r}")
    if key == sys.argv[2]:
        items.append(value)
if len(items) != 1:
    raise SystemExit(f"expected exactly one {sys.argv[2]} entry")
print(items[0])
