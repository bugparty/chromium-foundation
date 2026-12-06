# Chromium Foundation project progress

Updated: 2026-12-06. This page summarizes what is already implemented, what has actually passed, and what remains. Detailed command logs and caveats are in [STATUS.md](../STATUS.md); the checkbox list is [PLAN.md](../PLAN.md).

**Scope of "maintained":** this is a frozen snapshot of the Chromium 154 stack as reduced by NaïveProxy, with validation gates, not a fork that follows current Chrome. See the Version policy in the [README](../README.md).

## Completed and verified

### Upstream baseline and pins

- Selected NaïveProxy `v154.0.8037.49-5`, commit `d04efe1ea4477c2db24a7d0e2f068b3bee931e45`, with Chromium `154.0.8037.49`, commit `ba187acfd59909f7d8d4fe0b5e9faa3a71ff0e92`.
- Built the unmodified upstream NaïveProxy Release executable in 2:14.85; upstream smoke passed HTTP 30/30 and HTTPS 30/30. The upstream Debug build failed at link time on missing unexportable-key symbols; details are in `STATUS.md`.
- Pinned the Linux x86-64 Debian Bullseye sysroot and recorded Clang/GN revisions and local digest evidence in `UPSTREAM.lock`. Bootstrap verifies the sysroot hash against Chromium's pinned metadata.

### Independent Foundation targets

- Added `//foundation:foundation_smoke_test` and supporting test targets, using Chromium GN and direct dependencies on Base, Net, URL and Crypto.
- Patched the root GN target aggregation and the Linux FilePathWatcher source gate. Gated the unavailable unexportable-key target when device-bound sessions are disabled.
- GN dependency audits report no NaïveProxy application target or `net/tools/naive` source in the Foundation target closure.

### Functionality with local fixtures

- Base runtime: RunLoop, ThreadPool worker/reply, blocking-capable task, sequenced tasks, delayed tasks, callback cancellation, weak-pointer invalidation and clean task-pool shutdown.
- Filesystem: JSON read/write/invalid input, UTF-8/nested values, temp directories, bounded file reads, enumeration, memory mapping, atomic file writing, path watcher and descriptor watcher.
- Process: spawn with argv, environment and working directory; separate stdout/stderr capture; exit code; timeout and termination; child descriptor handling and reaping. General descendant containment and high-volume simultaneous output are not established.
- Networking: direct GET and JSON POST, custom/auth headers, status and response headers, HTTP/1 chunked incremental streaming/SSE fixture, cancellation/deadline and concurrent/reused request fixtures.
- TLS: locally generated root/intermediate/server chain is rejected without trust and accepted with roots supplied through `SSL_CERT_FILE` and `SSL_CERT_DIR`. Certificate verification was not disabled. Public CA interoperability, revocation and other policy cases remain open.
- HTTP/2: local TLS server/client negotiated ALPN `h2` and completed a request. HTTP/3 was inspected but is not integrated or tested.
- Local test suites pass in Debug and Release in the latest extracted snapshot.

### Build, extraction and update workflow

- Added `tools/bootstrap.sh`, `build.sh`, `test.sh`, `update.py`, `extract.py`, source verification and extraction-manifest verification. Updates stage and validate candidates without replacing the active source tree.
- A staged update of the pinned release passed Debug/Release builds, tests and GN dependency audits. A fresh extracted snapshot passed manifest verification for 53,283 entries, clean Debug/Release builds, `gn check` and the full local suite.
- Latest clean extracted-snapshot measurements on Fedora Linux 44 x86-64, 24 logical CPUs: Debug 1:53.31; Release 1:58.67; output directories 1.4 GiB and 179 MiB; snapshot plus outputs 2.5 GiB. Release smoke executable is 15,259,104 bytes, unstripped. These are host-specific results.
- Added optional `FOUNDATION_CCACHE=1` for incremental development. It is disabled by default; a warmed rebuild produced 2,707 cache hits. This is not a clean-build performance claim.
- Added GN consumer instructions, security notes, measured-build notes and an automatically generated `THIRD_PARTY_NOTICES` review draft.

