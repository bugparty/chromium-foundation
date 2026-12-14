#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
# A local clone (references/naiveproxy) is used when present; otherwise the public
# upstream repository is cloned. The pinned commit in UPSTREAM.lock is checked either way.
if [[ -d $root/references/naiveproxy ]]; then default_repo="$root/references/naiveproxy"; else default_repo=https://github.com/klzgrad/naiveproxy.git; fi
source_repo=${FOUNDATION_UPSTREAM_REPO:-$default_repo}
destination=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
lock="$root/UPSTREAM.lock"
commit=$(python3 "$root/tools/lock-value.py" "$lock" naiveproxy_commit)
clang_revision=$(python3 "$root/tools/lock-value.py" "$lock" clang_revision)
clang_sha=$(python3 "$root/tools/lock-value.py" "$lock" clang_linux_x64_sha256)
gn_revision=$(python3 "$root/tools/lock-value.py" "$lock" gn_revision)
gn_sha=$(python3 "$root/tools/lock-value.py" "$lock" gn_linux_x64_sha256)
chromium_commit=$(python3 "$root/tools/lock-value.py" "$lock" chromium_git_commit)
hsts_sha=$(python3 "$root/tools/lock-value.py" "$lock" hsts_preload_sha256)
sysroot_arch=$(python3 "$root/tools/lock-value.py" "$lock" linux_sysroot_arch)
sysroot_sha=$(python3 "$root/tools/lock-value.py" "$lock" linux_sysroot_sha256)
clang_license_sha=$(python3 "$root/tools/lock-value.py" "$lock" clang_license_sha256)
gn_license_sha=$(python3 "$root/tools/lock-value.py" "$lock" gn_license_sha256)
[[ $commit =~ ^[a-f0-9]{40}$ && $chromium_commit =~ ^[a-f0-9]{40}$ && $gn_revision =~ ^[a-f0-9]{40}$ && $gn_sha =~ ^[a-f0-9]{64}$ && $clang_sha =~ ^[a-f0-9]{64}$ && $hsts_sha =~ ^[a-f0-9]{64}$ && $sysroot_sha =~ ^[a-f0-9]{64}$ && $clang_license_sha =~ ^[a-f0-9]{64}$ && $gn_license_sha =~ ^[a-f0-9]{64}$ && $sysroot_arch == amd64 && $clang_revision =~ ^[a-zA-Z0-9._-]+$ ]] || { echo 'Invalid lock value' >&2; exit 1; }
for cmd in git curl sha256sum tar unzip python3 ninja pkg-config diff base64; do
  command -v "$cmd" >/dev/null || { echo "Missing prerequisite: $cmd" >&2; exit 1; }
done
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'Linux x86-64 required' >&2; exit 1; }
[[ ! -e $destination ]] || { echo "Refusing to overwrite $destination" >&2; exit 1; }
mkdir -p "$(dirname "$destination")"
staging=$(mktemp -d "$(dirname "$destination")/.foundation-stage.XXXXXXXX")
echo "Staging source at $staging; failed stages are retained for inspection."
git clone --no-checkout --no-hardlinks "$source_repo" "$staging/tree"
git -C "$staging/tree" checkout --detach "$commit"
[[ $(git -C "$staging/tree" rev-parse HEAD) == "$commit" ]]
git -C "$staging/tree" apply "$root/patches/build/0001-enable-root-extra-deps.patch"
git -C "$staging/tree" apply "$root/patches/build/0002-gate-device-bound-key-dependency.patch"
git -C "$staging/tree" apply "$root/patches/build/0003-linux-file-path-watcher.patch"
git -C "$staging/tree" apply "$root/patches/build/0004-restore-libcxx-exceptions-rtti.patch"
git -C "$staging/tree" apply "$root/patches/build/0005-add-base-i18n-for-net-and-url.patch"
git -C "$staging/tree" apply "$root/patches/network/0001-restore-http-proxy-tunneling.patch"
git -C "$staging/tree" apply "$root/patches/network/0002-remove-rst-padding.patch"
cp -a "$root/src/foundation" "$staging/tree/src/"
# Restore the original Chromium license metadata omitted by the reduced tree.
for component in protobuf perfetto; do
  for name in LICENSE README.chromium; do
    target="$staging/tree/src/third_party/$component/$name"
    [[ ! -e $target ]] || { echo "Refusing to overwrite $target" >&2; exit 1; }
    cp "$root/src/third_party/$component/$name" "$target"
  done
