#!/usr/bin/env bash
# Installs one pinned Debian sysroot into a Chromium src directory, if it is not there yet.
# The digest in UPSTREAM.lock must match Chromium's own record in sysroots.json.
#
# Usage: tools/fetch-sysroot.sh SRC_DIR amd64|arm64
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $# -eq 2 ]] || { echo "Usage: $0 SRC_DIR amd64|arm64" >&2; exit 2; }
case $2 in
  amd64) key=linux_sysroot_sha256 ;;
  arm64) key=linux_sysroot_arm64_sha256 ;;
  *) echo "Usage: $0 SRC_DIR amd64|arm64" >&2; exit 2 ;;
esac
arch=$2
cd -- "$1"
[[ -d build/linux/debian_bullseye_$arch-sysroot ]] && exit 0
want=$(python3 "$root/tools/lock-value.py" "$root/UPSTREAM.lock" "$key")
python3 - "$want" "$arch" <<'PY'
import json, sys
with open("build/linux/sysroot_scripts/sysroots.json") as stream:
    actual = json.load(stream)["bullseye_" + sys.argv[2]]["Sha256Sum"]
if actual != sys.argv[1]:
    raise SystemExit(f"Pinned {sys.argv[2]} sysroot digest mismatch: {actual}")
PY
python3 build/linux/sysroot_scripts/install-sysroot.py --arch="$arch"
