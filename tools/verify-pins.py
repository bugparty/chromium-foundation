#!/usr/bin/env python3
"""Re-check every digest in UPSTREAM.lock and say where each one comes from.

AUTHORITATIVE = compared against a value the upstream project publishes
(Chromium DEPS, sysroots.json, Google Storage metadata). LOCAL = computed here
from downloaded bytes and only checks that the bytes did not change since the
pin was recorded. Prints one line per pin and a host-tool report. Needs network
unless --offline. Exit status is nonzero if any pin mismatches.
"""
import argparse, hashlib, json, os, platform, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--archive", type=Path, default=ROOT / "work/chromium-154.0.8037.49.tar.xz")
ap.add_argument("--worktree", type=Path, default=Path(os.environ.get("FOUNDATION_WORKTREE", ROOT / "work/foundation")))
ap.add_argument("--offline", action="store_true")
args = ap.parse_args()

lock = dict(l.strip().split("=", 1) for l in (ROOT / "UPSTREAM.lock").read_text().splitlines() if "=" in l and not l.startswith("#"))
repo = ROOT / "references/naiveproxy"
bad = 0

def report(name, kind, ok, detail):
    global bad
    bad += not ok
    print(f"{'OK  ' if ok else 'FAIL'} [{kind:13}] {name}: {detail}")

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

def git_show(rev_path):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{lock['naiveproxy_commit']}:{rev_path}"], text=True)

# Clang archive digest: published in the pinned DEPS.
deps = git_show("src/DEPS")
clang = lock["clang_revision"]
m = re.search(r"'object_name': 'Linux_x64/clang-" + re.escape(clang) + r"\.tar\.xz',\s*'sha256sum': '([0-9a-f]{64})'", deps)
report("clang archive sha256", "AUTHORITATIVE", bool(m) and m.group(1) == lock["clang_linux_x64_sha256"],
       "matches DEPS at the pinned NaïveProxy commit" if m else "not found in DEPS")
gm = re.search(r"'gn_version': 'git_revision:([0-9a-f]{40})'", deps)
report("gn revision", "AUTHORITATIVE", bool(gm) and gm.group(1) == lock["gn_revision"], "matches DEPS gn_version")
# ICU revision: published in DEPS. The digest of the installed subset is local.
icu = re.search(r"/chromium/deps/icu\.git' \+ '@' \+ '([0-9a-f]{40})'", deps)
report("icu revision", "AUTHORITATIVE", bool(icu) and icu.group(1) == lock["icu_git_commit"], "matches DEPS")
icu_dir = args.worktree / "src/third_party/icu"
got = subprocess.run(["python3", str(ROOT / "tools/icu.py"), "digest", str(icu_dir)], capture_output=True, text=True)
report("icu tree sha256", "LOCAL", got.stdout.strip() == lock["icu_tree_sha256"], "recomputed from the worktree")
# Sysroot digest: published in sysroots.json shipped in the source tree.
sr = args.worktree / "src/build/linux/sysroot_scripts/sysroots.json"
if sr.is_file():
    want = json.loads(sr.read_text())["bullseye_amd64"]["Sha256Sum"]
    report("sysroot sha256", "AUTHORITATIVE", want == lock["linux_sysroot_sha256"], "matches sysroots.json in the worktree")
    want = json.loads(sr.read_text())["bullseye_arm64"]["Sha256Sum"]
    report("arm64 sysroot sha256", "AUTHORITATIVE", want == lock["linux_sysroot_arm64_sha256"], "matches sysroots.json in the worktree")
else:
    report("sysroot sha256", "AUTHORITATIVE", False, f"{sr} not found")
# Chromium commit: published as a tag on Gitiles.
if not args.offline:
    url = f"https://chromium.googlesource.com/chromium/src/+/refs/tags/{lock['chromium_version']}?format=JSON"
    got = json.loads(urllib.request.urlopen(url, timeout=60).read().decode().split("\n", 1)[1])["commit"]
    report("chromium commit", "AUTHORITATIVE", got == lock["chromium_git_commit"], "matches the Chromium tag on Gitiles")
    req = urllib.request.Request(lock["chromium_source_url"], method="HEAD")
    hdr = urllib.request.urlopen(req, timeout=60).headers.get_all("x-goog-hash", [])
    md5 = next((v.split("md5=", 1)[1].split(",")[0].strip() for v in hdr if "md5=" in v), None)
    import base64
    report("chromium archive md5", "AUTHORITATIVE", md5 is not None and base64.b64decode(md5).hex() == lock["chromium_source_md5"],
           "matches Google Storage metadata (MD5 only; storage offers no stronger digest, no signature)")
# Chromium archive sha256: computed here once, so it only detects later change.
if args.archive.is_file():
    report("chromium archive sha256", "LOCAL", sha256(args.archive) == lock["chromium_source_sha256"], "recomputed from the local archive")
    hashlib_md5 = hashlib.md5(args.archive.read_bytes()).hexdigest() if args.archive.stat().st_size < (1 << 33) else None
    report("chromium archive md5 (bytes)", "AUTHORITATIVE", hashlib_md5 == lock["chromium_source_md5"], "local bytes match the published MD5")
else:
    report("chromium archive sha256", "LOCAL", False, f"{args.archive} missing")
# GN archive: CIPD gives no digest we could compare; recompute from a fresh download.
if not args.offline:
    data = urllib.request.urlopen(f"https://chrome-infra-packages.appspot.com/dl/gn/gn/linux-amd64/+/git_revision:{lock['gn_revision']}", timeout=120).read()
    report("gn archive sha256", "LOCAL", hashlib.sha256(data).hexdigest() == lock["gn_linux_x64_sha256"], "re-downloaded from CIPD; no upstream digest exists to compare")
hsts = args.worktree / "src/net/http/transport_security_state_static.json"
if hsts.is_file():
    report("hsts preload json sha256", "LOCAL", sha256(hsts) == lock["hsts_preload_sha256"], "recomputed from the worktree file")
else:
    print(f"SKIP [LOCAL        ] hsts preload json sha256: {hsts} not present in this worktree")
for key, fname in (("clang_license_sha256", "licenses/clang/LLVM-LICENSE.TXT"), ("gn_license_sha256", "licenses/gn/LICENSE")):
    report(fname, "LOCAL", sha256(ROOT / fname) == lock[key], "recomputed from the committed file")

print("\nHost tools used by the scripts (not pinned; recorded for comparison):")
def ver(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.splitlines()[0]
    except Exception as e:
        return f"unavailable ({e.__class__.__name__})"
for name, cmd in (("os", ["sh", "-c", ". /etc/os-release; echo $PRETTY_NAME"]), ("kernel", ["uname", "-r"]), ("glibc", ["ldd", "--version"]),
                  ("python3", ["python3", "--version"]), ("git", ["git", "--version"]), ("curl", ["curl", "--version"]),
                  ("openssl", ["openssl", "version"]), ("ninja", ["ninja", "--version"]), ("tar", ["tar", "--version"]),
                  ("unzip", ["unzip", "-v"]), ("pkg-config", ["pkg-config", "--version"]), ("ccache", ["ccache", "--version"])):
    print(f"  {name:10} {ver(cmd)}")
print(f"  cpu        {platform.machine()}, {os.cpu_count()} logical")
sys.exit(1 if bad else 0)
