#!/usr/bin/env python3
"""Generate a deterministic review draft from retained Chromium license metadata."""
import argparse
import hashlib
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
LICENSE_NAMES = re.compile(r"^(license(?:\..*)?|copying(?:\..*)?|notice(?:\..*)?|copyright(?:\..*)?)$", re.I)


def inside(root, path):
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"license reference escapes source tree: {path}")
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="prepared Chromium src directory")
    parser.add_argument("output", type=Path, help="destination notice file")
    args = parser.parse_args()
    source = args.source.resolve()
    readmes = []
    license_paths = set()
    unresolved = []
    for directory, dirs, files in os.walk(source, followlinks=False):
        here = Path(directory)
        dirs[:] = sorted(d for d in dirs if d not in {"out", ".git", "tmp", ".host_tool_cache", "__pycache__"})
        for name in files:
            path = here / name
            if path.is_symlink():
                inside(source, path)
            if name == "README.chromium":
                readmes.append(path)
            if LICENSE_NAMES.match(name):
                license_paths.add(inside(source, path))
    readmes.sort()
    for readme in readmes:
        fields = [line.split(":", 1)[1].strip() for line in
                  readme.read_text(errors="replace").splitlines()
                  if line.startswith("License File:")]
        if not fields:
            if readme.relative_to(source).as_posix() != "build/internal/README.chromium":
                unresolved.append(f"{readme.relative_to(source)}: no License File field")
            continue
        for field in fields:
            candidate = source / field[2:] if field.startswith("//") else readme.parent / field
            candidate = inside(source, candidate)
            if not candidate.is_file():
                unresolved.append(f"{readme.relative_to(source)}: missing {field}")
            else:
                license_paths.add(candidate)
    # These fetched compiler/tool licenses are pinned separately from Chromium's
    # source tree and therefore must accompany the source-derived notice bundle.
    license_paths.update((ROOT / "LICENSE", ROOT / "NAIVEPROXY-LICENSE",
                          ROOT / "licenses/clang/LLVM-LICENSE.TXT",
                          ROOT / "licenses/gn/LICENSE"))
    sections = [
        "THIRD-PARTY NOTICES — REVIEW DRAFT\n",
        "Generated from the retained source tree's README.chromium metadata and license-like files.\n",
        "This is an inventory aid, not a legal completeness certification. Review every component,\n",
        "the prebuilt toolchain licenses, and Debian sysroot package obligations before distribution.\n",
        f"README.chromium records: {len(readmes)}\n",
        "\nCHROMIUM COMPONENT METADATA\n",
    ]
    for readme in readmes:
        sections.extend(("\n" + "=" * 78 + "\n",
                         str(readme.relative_to(source)) + "\n",
                         readme.read_text(errors="replace").rstrip() + "\n"))
    groups = {}
    for path in sorted(license_paths):
        if not path.is_file():
            unresolved.append(f"missing pinned tool license: {path}")
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        groups.setdefault(digest, {"paths": [], "data": data})["paths"].append(str(path))
    sections.append("\nLICENSE TEXTS\n")
    for digest, item in sorted(groups.items()):
        paths = item["paths"]
        labels = []
        for raw in paths:
            path = Path(raw)
            try:
                labels.append(path.relative_to(source).as_posix())
            except ValueError:
                labels.append("project/" + path.relative_to(ROOT).as_posix())
        labels.sort()
        sections.extend(("\n" + "=" * 78 + "\n",
                         "Source paths: " + ", ".join(labels) + "\n",
                         "SHA-256: " + digest + "\n\n",
                         item["data"].decode("utf-8", "replace").rstrip() + "\n"))
    sections.append("\nUNRESOLVED / MANUAL REVIEW\n")
    sections.append("- build/internal/README.chromium is Chromium build metadata without a License File field.\n")
    sections.append("- The minimized Debian sysroot archive contains only limited package copyright metadata; audit its package obligations separately.\n")
    sections.append("- Clang and GN licenses are included from the exact revisions pinned in UPSTREAM.lock.\n")
    sections.extend("- " + item + "\n" for item in sorted(set(unresolved)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(sections))
    print(f"{len(readmes)} README.chromium files; {len(license_paths)} license paths; "
          f"{len(groups)} unique license texts; {len(unresolved)} unresolved references; "
          f"wrote {args.output}")


if __name__ == "__main__":
    main()
