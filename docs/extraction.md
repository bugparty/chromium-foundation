# Experimental source extraction

`tools/extract.py` makes a conservative snapshot from an already prepared and verified Foundation source worktree. It removes only generated output/cache directories and the pinned NaïveProxy application directory/target. It retains Chromium's source layout, GN files, toolchain binaries, host tools, and the current broad dependency closure. This is not an aggressive size-reduction pass or a distributable SDK archive.

The source worktree must have validated Debug and Release GN arguments and match the current locked commit, patch set, Foundation overlay, restored license metadata and HSTS/sysroot inputs. Bootstrap and validate a fresh source tree first; do not select an older worktree that predates a patch:

```sh
source_tree="$PWD/work/foundation-extract-input"
FOUNDATION_WORKTREE="$source_tree" ./tools/bootstrap.sh
FOUNDATION_WORKTREE="$source_tree" ./tools/build.sh debug
FOUNDATION_WORKTREE="$source_tree" ./tools/test.sh debug
FOUNDATION_WORKTREE="$source_tree" ./tools/build.sh release
FOUNDATION_WORKTREE="$source_tree" ./tools/test.sh release
FOUNDATION_WORKTREE="$source_tree" python3 tools/extract.py work/foundation-extracted
python3 work/foundation-extracted/tools/verify-extraction.py
work/foundation-extracted/tools/extracted-build.sh debug
FOUNDATION_WORKTREE="$PWD/work/foundation-extracted" \
  work/foundation-extracted/tools/test.sh debug
work/foundation-extracted/tools/extracted-build.sh release
FOUNDATION_WORKTREE="$PWD/work/foundation-extracted" \
  work/foundation-extracted/tools/test.sh release
```

Add `arm64` as a second argument to `extracted-build.sh` (and to `test.sh`, on an arm64 machine) to cross-compile for arm64; see [build](build.md).

For faster incremental rebuilds, prefix either `extracted-build.sh` call with `FOUNDATION_CCACHE=1`. This uses the host's ccache and is disabled by default; clean acceptance builds remain uncached.

The extraction manifest records hashes for copied inputs and symlink targets. It detects accidental changes against that local manifest; it is not signed and does not establish provenance against a hostile edit to both files and manifest. `verify-source.py` separately validates tracked patches and selected restored inputs, pinned tool licenses and the generated `THIRD_PARTY_NOTICES` draft before extraction. Build outputs are excluded from the source snapshot and generated on first build.

## Trimmed content

The snapshot omits the Debian sysroot and the pinned Clang compiler (`third_party/llvm-build`); `extracted-build.sh` downloads both on the first build, checked against the digests in `UPSTREAM.lock`, so the first build needs network access (see [license-review.md](license-review.md)). It also omits the Fuchsia, Android, iOS and Cronet build-support and mobile-only source directories listed in `PLATFORM_DIRS` in `tools/extract.py` (also recorded under `excluded` in `EXTRACTION.json`). Each directory was removed in a scratch copy first; four are kept because `.gni` files import them unconditionally (`build/config/android`, `build/config/ios`, `build/config/cronet`, `third_party/jni_zero`). About 90 Fuchsia and other platform source files that `BUILD.gn` files list unconditionally (BoringSSL, `//net`, PartitionAlloc, Perfetto) are also kept, because deleting them made Ninja fail on a missing input. Windows and macOS were not trimmed. The saving is small in bytes (the bulk of the snapshot is the 322 MB compiler and Chromium third-party code); the point is a smaller surface.

Verified 2026-12-06 on a fresh snapshot of 34,597 entries (later 34,170 without the compiler; 359 MB before the first build): Debug and Release builds with `extracted-build.sh` (which fetches the sysroot), `tools/test.sh debug` and `release` passed, and the manifest verified before and after.

## Latest clean-snapshot validation

The snapshot does **not** include the Debian sysroot (decision recorded in [license-review.md](license-review.md)); `extracted-build.sh` downloads it on first build, checked against the digest in `UPSTREAM.lock`, so the first build needs network access. The numbers below were measured on an earlier snapshot that did include it: it included the pinned Debian Bullseye amd64 sysroot under Chromium's normal source path. Its checksum is in `UPSTREAM.lock` and matches the pinned Chromium `sysroots.json`. The fresh snapshot contained 53,283 manifest entries. `verify-extraction.py` verified all 53,283 recorded inputs.

On the recorded Fedora Linux 44 x86-64 host (24 logical CPUs), empty-output Debug and Release builds with `use_sysroot=true` each built all eight selected targets, ran `gn check` on each, and passed the full local test suite. `/usr/bin/time -v` reported 1:53.31 Debug and 1:58.67 Release. Debug output occupied 1.4 GiB; Release 179 MiB. The pinned sysroot occupied 215 MiB; the snapshot plus both build outputs occupied 2.5 GiB. The Release `foundation_smoke_test` was 15,259,104 bytes as built (not stripped). Ninja-generated target dependency files had no `/usr/include/` entries. These measurements are host-specific and do not pin host executables or the operating system.

The snapshot contains the generated `THIRD_PARTY_NOTICES` review draft and pinned Clang/GN license texts. This remains incomplete for Debian sysroot package obligations.

The deterministic fixtures passed direct HTTP, HTTP/2 ALPN, rejection and validation of a local root/intermediate/server certificate chain through both `SSL_CERT_FILE` and `SSL_CERT_DIR`, JSON POST, chunked incremental SSE, concurrent/reused connections, cancellation/deadline, base I/O/watchers and process tests. This does not validate public CA trust on a machine with a populated system trust store, arbitrary descendant containment, HTTP/3, or omitted test cases. Chromium logged that no system CA certificates were found while running the local certificate fixture; its self-signed certificate was rejected without explicit trust and accepted with explicit trust as expected.

Extraction is an engineering checkpoint only. Host build executables and OS packages remain incompletely pinned, the notice inventory is incomplete, and Chromium's pinned HSTS preload data is stale. See [security](security.md), [build](build.md), and [upstream patches](upstream-patches.md).
