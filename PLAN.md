# Chromium Foundation TODO

Work proceeds through independently verifiable gates. Keep the active source intact; stage updates and extraction before adoption. Each completed milestone gets a separate commit. For a narrative summary of completed work and prioritized remaining tasks, see [project-progress.md](docs/project-progress.md). Detailed evidence and blockers are tracked in [STATUS.md](STATUS.md).

## Completed

- [x] Pin NaïveProxy release and Chromium/toolchain metadata in `UPSTREAM.lock`.
- [x] Build the original upstream NaïveProxy Release executable and pass its HTTP/HTTPS smoke test.
- [x] Add independent Foundation GN targets and graph audit excluding NaïveProxy application targets/sources.
- [x] Validate Base runtime, JSON, filesystem, Linux watchers, process basics, direct HTTP/HTTPS, POST, streaming/SSE delivery, TLS chain trust and HTTP/2 against local fixtures in Debug and Release.
- [x] Pin Linux sysroot and verify isolated clean Debug/Release builds.
- [x] Add conservative source extraction, staged update validation and source/extraction verifiers.
- [x] Generate third-party notice review draft and pin Clang/GN license texts.
- [x] Document GN consumer integration, security limits and current measurements.
- [x] Add optional `FOUNDATION_CCACHE=1` developer mode; default clean builds stay uncached.

## In progress

- [ ] Complete NaïveProxy downstream patch inventory and Chromium-source comparison. Current inventory indexes 92 commits; see [upstream-commit-inventory.md](docs/upstream-commit-inventory.md). Only the initial subset has explicit dispositions; do not call the audit complete.
- [ ] Evaluate Chromium memory-safety configuration and restore appropriate protections with runtime validation.
- [ ] Close public/system CA trust validation gaps without weakening verification.
- [ ] Complete licensing inventory, especially the minimized sysroot package notices; the generated `THIRD_PARTY_NOTICES` is a review draft only.

## Remaining validation and tooling

- [ ] Add structured-header conformance tests and expand process tests for descendant cleanup, timeout edges, descriptor/resource handling, and large independent stdout/stderr capture.
- [ ] Add networking tests for request cancellation/deadline edge cases, connection reuse/concurrency depth, and certificate policy cases; retain HTTP/3 as documented optional scope.
- [ ] Add clean-build tests for each supported configuration plus sanitizer runs where supported.
- [ ] Measure stripped executable size, startup latency, idle RSS, concurrent-request memory and streaming throughput; include host/compiler/config details.
- [ ] Test staged updater against a version different from the pinned release and record its failure-atomicity evidence.
- [ ] Finish reproducibility and security review of host prerequisites, downloaded toolchains and source archive checksums.
- [ ] Produce the final engineering report and MiniSWE++ consumption/next-step guidance after all required gates pass.

## Release gate

- [ ] Clean Linux x86-64 Debug and Release builds and full tests pass from pinned sources/toolchain.
- [ ] No proxy application code is linked; direct HTTPS and HTTP/2 work with certificate verification on.
- [ ] Patch and license inventories are complete enough for the intended redistribution; all limitations are explicit.
- [ ] Required measurements are real, recorded and reproducible from documented commands.
