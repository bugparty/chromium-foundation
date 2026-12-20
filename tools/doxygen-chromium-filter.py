#!/usr/bin/env python3
"""Turn Chromium-style // comments into Doxygen //! comments.

Chromium documents public APIs with ordinary // comments. Doxygen only
treats ///, //!, /** and /*! as documentation, so this filter rewrites
full-line // comments before Doxygen parses a header. License banners,
TODOs, NOLINT markers and IWYU pragmas are left unchanged.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKIP = re.compile(
    r"^\s*//\s*("
    r"Copyright\b|"
    r"Use of this source code|"
    r"found in the LICENSE|"
    r"NOLINT|"
    r"IWYU pragma:|"
    r"TODO\b|"
    r"FIXME\b|"
    r"XXX\b"
    r")"
)


def convert(text: str) -> str:
    lines = []
    for line in text.splitlines(keepends=True):
        newline = ""
        body = line
        if body.endswith("\r\n"):
            newline = "\r\n"
            body = body[:-2]
        elif body.endswith("\n"):
            newline = "\n"
            body = body[:-1]
        match = re.match(r"^(\s*)//(.*)$", body)
        if (
            match
            and not SKIP.match(body)
            and not body.lstrip().startswith("///")
            and not body.lstrip().startswith("//!")
        ):
            indent, rest = match.group(1), match.group(2)
            # Chromium comments use <placeholders> and templates; keep them text.
            rest = rest.replace("\\", "\\\\").replace("<", r"\<").replace(">", r"\>")
            lines.append(f"{indent}//!{rest}{newline}")
        else:
            lines.append(line)
    return "".join(lines)


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("usage: doxygen-chromium-filter.py FILE\n")
        return 2
    path = Path(sys.argv[1])
    sys.stdout.write(convert(path.read_text(encoding="utf-8", errors="replace")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
