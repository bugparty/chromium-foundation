#!/usr/bin/env python3
"""Check pinned tracked source edits, Foundation overlay, and restored inputs."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
TREE = Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation")).resolve()
PATCHES = ("build/0001-enable-root-extra-deps.patch", "build/0002-gate-device-bound-key-dependency.patch",
           "build/0003-linux-file-path-watcher.patch", "build/0004-restore-libcxx-exceptions-rtti.patch",
           "build/0005-add-base-i18n-for-net-and-url.patch",
           "network/0001-restore-http-proxy-tunneling.patch",
           "network/0002-remove-rst-padding.patch")


def run(*args, **kwargs):
    return subprocess.check_output(args, **kwargs)


def main():
    expected_commit = subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                               str(ROOT / "UPSTREAM.lock"), "naiveproxy_commit"], text=True).strip()
    current = run("git", "-C", str(TREE), "rev-parse", "HEAD", text=True).strip()
    if current != expected_commit:
        raise SystemExit("source commit differs from lock")
    patches = [(ROOT / "patches" / p).read_bytes() for p in PATCHES]
    affected = set()
    for patch in patches:
        matches = re.findall(rb"^\+\+\+ b/(.+)$", patch, re.MULTILINE)
        if not matches:
            raise SystemExit("patch has no file paths")
        for raw in matches:
            path = PurePosixPath(os.fsdecode(raw))
            if path.is_absolute() or ".." in path.parts or path.parts[0] != "src":
                raise SystemExit(f"unsafe patch path: {path}")
            affected.add(str(path))
    changed = set(run("git", "-C", str(TREE), "diff", "--name-only", "-z", "HEAD", "--", "src").decode().split("\0")) - {""}
    if changed != affected:
        raise SystemExit(f"tracked source modifications mismatch: {sorted(changed ^ affected)}")
    with tempfile.TemporaryDirectory(prefix="foundation-patch-check-") as temp:
        root = Path(temp)
        for path in affected:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(run("git", "-C", str(TREE), "show", f"HEAD:{path}"))
        for patch in patches:
            subprocess.run(["git", "apply", "--no-index", "--"], cwd=root, input=patch, check=True)
        for path in affected:
            if (root / path).read_bytes() != (TREE / path).read_bytes():
                raise SystemExit(f"patched file differs: {path}")
    subprocess.run(["diff", "-qr", str(ROOT / "src/foundation"), str(TREE / "src/foundation")], check=True)
    for path in ("protobuf/LICENSE", "protobuf/README.chromium", "perfetto/LICENSE",
                 "perfetto/README.chromium", "compiler-rt/README.chromium", "compiler-rt/src/LICENSE.TXT"):
        if (ROOT / "src/third_party" / path).read_bytes() != (TREE / "src/third_party" / path).read_bytes():
            raise SystemExit(f"restored license differs: {path}")
    wanted = subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                      str(ROOT / "UPSTREAM.lock"), "icu_tree_sha256"], text=True).strip()
    actual = subprocess.check_output(["python3", str(ROOT / "tools/icu.py"), "digest",
                                      str(TREE / "src/third_party/icu")], text=True).strip()
    if actual != wanted:
        raise SystemExit("ICU digest mismatch")
    for relative, key in (("licenses/clang/LLVM-LICENSE.TXT", "clang_license_sha256"),
                          ("licenses/gn/LICENSE", "gn_license_sha256")):
        wanted = subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                          str(ROOT / "UPSTREAM.lock"), key], text=True).strip()
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != wanted:
            raise SystemExit(f"pinned tool license mismatch: {relative}")
    expected = subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                        str(ROOT / "UPSTREAM.lock"), "hsts_preload_sha256"], text=True).strip()
    actual = hashlib.sha256((TREE / "src/net/http/transport_security_state_static.json").read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit("HSTS input digest mismatch")
    sysroots = json.loads((TREE / "src/build/linux/sysroot_scripts/sysroots.json").read_text())
    for arch, key in (("amd64", "linux_sysroot_sha256"), ("arm64", "linux_sysroot_arm64_sha256")):
        pin = subprocess.check_output(["python3", str(ROOT / "tools/lock-value.py"),
                                       str(ROOT / "UPSTREAM.lock"), key], text=True).strip()
        if sysroots[f"bullseye_{arch}"]["Sha256Sum"] != pin:
            raise SystemExit(f"Linux {arch} sysroot digest differs from UPSTREAM.lock")
    with tempfile.TemporaryDirectory(prefix="foundation-notices-") as temp:
        generated = Path(temp) / "THIRD_PARTY_NOTICES"
        subprocess.run(["python3", str(ROOT / "tools/generate-third-party-notices.py"),
                        str(TREE / "src"), str(generated)], check=True)
        if generated.read_bytes() != (ROOT / "THIRD_PARTY_NOTICES").read_bytes():
            raise SystemExit("THIRD_PARTY_NOTICES does not match the pinned source closure")
    print("Pinned source, tracked patches, Foundation overlay, selected licenses, HSTS, ICU and Linux sysroot match")
    print("Untracked files and downloaded toolchain bytes are not comprehensively verified by this check")


if __name__ == "__main__":
    main()