## Still to do, in priority order

### P0 — Close safety and release blockers

- [x] Decide Foundation's BackupRefPtr/dangling-pointer settings. Decided: BRP on (`enable_backup_ref_ptr_support=true`) with `foundation::InitializeAllocator()` required first in `main()`; dangling checks off. Verified in Debug and Release by `brp_probe` (quarantine observed; control build without BRP shows none) and the full local suite. Limits and the consumer requirement are in `docs/security.md`.
- [x] Validate ordinary HTTPS against a populated system/public CA store and add representative name/expiry/chain rejection cases. Preserve strict certificate verification. Done in Release only via the opt-in `tools/public-tls-check.sh` (needs network): `example.com` accepted; `badssl.com` expired, wrong-host, self-signed, untrusted-root and incomplete-chain rejected with the expected errors, with no certificate override. Not covered: revocation (`revoked.badssl.com` is accepted, since there is no online revocation checking), Debug, other roots/policies, and non-Fedora trust-store paths. The script is not run by `test.sh`.
- [x] Gather retained third-party license data, including per-package data for the Debian sysroot. A link trace of `foundation_smoke_test` shows only glibc 2.31-13+deb11u5 and gcc-10 10.2.1-6 runtime pieces enter the binary; their Debian copyright files are in `licenses/debian-sysroot/` and embedded in `THIRD_PARTY_NOTICES`. `tools/fetch-sysroot-copyrights.py` fetched copyright files for 262 of the sysroot's 265 source packages (`licenses/debian-sysroot/packages/`; 3 listed in `missing.txt`). All eight traced executables link the same glibc/gcc-10 pieces.
- [x] Human/legal review of `THIRD_PARTY_NOTICES`: reviewed by the project owner on 2026-12-06 for **source-only distribution**; answers are in `docs/license-review.md`. This is the owner's review, not a lawyer's. The Debian sysroot is not in the snapshot (fetched at build time). Before any binary is distributed, questions 1, 2 and 5 there must be answered again for that case (glibc start-up files, GCC runtime exception with Clang, BoringSSL attribution). The notice file keeps its `REVIEW DRAFT` label until then.
- [x] Complete a scoped Chromium-to-NaïveProxy diff audit for changes affecting retained `base`, `net`, `url`, `crypto`, build flags, allocator/security and source reduction. Scope achieved: all 92 post-import commits have a disposition; the certificate-path, TLS-pooling, allocator-default and ICU commits were re-checked against their diffs and the generated builds. The remaining flagged commits (MIPS, ARM, LoongArch, OpenWrt, musl, Android arm64) were confirmed only to be gated by `current_cpu`/OpenWrt-only defines in the extracted tree, not tested. This is not a comparison of the whole import with the Chromium archive, and 26 flagged entries have not had a line-by-line review.

### P1 — Complete required behavior and reproducibility evidence

