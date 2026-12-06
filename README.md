# Chromium Foundation (engineering preview)

This repository is an incomplete Chromium-based C++ foundation experiment for Linux x86-64. It preserves Chromium source layout and GN, and adds an independent `//foundation:foundation_smoke_test` with runtime, filesystem, process, JSON, HTTP(S), TLS and incremental streaming fixtures. It is not a production SDK release: host dependencies are not fully pinned, the security and downstream patch audits are incomplete, `THIRD_PARTY_NOTICES` is still a review draft with unresolved toolchain/sysroot licensing, and HTTP/3 is unvalidated. See [STATUS.md](STATUS.md) for verified work and remaining gates.

## Version policy

This is a frozen, reduced snapshot, not a maintained fork that tracks current Chrome. It pins NaïveProxy `v154.0.8037.49-5` (Chromium `154.0.8037.49`), which already lags upstream Chromium, so security fixes in `net`, `crypto` and BoringSSL arrive only when someone runs an update. `tools/update.py` stages and validates a candidate release, but its failure atomicity and a run against a different release are still untested. Every sync means re-auditing the downstream patches, re-running the tests and regenerating the notices. Do not assume it is current.

## Build the prepared Foundation worktree

With the pinned NaïveProxy checkout at `references/naiveproxy`:

```sh
./tools/bootstrap.sh
./tools/build.sh debug
./tools/test.sh debug
./tools/build.sh release
./tools/test.sh release
```

The scripts use versions in `UPSTREAM.lock`, keep working sources under `work/foundation`, verify downloaded Clang bytes against the digest in pinned upstream DEPS, and refuse to overwrite an existing worktree. GN's local SHA-256 pin is not an upstream signature, and the build pins Chromium's Bullseye amd64 target sysroot while still relying on host build tools and OS packages. See [build instructions](docs/build.md).

## Experimental source snapshot

After preparing a source tree with the complete current patch set and both GN argument files, set `FOUNDATION_WORKTREE` explicitly when running `tools/extract.py`. Older prepared trees can be missing newer patches and are rejected. The extraction snapshot retains the broad dependency and toolchain closure, omits generated build outputs, and removes only the NaïveProxy application target and directory. See [the extraction guide](docs/extraction.md) for commands and the latest clean Debug/Release validation.

The snapshot is not a small, portable binary SDK. See [consumer integration](docs/architecture.md) for GN target dependencies and Chromium runtime initialization. Consume Chromium targets directly; do not introduce a replacement CMake build or a duplicate wrapper library. Build and licensing limitations are documented in [STATUS.md](STATUS.md), [security.md](docs/security.md), and [upstream patches](docs/upstream-patches.md).