done
for name in README.chromium src/LICENSE.TXT; do
  target="$staging/tree/src/third_party/compiler-rt/$name"
  [[ ! -e $target ]] || { echo "Refusing to overwrite $target" >&2; exit 1; }
  cp "$root/src/third_party/compiler-rt/$name" "$target"
done
cd "$staging/tree/src"
# NaïveProxy omits ICU. Fetch the revision its DEPS pins.
python3 "$root/tools/icu.py" fetch "$staging/tree/src"
# NaïveProxy omits the Chromium HSTS preload input. Pin its exact revision and
# verify the recorded content digest; this is not an archive-wide checksum.
curl --fail --location --retry 3 -o "$staging/hsts.b64" "https://chromium.googlesource.com/chromium/src/+/$chromium_commit/net/http/transport_security_state_static.json?format=TEXT"
base64 -d "$staging/hsts.b64" > "$staging/hsts.json"
printf '%s  %s\n' "$hsts_sha" "$staging/hsts.json" | sha256sum --check -
cp "$staging/hsts.json" net/http/transport_security_state_static.json
curl --fail --location --retry 3 -o "$staging/clang.tar.xz" "https://commondatastorage.googleapis.com/chromium-browser-clang/Linux_x64/clang-$clang_revision.tar.xz"
printf '%s  %s\n' "$clang_sha" "$staging/clang.tar.xz" | sha256sum --check -
mkdir -p third_party/llvm-build/Release+Asserts
tar -xJf "$staging/clang.tar.xz" -C third_party/llvm-build/Release+Asserts
printf '%s\n' "$clang_revision" > third_party/llvm-build/Release+Asserts/cr_build_revision
curl --fail --location --retry 3 -o "$staging/gn.zip" "https://chrome-infra-packages.appspot.com/dl/gn/gn/linux-amd64/+/git_revision:$gn_revision"
printf '%s  %s\n' "$gn_sha" "$staging/gn.zip" | sha256sum --check -
mkdir -p gn/out
unzip -q "$staging/gn.zip" -d gn/out
./gn/out/gn --version
# The pinned Chromium revision supplies both the sysroot archive digest and
# upstream installer. Verify the lock agrees before downloading/extracting it.
python3 - "$sysroot_sha" <<'PY'
import json, sys
with open("build/linux/sysroot_scripts/sysroots.json") as stream:
    actual = json.load(stream)["bullseye_amd64"]["Sha256Sum"]
if actual != sys.argv[1]:
    raise SystemExit(f"Pinned sysroot digest mismatch: {actual}")
PY
python3 build/linux/sysroot_scripts/install-sysroot.py --arch="$sysroot_arch"
# Verify the license texts for the separately downloaded compiler and GN
# packages against copies pinned to their exact source revisions in this repo.
printf '%s  %s\n' "$clang_license_sha" "$root/licenses/clang/LLVM-LICENSE.TXT" | sha256sum --check -
printf '%s  %s\n' "$gn_license_sha" "$root/licenses/gn/LICENSE" | sha256sum --check -
python3 "$root/tools/generate-third-party-notices.py" "$staging/tree/src" "$staging/THIRD_PARTY_NOTICES"
# Rename is atomic on the same filesystem and never replaces an existing tree.
[[ ! -e $destination ]] || { echo "Destination appeared: $destination" >&2; exit 1; }
mv -T --no-clobber "$staging/tree" "$destination"
[[ ! -e $staging/tree ]] || { echo 'Destination collision' >&2; exit 1; }
cp "$staging/THIRD_PARTY_NOTICES" "$root/THIRD_PARTY_NOTICES"
echo "Prepared $destination. Archives remain in $staging."
