# Foundation engineering report (2026-12-06)

Status: **engineering complete for the Linux x86-64 scope; not cleared for external redistribution.** The release gate that remains open is the human/legal review of `THIRD_PARTY_NOTICES` (see [license-review.md](license-review.md)). This report is a summary; evidence lives in the linked documents and `STATUS.md`.

## What this is

A frozen snapshot of NaïveProxy v154.0.8037.49-5 (Chromium 154.0.8037.49) providing `//base`, `//net`, `//url` and `//crypto` with a small `//foundation` overlay, built with the pinned Clang, GN and Debian Bullseye sysroot. It is not a wrapper library and has no stable ABI. It lags upstream Chromium by design (README "Version policy"); `tools/update.py` stages candidates without touching the active tree.

## What was verified (Linux x86-64, local fixtures)

| Area | Result | Where |
| --- | --- | --- |
| HTTP/1.1, HTTP/2 (one and many streams), proxy, cancellation, edge cases | Pass | `tools/test.sh`, [networking.md](networking.md) |
| TLS: private CA accepted, untrusted rejected, public CAs verified, no revocation checking | Pass; limits documented | [security.md](security.md) |
| BackupRefPtr | On; probe shows freed memory quarantined; consumers must call `foundation::InitializeAllocator()` first | [security.md](security.md) |
| Structured Headers vs IETF corpus | Pass with 3 named deviations | `structured_headers_test` |
| Process runner and cgroup | Tested incl. edge cases | [process.md](process.md), [cgroup.md](cgroup.md) |
| ASan/LSan, TSan, UBSan | Clean on the test set; needs optional libc++abi patch | [sanitizers.md](sanitizers.md) |
| Reproducibility and pins | Pins verified; builds not bit-identical across hosts | [reproducibility.md](reproducibility.md) |
| Size and runtime | 11.3 MB stripped, 7.3 ms startup, about 10 MiB RSS | [measurements.md](measurements.md) |
| Upstream NaïveProxy patches | All 92 dispositioned; 34 first-pass entries need human review | [upstream-patches.md](upstream-patches.md) |

## Known limits

- Legal review of the notices is open; the snapshot's 640-package sysroot is not cleared for redistribution.
- Most new tests ran in Release only; the extraction manifest does not list newer `src/foundation` files; the updater's mid-stage failures and a Chromium major bump are untested.
- No Android, Windows or macOS validation. No HTTP/3 or QUIC coverage. No online revocation.
- Performance numbers come from one host and a Python loopback server; they are not performance claims.

## Consuming from a GN app

1. Prepare the tree: `tools/bootstrap.sh` (or use the extracted snapshot and `tools/extracted-build.sh`).
2. Put your target under the Chromium `src` root and depend on `//base`, `//net`, `//url`, `//crypto` and `//foundation:allocator`. Add it to `root_extra_deps`. Details and runtime setup: [architecture.md](architecture.md).
3. Call `foundation::InitializeAllocator()` (from `foundation/allocator/foundation_allocator.h`) first in `main`, before any allocation-heavy work. It traps if BackupRefPtr is not active.
4. Build with the same GN args as `tools/build.sh`, including `enable_backup_ref_ptr_support=true`.
5. Set `SSL_CERT_FILE` or `SSL_CERT_DIR` if the host lacks a standard CA bundle; verification fails closed with no roots.
6. Run `tools/test.sh release` and `tools/sanitizer-check.sh` after any change to the tree.