- [x] Add Structured Headers conformance tests for the retained C++ implementation. IETF corpus run in Release (1,545 pass); 3 accepted-but-invalid inputs are recorded as known deviations (bad base64 char, whitespace-only byte sequence, `1.`); date/display-string types are not in the retained version and are skipped. See `STATUS.md`.
- [x] Expand process tests for descendant cleanup/containment, large stdout and stderr, descriptor/resource failures and timeout races; document limits if a safe general solution is out of scope. Done in Release with `process_edge_test`. Documented limits: a `setsid()` descendant escapes the timeout kill (asserted by the test); a missing working directory aborts the child with SIGABRT instead of reporting an error. Debug not run.
- [x] Expand network lifecycle tests for cancellation and timeout edge cases, concurrent streams and connection reuse; keep HTTP/3 optional and documented. Done in Release (`http_edge_test`, `h2-multi`): cancel at several stages, truncated/empty/refused/DNS failures, reuse after errors, 6-connection per-host cap, 8 HTTP/2 streams on one connection. Findings: a delegate can get one `ERR_ABORTED` callback after `Cancel()`; a mid-body cancel keeps the socket about 5 s. There is no built-in request deadline (deadlines are the caller's job); HTTP/3 and cancelling one of several concurrent HTTP/2 streams are untested. Debug not run.
- [x] Run sanitizer configurations where supported and record exact configurations/results. ASan+LSan, TSan and UBSan (security profile) ran the local suite with zero reports; configurations, the required optional libc++abi patch and limits are in `docs/sanitizers.md`. BackupRefPtr is off in these builds; `is_ubsan=true` and MSan were not run.
- [x] Validate updater failure atomicity and run it against a different candidate release in staging. Keep the active tree untouched unless every gate passes. Ran `tools/update.py` for `v154.0.8037.49-4` (commit `0539676a`, same Chromium 154.0.8037.49, older NaïveProxy snapshot; no newer upstream tag exists as of 2026-12-06): VALIDATED, Debug and Release builds, tests and dependency audits passed, and the active tree fingerprint (HEAD, diff, status, build outputs) was unchanged. `tools/test-update-failures.sh` injects five early failures (wrong commit, destination inside the active tree, existing destination, truncated archive, malformed commit); each fails with the expected message and changes nothing. Not tested: a failure during bootstrap/build/test stages, and a candidate with a different Chromium major (e.g. `v150.0.7871.63-1`), where the maintained patches may not apply. Nothing is ever promoted automatically.
- [x] Improve reproducibility evidence for host prerequisites and tool archives; distinguish authoritative upstream digests from locally computed pins. `tools/verify-pins.py` re-checks every `UPSTREAM.lock` digest and labels each as authoritative upstream or local; `docs/reproducibility.md` records the classification, host tool versions and gaps. Builds are still not shown to be reproducible: no second host or bit-for-bit comparison, host tools unpinned, Chromium archive has only an MD5.

### P2 — Finish measurements and report

- [x] Measure stripped executable size, runtime startup latency, idle RSS, memory under concurrent HTTP requests and streaming throughput with repeatable commands and host/compiler/config metadata. `tools/measure.py` output is in `docs/measurements.md`: 11.3 MB stripped (15.5 MB as built), 7.3 ms median startup, 9.7 MiB idle RSS, about 10.7 MiB peak with 50 requests in flight and while streaming 512 MiB. Single host, loopback Python server, `powersave` governor; not a performance claim.
- [x] Finish `docs/upstream-patches.md` and `docs/upstream-commit-inventory.md`, linking each patch to evidence or an explicit untested boundary. All 92 commits have a disposition; `tools/inventory-summary.py` generates the table in `upstream-patches.md`. Limits (34 first-pass entries flagged for human review) are stated there.
- [x] Produce the final engineering report and consuming-GN-app steps: `docs/final-report.md`. It states that the release gate is not fully met (legal review open) and lists the known limits.

## Current audit count

The pinned post-import inventory contains 92 commits, and every one now has a recorded disposition: 6 retain, 52 retain provisionally, 4 modify at the Foundation layer, 30 drop as out of scope. This is an audit-progress measure, not a feature-completion percentage. 83 of the dispositions are first-pass drafts from reading diffs only, with no builds run; 34 are flagged `NEEDS HUMAN REVIEW` (certificate trust store and verifier selection, SPKI blocklist, allocator, base build flags, TLS ALPN pooling) and a human has re-checked only a few. The scoped P0 audit stays open until those are signed off. Android, musl/OpenWrt and other non-x86-64 behavior remains untested.

## Explicitly out of scope

Mini-SWE-agent implementation, LLM providers, agent loops, UI, browser automation, JavaScript execution, MCP and a stable binary ABI remain out of scope for this Foundation phase. HTTP/3 is not a blocker for the initial validated HTTP/HTTPS and HTTP/2 client capability.
