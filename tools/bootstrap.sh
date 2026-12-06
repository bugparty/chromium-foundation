#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source_repo=${FOUNDATION_UPSTREAM_REPO:-"$root/references/naiveproxy"}
destination=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
commit=d04efe1ea4477c2db24a7d0e2f068b3bee931e45
clang_revision=llvmorg-24-init-3796-g20e97c4b-27
clang_sha=968195fa0b49958e066695df2c7c985d169a20fa06eedb8fcef900a6030edcb0
gn_revision=150a9d6ba0aa7f407aa4feeabc5f03ce9aa7e04b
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
# NaïveProxy omits the Chromium HSTS preload input. Pin its exact revision and
# verify the recorded content digest; this is not an archive-wide checksum.
curl --fail --location --retry 3 -o "$staging/hsts.b64" "https://chromium.googlesource.com/chromium/src/+/ba187acfd59909f7d8d4fe0b5e9faa3a71ff0e92/net/http/transport_security_state_static.json?format=TEXT"
base64 -d "$staging/hsts.b64" > "$staging/hsts.json"
printf '%s  %s\n' 1880b63bf18e1e2ecca582a22d896688b1f08759f3bdd08771449bddf0b5f08e "$staging/hsts.json" | sha256sum --check -
cp "$staging/hsts.json" net/http/transport_security_state_static.json
curl --fail --location --retry 3 -o "$staging/clang.tar.xz" "https://commondatastorage.googleapis.com/chromium-browser-clang/Linux_x64/clang-$clang_revision.tar.xz"
printf '%s  %s\n' "$clang_sha" "$staging/clang.tar.xz" | sha256sum --check -
mkdir -p third_party/llvm-build/Release+Asserts
tar -xJf "$staging/clang.tar.xz" -C third_party/llvm-build/Release+Asserts
printf '%s\n' "$clang_revision" > third_party/llvm-build/Release+Asserts/cr_build_revision
curl --fail --location --retry 3 -o "$staging/gn.zip" "https://chrome-infra-packages.appspot.com/dl/gn/gn/linux-amd64/+/git_revision:$gn_revision"
mkdir -p gn/out
unzip -q "$staging/gn.zip" -d gn/out
./gn/out/gn --version
# Rename is atomic on the same filesystem and never replaces an existing tree.
[[ ! -e $destination ]] || { echo "Destination appeared: $destination" >&2; exit 1; }
mv -T --no-clobber "$staging/tree" "$destination"
[[ ! -e $staging/tree ]] || { echo 'Destination collision' >&2; exit 1; }
echo "Prepared $destination. Archives remain in $staging."
