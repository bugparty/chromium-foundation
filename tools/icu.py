#!/usr/bin/env python3
"""Fetch the pinned ICU into a prepared tree, or print the digest of an installed copy.

Usage: tools/icu.py fetch SRC_DIR      (SRC_DIR is the prepared Chromium src/)
       tools/icu.py digest ICU_DIR

NaiveProxy removes third_party/icu. The pin (UPSTREAM.lock: icu_git_commit) must be the
revision in the tree's own DEPS; git checks the fetched objects against that commit id.
Only what a Linux build needs is installed, and UPSTREAM.lock's icu_tree_sha256 records
the digest of that subset so tools/verify-source.py can check it later.
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
URL = "https://chromium.googlesource.com/chromium/deps/icu.git"
FILES = ("BUILD.gn", "LICENSE", "README.chromium", "config.gni", "sources.gni", "version.gni",
         "common/icudtl.dat")
DIRS = ("scripts", "source/common", "source/i18n", "source/stubdata")


def lock(key):
    return subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                    str(ROOT / "UPSTREAM.lock"), key], text=True).strip()


def deps_commit(deps_text):
    found = re.search(r"/chromium/deps/icu\.git' \+ '@' \+ '([0-9a-f]{40})'", deps_text)
    if not found:
        raise SystemExit("DEPS has no ICU revision")
    return found.group(1)


def digest(directory):
    """SHA-256 over the path and content of every file of the installed subset."""
    directory = Path(directory)
    paths = [directory / f for f in FILES]
    for name in DIRS:
        for here, dirs, files in os.walk(directory / name):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            paths.extend(Path(here) / f for f in files)
    total = hashlib.sha256()
    for path in sorted(paths, key=lambda p: p.relative_to(directory).as_posix()):
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"ICU input is missing or not a regular file: {path}")
        content = hashlib.sha256(path.read_bytes()).hexdigest()
        total.update(f"{path.relative_to(directory).as_posix()}\0{content}\n".encode())
    return total.hexdigest()


def fetch(commit, destination):
    """Installs the subset of ICU at |commit| into |destination|."""
    destination = Path(destination)
    with tempfile.TemporaryDirectory(prefix="foundation-icu-") as temp:
        subprocess.run(["git", "init", "-q", temp], check=True)
        subprocess.run(["git", "-C", temp, "fetch", "-q", "--depth", "1", URL, commit], check=True)
        subprocess.run(["git", "-C", temp, "checkout", "-q", "--detach", "FETCH_HEAD"], check=True)
        source = Path(temp)
        for name in FILES:
            (destination / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, destination / name)
        for name in DIRS:
            shutil.copytree(source / name, destination / name)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("fetch", "digest"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "digest":
        print(digest(sys.argv[2]))
        return
    src = Path(sys.argv[2])
    commit = lock("icu_git_commit")
    if deps_commit((src / "DEPS").read_text()) != commit:
        raise SystemExit("icu_git_commit differs from the ICU revision in DEPS")
    destination = src / "third_party/icu"
    fetch(commit, destination)
    actual = digest(destination)
    if actual != lock("icu_tree_sha256"):
        raise SystemExit(f"ICU digest mismatch: {actual}")
    print(f"ICU {commit} installed and verified")


if __name__ == "__main__":
    main()
