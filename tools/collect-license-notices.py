#!/usr/bin/env python3
"""Generate a review-only GN source-closure license evidence bundle."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
PREFIXES = ("//third_party/", "//base/third_party/", "//net/third_party/", "//buildtools/third_party/")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("configuration", choices=("debug", "release"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    tree = Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation"))
    src = tree / "src"
    out = "out/Debug" if args.configuration == "debug" else "out/Release"
    graph = json.loads(subprocess.check_output(
        [str(src / "gn/out/gn"), "desc", out, "*", "--format=json"], cwd=src))
    pending, seen, groups = ["//foundation:foundation_smoke_test"], set(), set()
    while pending:
        target = pending.pop()
        if target in seen:
            continue
        seen.add(target)
        if target not in graph:
            raise SystemExit(f"Missing GN target: {target}")
        node = graph[target]
        pending.extend(node.get("deps", []))
        for source in node.get("sources", []):
            for prefix in PREFIXES:
                if source.startswith(prefix):
                    groups.add(prefix[2:] + source[len(prefix):].split("/")[0])
    chunks = ["REVIEW-ONLY LICENSE EVIDENCE; NOT COMPLETE THIRD-PARTY NOTICES\n",
              f"Configuration: {args.configuration}; target: //foundation:foundation_smoke_test\n",
              "Based on GN-declared sources only; nested dependencies, generated inputs,\n"
              "toolchains, copied data and license obligations require manual audit.\n"]
    unresolved = []
    for group in sorted(groups):
        directory = src / group
        readme = directory / "README.chromium"
        if not readme.is_file():
            unresolved.append(f"{group}: missing README.chromium")
            continue
        text = readme.read_text(errors="replace")
        fields = [line for line in text.splitlines() if line.startswith("License File:")]
        if len(fields) != 1:
            unresolved.append(f"{group}: expected one License File field")
            continue
        name = fields[0].split(":", 1)[1].strip()
        candidate = (directory / name).resolve()
        if not candidate.is_relative_to(src.resolve()) or not candidate.is_file():
            unresolved.append(f"{group}: missing or unsafe declared license {name}")
            continue
        chunks += [f"\n{'=' * 72}\n{group}\n", text,
                   f"\n--- {candidate.relative_to(src.resolve())} ---\n",
                   candidate.read_text(errors="replace"), "\n"]
    chunks.append("\nUNRESOLVED\n" + ("\n".join(unresolved) if unresolved else "None at component-root level") + "\n")
    args.output.write_text("".join(chunks))
    print(f"{len(groups)} component roots; {len(unresolved)} unresolved; wrote {args.output}")
    if unresolved:
        for line in unresolved:
            print(line)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
