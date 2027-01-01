#!/usr/bin/env python3
"""Create a conservative, self-checking Foundation source snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

ROOT = Path(__file__).resolve().parent.parent
SYSROOT_DIRS = ("debian_bullseye_amd64-sysroot", "debian_bullseye_arm64-sysroot")
# Platform directories left out of the snapshot: Fuchsia, Android, iOS and Cronet
# build support, and mobile-only source directories. Each entry was removed in a
# scratch copy and the Linux build still generated, checked and built (2026-12-06).
# Sources that BUILD.gn files list unconditionally (e.g. BoringSSL's Fuchsia file) and
# build/config/{android,ios,cronet}, third_party/jni_zero (imported by .gni files)
# must stay: removing them breaks gn gen or ninja.
PLATFORM_DIRS = {
    "third_party": {"llvm-build"},  # compiler binaries: downloaded by extracted-build.sh
    ".": {"ios"},
    "base": {"android", "ios"},
    "base/allocator/partition_allocator/src/partition_alloc/partition_alloc_base": {"ios"},
    "base/test": {"android", "ios"},
    "base/version_info": {"android"},
    "build": {"fuchsia", "android", "ios"},
    "build/config": {"fuchsia"},
    "build/modules": {"android-x64", "android-arm64", "fuchsia", "android-x86", "android-arm"},
    "build/toolchain": {"fuchsia", "android", "ios"},
    "chrome": {"android"},
    "components/embedder_support": {"android", "ios"},
    "components/version_info": {"android"},
    "net": {"android"},
    "net/cookies": {"android"},
    "net/test": {"android"},
    "net/test/embedded_test_server": {"android"}
}


def records(root):
    result = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        here = Path(directory)
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        if here == root / "src":
            dirs[:] = [d for d in dirs if d != "out"]
        rel_here = here.relative_to(root / "src").as_posix() if root / "src" in (here, *here.parents) else None
        if rel_here in PLATFORM_DIRS:
            dirs[:] = [d for d in dirs if d not in PLATFORM_DIRS[rel_here]]
        if here == root / "src/build/linux":
            # Downloaded at build time by extracted-build.sh; never part of the snapshot.
            dirs[:] = [d for d in dirs if d not in SYSROOT_DIRS]
        if here == root:
            files = [f for f in files if f != "EXTRACTION.json"]
        for name in sorted(dirs + files):
            path = here / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                result[rel] = {"symlink": os.readlink(path)}
                if name in dirs:
                    dirs.remove(name)
            elif path.is_file():
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                result[rel] = {"sha256": digest.hexdigest(),
                               "executable": bool(path.stat().st_mode & stat.S_IXUSR)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory, never overwritten")
    args = parser.parse_args()
    tree = Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation")).resolve()
    destination = args.destination.resolve()
    if destination == tree or tree in destination.parents or destination in tree.parents:
        raise SystemExit("destination overlaps source tree")
    subprocess.run([str(ROOT / "tools/verify-source.py")],
                   env={**os.environ, "FOUNDATION_WORKTREE": str(tree)}, check=True)
    for config in ("Debug", "DebugStatic", "Release"):
        if not (tree / "src/out" / config / "args.gn").is_file():
            raise SystemExit(f"Missing validated {config} GN arguments")
    source = tree / "src"
    net_build = (source / "net/BUILD.gn").read_bytes()
    marker = b'\nexecutable("naive") {'
    if net_build.count(marker) != 1:
        raise SystemExit("NaïveProxy target shape changed; manual review required")
    offset = net_build.index(marker)
    if hashlib.sha256(net_build[offset:]).hexdigest() != "6c971c72bcb88513a34211361ad7e6fc8dd21869401e5105f544264713084bb8":
        raise SystemExit("NaïveProxy target changed; manual review required")
    destination.mkdir(parents=True, exist_ok=False)
    def ignore(directory, present):
        path = Path(directory).relative_to(source)
        skip = set()
        if path == Path('.'):
            skip |= {"out", "tmp", ".host_tool_cache"}
        if path == Path('build/linux'):
            skip.update(SYSROOT_DIRS)
        if path == Path('net/tools'):
            skip.add("naive")
        skip |= PLATFORM_DIRS.get(path.as_posix(), set())
        return skip & set(present)
    shutil.copytree(source, destination / "src", symlinks=True, ignore=ignore)
    # The exact reviewed target is last in this pinned BUILD.gn.
    (destination / "src/net/BUILD.gn").write_bytes(net_build[:offset] + b"\n")
    (destination / "config").mkdir()
    for config in ("Debug", "DebugStatic", "Release"):
        shutil.copy2(source / "out" / config / "args.gn", destination / "config" / f"{config}.gn")
    (destination / "tools").mkdir()
    for name in ("extract.py", "extracted-build.sh", "fetch-sysroot.sh", "verify-extraction.py",
                 "test.sh", "lock-value.py"):
        shutil.copy2(ROOT / "tools" / name, destination / "tools" / name)
    for name in ("LICENSE", "NAIVEPROXY-LICENSE", "UPSTREAM.lock", "THIRD_PARTY_NOTICES"):
        shutil.copy2(ROOT / name, destination / name)
    shutil.copytree(ROOT / "licenses", destination / "licenses")
    (destination / "EXTRACTION.json").write_text(json.dumps({
        "schema": 1, "excluded": [*["src/build/linux/" + d for d in SYSROOT_DIRS], *[f"src/{k}/{n}" for k, v in sorted(PLATFORM_DIRS.items()) for n in sorted(v)], "src/net/tools/naive", "src/out", "src/tmp", "src/.host_tool_cache"],
        "removed_target": "//net:naive (exact pinned target block)",
        "notice": "Experimental source snapshot. License inventory, security audit and host dependency pinning are incomplete.",
        "files": records(destination)}, sort_keys=True, indent=2) + "\n")
    print(f"Experimental snapshot created at {destination}; no existing source was removed")


if __name__ == "__main__":
    main()
