#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
case ${1:-} in debug) out=Debug;; debug-static) out=DebugStatic;; release) out=Release;; *) echo "Usage: $0 debug|debug-static|release" >&2; exit 2;; esac
python3 "$root/tools/verify-extraction.py"
cd "$root/src"
# The pinned Clang is a build input and is not part of the snapshot. Download it by the
# digest in UPSTREAM.lock, as tools/bootstrap.sh does.
clang_dir=third_party/llvm-build/Release+Asserts
if [[ ! -x $clang_dir/bin/clang ]]; then
  lock="$root/UPSTREAM.lock"
  rev=$(python3 "$root/tools/lock-value.py" "$lock" clang_revision)
  want=$(python3 "$root/tools/lock-value.py" "$lock" clang_linux_x64_sha256)
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl --fail --location --retry 3 -o "$tmp/clang.tar.xz" "https://commondatastorage.googleapis.com/chromium-browser-clang/Linux_x64/clang-$rev.tar.xz"
  printf '%s  %s\n' "$want" "$tmp/clang.tar.xz" | sha256sum --check -
  mkdir -p "$clang_dir"
  tar -xJf "$tmp/clang.tar.xz" -C "$clang_dir"
  printf '%s\n' "$rev" > "$clang_dir/cr_build_revision"
fi
# The Debian sysroot is a build input and is not part of the snapshot (see
# docs/license-review.md). Fetch it by the digest pinned in UPSTREAM.lock.
sysroot_dir=build/linux/debian_bullseye_amd64-sysroot
if [[ ! -d $sysroot_dir ]]; then
  lock="$root/UPSTREAM.lock"
  want=$(python3 "$root/tools/lock-value.py" "$lock" linux_sysroot_sha256)
  arch=$(python3 "$root/tools/lock-value.py" "$lock" linux_sysroot_arch)
  python3 - "$want" <<'PY'
import json, sys
with open("build/linux/sysroot_scripts/sysroots.json") as stream:
    actual = json.load(stream)["bullseye_amd64"]["Sha256Sum"]
if actual != sys.argv[1]:
    raise SystemExit(f"Pinned sysroot digest mismatch: {actual}")
PY
  python3 build/linux/sysroot_scripts/install-sysroot.py --arch="$arch"
fi
gn_args=$(cat "$root/config/$out.gn")
case ${FOUNDATION_CCACHE:-0} in
  0) ;;
  1)
    command -v ccache >/dev/null || { echo 'FOUNDATION_CCACHE=1 requires ccache on PATH' >&2; exit 1; }
    gn_args+=$'\ncc_wrapper = "ccache"'
    ;;
  *) echo 'FOUNDATION_CCACHE must be 0 or 1' >&2; exit 2 ;;
esac
./gn/out/gn gen "out/$out" --args="$gn_args"
for target in foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test public_tls_test brp_probe structured_headers_test process_edge_test http_edge_test foundation_lib exceptions_test icu_test; do
  ./gn/out/gn check "out/$out" "//foundation:$target"
done
ninja -C "out/$out" foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test public_tls_test brp_probe structured_headers_test process_edge_test http_edge_test foundation_lib exceptions_test icu_test
