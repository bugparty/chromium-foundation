# Status

**Current state (2026-12-06):** Foundation has passed clean extracted Linux x86-64 Debug/Release builds and the implemented local test suite. This is an engineering checkpoint, not a finished or redistributable SDK. See [PLAN.md](PLAN.md) for the live TODO checklist.

### Progress snapshot

- **Done:** pinned upstream/sysroot, original NaïveProxy Release baseline and smoke, independent GN targets, local runtime/filesystem/process/JSON/network/TLS/HTTP2 tests, staged extraction/update, ccache opt-in, and measured clean snapshot builds.
- **In progress:** audit 92 NaïveProxy post-import commits against Chromium; 9 now have explicit dispositions and 83 remain pending. Security configuration and complete license review also remain open.
- **Next:** continue the commit-by-commit audit, beginning with Android-only compatibility commits; then complete open tests, measurements and update-tool validation listed in `PLAN.md`.
- **Latest commits:** `da33382` (initial upstream audit), `1b88d82` (latest extraction validation record), `5ce9a22` (optional ccache mode).
- **Latest verified extraction:** `work/foundation-extracted-notices`; all 53,283 manifest entries verified. Clean Debug 1:53.31 and Release 1:58.67; full local suites and `gn check` passed. Details and limits: [docs/extraction.md](docs/extraction.md).

This progress summary does not replace the detailed evidence and limitations below.

- Initial reference checkout: `references/naiveproxy` at master, deliberately preserved.
- Candidate release: v154.0.8037.49-5, commit d04efe1ea4477c2db24a7d0e2f068b3bee931e45, verified against the remote tag and GitHub release.
- Host: Fedora Linux 44, Linux x86-64, 24 logical CPUs; initial available workspace space approximately 137 GiB.
- Upstream `src/build.sh` uses GN/Ninja, Clang, system libraries by default, and builds `naive`. It sets `disable_file_support=true`, `use_nss_certs=false`, `enable_backup_ref_ptr_support=false` and `enable_dangling_raw_ptr_checks=false`; their suitability for Foundation is unresolved.
- Upstream `tools/import-upstream.sh` rewrites history and deletes `src`; it must not be used as the update mechanism here.
- Source archive provenance is not independently signed; host executables and OS package dependencies remain incompletely pinned. Full acceptance coverage and the complete downstream patch inventory remain pending.
- `FilePathWatcher`'s common implementation was gated on `use_blink`; Foundation patch `build/0003` enables the Linux implementation without Blink. Clean Debug/Release builds and Linux watcher tests pass.
- Upstream `80305a0dcc` and `e78d109a1d` force tunneling in ordinary client sockets. Foundation patch `network/0001` restores conditional tunneling; the local HTTP/1 proxy fixture verifies the ordinary request path. See `docs/upstream-patches.md` for scope and untested HTTPS-proxy/WebSocket cases.

## Phase 0 build attempt (2026-12-06 UTC)

- Tool acquisition: from the pinned detached worktree, `cd src && ./get-clang.sh` exited 0 in 34.49 s. Its upstream script streams the Clang archive directly into tar and does not verify the published DEPS SHA-256; downloaded archive identity has not been independently verified. It also downloaded GN and the Linux PGO profile. The declared Clang archive digest in `UPSTREAM.lock` comes from pinned `src/DEPS`, not from a locally verified archive.
- Command: `cd work/naiveproxy-baseline/src && /usr/bin/time -v ./build.sh debug`.
- Result: failed after 1:15.63 at link of `libcomponents_unexportable_keys.so`: `ld.lld: error: undefined symbol: crypto::GetSoftwareUnsecureUnexportableKeyProvider()` and `ld.lld: error: undefined symbol: crypto::GetUnexportableKeyProvider(crypto::UnexportableKeyProvider::Config)`.
- Suspected cause: `//components/unexportable_keys` calls both functions, but the pinned `//crypto` target does not list their implementations, `unexportable_key.cc` and `unexportable_key_software_unsecure.cc`. This is an observed target discrepancy, not yet a verified complete fix. No upstream files were modified.
- Workaround being investigated: upstream default non-component Release build; it may eliminate unused code but cannot establish Debug support. Upstream tests cannot run until an executable links. Exact output: ignored local `baseline-build.log`.
- Upstream default Release baseline: `cd work/naiveproxy-baseline/src && /usr/bin/time -v ./build.sh` passed in 2:14.85. Configuration is the upstream `out/Release/args.gn`, using host system libraries (`use_sysroot=false`), PGO and Clang; it is not a reproducible pinned host environment yet.
- Upstream smoke: `cd work/naiveproxy-baseline/src && ../tests/basic.sh out/Release/naive` passed: HTTPS 30/30 and HTTP 30/30, no skips. This tests NaïveProxy forwarding, not Foundation TLS validation.
- Measurements: Release `naive` is 12,511,600 bytes (as produced); Release output directory 241 MiB (du). Original reference checkout initially 1.1 GiB (du), excluding downloaded toolchains and output. These are not Foundation binary or stripped-size measurements.

## Phase 1 initial smoke (incomplete)

- Added `src/foundation/BUILD.gn` and `foundation_smoke_test.cc`, plus `patches/build/0001-enable-root-extra-deps.patch`. The upstream root declares `root_extra_deps` but does not use it, so the patch connects it to `gn_all`. These files are an overlay, not yet a complete import/build system.
- Tested by copying the overlay to the pinned worktree, applying the patch there, adding `root_extra_deps = [ "//foundation:foundation_smoke_test" ]` to the existing upstream Release `args.gn`, and running `./gn/out/gn gen out/Release`, `ninja -C out/Release foundation_smoke_test`, `./gn/out/gn check out/Release //foundation:foundation_smoke_test`, and `./out/Release/foundation_smoke_test`: all passed. `gn desc ... deps --all` contains no target whose name includes `naive`; this is a target-name check, not a complete symbol or source audit.
- Smoke verifies construction of a URLRequestContext configured for direct connections, URL parsing, a SHA-256 byte, ThreadPool task/reply, RunLoop, and ThreadPool shutdown. At that milestone no request was issued; later tests below cover limited JSON, filesystem and HTTP streaming behavior. Runtime and shutdown are only verified for this simple smoke.
- First run failed with SIGILL inside `ConfiguredProxyResolutionService` during default context construction. The backtrace identified the default proxy service path; supplying the native explicit direct proxy service and NetLog resolved this smoke failure. The root cause has not been fully investigated and system-proxy behavior remains unverified.
- The smoke inherits upstream Release flags, including disabled safety options and the unpinned system environment. The produced smoke executable is 12,057,744 bytes as built. Do not treat it as a release-ready or stripped SDK artifact.

## Debug dependency repair and bootstrap (2026-12-06 UTC)

- `patches/build/0002-gate-device-bound-key-dependency.patch` makes `//net` depend on `//components/unexportable_keys` only when device-bound sessions are enabled, matching the existing source guard. With the feature disabled, the pinned tree built the Debug Foundation smoke and upstream `naive`; upstream HTTP and HTTPS proxy smoke tests each passed 30/30. Enabling device-bound sessions is not validated; the reduced crypto target still lacks its implementation dependencies.
- `tools/bootstrap.sh` imported the pinned local Git commit into a new staged worktree and verified the downloaded Clang archive against the SHA-256 in pinned Chromium `DEPS`. GN is downloaded by pinned CIPD Git revision, but its archive has not been independently checksum-verified. Host system libraries and sysroot remain unpinned. The bootstrap refuses to overwrite an existing destination and retains failed stages and archives.
- A clean Debug build compiled and linked the Foundation smoke, but its wrapper exited 2 because the build script was edited while that very process was running, resulting in `unexpected EOF while looking for matching quote`. After updating the staged overlay and rerunning the final script, Debug `gn gen`, `gn check`, both Foundation executables and `tools/test.sh debug` passed. The rerun was incremental, not a clean build of the newly added base I/O target.
- `base_io_test` exercises RFC JSON parsing, serialization, nested values, UTF-8 and invalid input, plus temp directory, file reading/writing, bounded reads, enumeration, file length and memory mapping. It is a standalone CHECK-based test, not GoogleTest. Filesystem watchers, important file writer, process handling, networking and the remaining runtime requirements are not covered.
- Experimental `tools/bootstrap.sh`, `tools/build.sh` and `tools/test.sh` now exist; usage and limitations are in `docs/build.md`. An existing destination was tested and correctly refused. Build and test reruns pass in Debug and Release. An overlay mismatch is rejected rather than silently building stale code.
- A clean Foundation Release build using the experimental non-official, non-PGO configuration passed in 2:06.11, followed by both test executables. The output directory was 142 MiB; as-built smoke and base I/O executable sizes were 14,473,744 and 1,222,568 bytes. Debug output was 1.4 GiB; component-build executable sizes exclude shared libraries. The settings and results are specific to the recorded Fedora host and do not demonstrate reproducibility across hosts.

## Clean Debug and direct HTTP streaming (2026-12-06 UTC)

- A separate, initially empty `out/DebugClean` was generated with the final Debug GN arguments. `gn check` passed for the two then-existing Foundation targets, and a clean Ninja build plus both executables passed; Ninja took 2:09.05. This did not include the subsequently added streaming test.
- Added a native `net::URLRequest` GET integration test and a local Python HTTP/1.1 chunked SSE fixture. The server sends an initial partial SSE line and waits for the client to create an acknowledgement before sending the rest and closing the body. The test checks status, content type, aggregate bytes and a UTF-8 character sent in separate HTTP chunks. Debug and Release builds and tests passed. The operating system may coalesce those chunks: this is a byte-stream and incremental-delivery test, not a standalone SSE parser or proof of every possible UTF-8 boundary. The streaming target was compiled incrementally in both configurations.
- At this point HTTP/2, HTTP/3, request cancellation and timeouts, connection reuse, concurrent requests and the wider process/filesystem requirements remained unvalidated; later sections record HTTP/2 progress. No TLS verification has been disabled by these tests.

## Local HTTPS trust and POST (2026-12-06 UTC)

- The HTTP fixture generates a temporary self-signed certificate with an IP subject alternative name. In isolated subprocesses using the upstream Linux static trust-store environment variables, the URLRequest client rejects it with `ERR_CERT_AUTHORITY_INVALID` when the test trust store is empty, then accepts the same certificate when explicitly trusted. The accepted connection also streams the chunked response before EOF. This does not establish default system trust behavior, certificate-chain validation across intermediates, expired or wrong-name rejection, revocation, or HTTP/2. Expected error logs appear in the negative case.
- A JSON HTTPS POST uses Chromium's upload stream and checks the received body, Content-Type, Authorization and custom header, as well as response status, header and body. Both Debug and Release builds and the complete current test script passed incrementally. The tests use OpenSSL CLI to generate the local certificate and do not contact an external service.

## Runtime and process coverage (2026-12-06 UTC)

- Added `runtime_test`, passed in Debug and Release: ThreadPool `MayBlock` task and reply, sequenced order across eight tasks, a delayed task, executed and canceled callbacks, weak-pointer invalidation and ThreadPool shutdown. The tests are finite examples, not stress or race-detector evidence.
- Added Linux/POSIX `process_test`, passed in Debug and Release: spawn a child with arguments, working directory and environment; capture small stdout and stderr outputs independently; check exit code; verify that one deliberately inheritable high descriptor is closed in the child; wait with a timeout, terminate a sleeping child, and confirm both direct children were reaped. The fixture does not prove general descriptor-leak freedom, concurrent large-output capture or descendant process cleanup. No process-tree adapter has been implemented.
- Both new targets were built incrementally. Clean-build validation of these targets, focused process-tree tests and broader filesystem coverage remain outstanding.

## Linux watchers and HTTP/2 (2026-12-06 UTC)

- `0003-linux-file-path-watcher.patch` adds `files/file_path_watcher.cc` to Linux builds independently of `use_blink`; it leaves `sync_socket` under its original condition. The fixture tests one Linux path modification notification, pipe readability notification and `ImportantFileWriter::WriteFileAtomically` in Debug and Release. This does not cover recursive watches, overflow, descriptor closure races or filesystem crash durability.
- A freshly bootstrapped worktree applied all three patches and built and ran the then-current six-target Debug suite from an empty output directory. A subsequent clean Release attempt was correctly rejected by the overlay consistency check because the HTTP/2 test had been edited after bootstrap. The updated overlay is being validated separately; the aborted Release attempt did not compile.
- A minimal local TLS HTTP/2 server and `net::URLRequest` client validated ALPN h2 negotiation, a single stream and response in Debug and Release incremental builds. It uses a static HPACK response and does not check connection reuse, concurrent streams or full HTTP/2 protocol behavior.
- `tools/audit-deps.py` traverses GN JSON dependencies and inspects source paths in the Foundation smoke closure. On the current generated builds it found 628 Debug and 613 Release targets and no `//net:naive` target or `//net/tools/naive/` source. This is a graph-level check; it is neither a linked-symbol audit nor an extraction inventory.

## Ordinary HTTP proxy behavior (2026-12-06 UTC)

- Before the Foundation network patch, a deterministic local HTTP proxy observed a CONNECT for an ordinary HTTP GET and the URLRequest failed with `-111` (`foundation-proxy-before-confirm.log`). After restoring Chromium's `is_for_websockets_` condition in `client_socket_pool.cc`, the proxy saw the expected absolute-form GET, and the full current tests passed in Debug and Release incremental builds. This deliberately changes NaïveProxy's raw socket tunneling semantics; HTTPS via proxy, WebSocket proxying and upstream proxy application behavior after the change remain untested.
- A new bootstrap incorporating the patch and clean Debug/Release builds is in progress. The prior three-patch bootstrap completed clean Debug and Release builds; the HTTP/2 target was an incremental addition to Debug and part of the clean Release build.

## Memory safety configuration experiment (2026-12-06 UTC)

- Generated a separate Debug configuration with `enable_backup_ref_ptr_support=true` and `enable_dangling_raw_ptr_checks=true`; GN resolved `use_raw_ptr_backup_ref_impl=true` and both related feature-flag build options true. All six targets compiled. The initial test invocation failed because the process fixture used a relative executable path and changed the child working directory; the child returned 127. The fixture now resolves `base::FILE_EXE`, and the relative-path invocation passed on retry.
- The security configuration was built before the HTTP proxy patch; its proxy regression initially failed as expected. After applying the patch and rebuilding, process, watcher and network fixture tests passed; smoke, base I/O and runtime tests had passed before that patch. This demonstrates build compatibility, not that BackupRefPtr or dangling-pointer detection is active at runtime: allocator initialization, feature state and fault-detection tests remain to be verified. The production build defaults remain unchanged.
- HTTP/3 inspection: `net/third_party/quiche` is present in the built graph and `HttpNetworkSessionParams::enable_quic` defaults to true. No HTTP/3 or QUIC connection has been tested. See `docs/networking.md`.

## Four-patch staged clean-build verification (2026-12-06 UTC)

- A new `foundation-proxy-validation` worktree was bootstrapped from the pinned commit with all four patches. Its empty-output Debug build completed in 2:09.72 and all then-current tests passed. The process fixture was subsequently fixed to support relative invocation; rebuilding that one changed target and rerunning the full Debug suite passed.
- The first attempted Release command was rejected by the overlay consistency check because that process fixture had changed during Debug compilation. After copying the updated test into this validation tree, a clean Release build took 1:55.26 and the full current test suite passed. Expected TLS errors in the log correspond to the intentionally untrusted certificate case.
- On this host, output directories occupy 1.4 GiB Debug and 162 MiB Release (`du -sh`); the as-built Release smoke executable is 14,473,744 bytes. These builds use unpinned host libraries and do not establish fully reproducible binaries.

## HTTP request lifecycle (2026-12-06 UTC)

- Added a local HTTP/1.1 fixture and URLRequest lifecycle test. Debug and Release incremental builds and suites pass. Two sequential GETs to the same origin returned the same server-observed client port, demonstrating connection reuse in that case; three concurrent GETs reach a server-side barrier before any response is sent.
- Two stalled requests are observed by the server and canceled by a caller-scheduled 200 ms delayed task. This exercises explicit cancellation and a caller-implemented deadline using the same mechanism. It does not test a reusable timeout API, cancellation during an active body read, completion-callback contracts after cancellation, or general concurrency/connection reuse. The 30-second outer test timeout bounds hangs.

## Process group experiment (2026-12-06 UTC)

- Debug and Release process tests create a child in a new process group using Chromium `LaunchOptions`, create one descendant in that group, send `SIGTERM` to the group, wait for the leader and verify the descendant no longer exists. The fixture deliberately has the leader handle SIGTERM and reap its own child. This validates the primitive under cooperative conditions, not arbitrary process-tree cleanup: descendants can change groups, ignore signals or become reparented, and process-group identifiers can be reused. No general-purpose process-tree adapter has been implemented.

## Linux process runner (2026-12-06 UTC)

- Added `//foundation:process_linux` and blocking `foundation::RunProcess`, using Chromium process creation with a dedicated POSIX process group. It drains stdout and stderr concurrently with per-stream bounds, preserves direct-child exit/signal status, sends TERM then KILL on timeout and reaps the direct child. The leader remains unreaped while group signals are sent. See `docs/process.md` for important containment and blocking limits.
- Debug and Release incremental builds and full suites passed. Added tests check arguments, working directory, environment, independent streams, nonzero exit, 1 MiB on each stream with truncation, and a child ignoring SIGTERM that is killed after the grace interval. Existing cooperative group test exercises one descendant; it does not validate arbitrary descendants, detached sessions, cgroup containment, or a child stuck in uninterruptible sleep. No clean build of this final addition has been performed.

## Process edge cases and cgroup inspection

- Debug and Release incremental suites passed with two new fixtures. When the leader exits while a descendant holds stdout/stderr open, the runner returns with `output_incomplete` and bounded post-exit drain. When the leader and a descendant receive group SIGTERM but the descendant ignores it, the runner escalates and the descendant dies from SIGKILL. The test temporarily enables Linux subreaper mode and explicitly reaps the fixture descendants; the runner itself does not provide subreaper behavior.
- Read-only host inspection: `/sys/fs/cgroup` is cgroup v2; the root is not writable by this user, and the current scope is `/user.slice/user-1000.slice/user@1000.service/app.slice/ptyxis-spawn-be4a7104-8c86-42e3-9dbf-93da1b96c2cb.scope`. This does not prove whether a separately delegated writable subtree can be obtained. No cgroup was created or modified and no cgroup containment has been validated.
- Correction to the earlier cgroup note: although the cgroup root is not writable, this process's user-owned scope directory and its control files are writable. A controlled test created a child cgroup, moved a test `sleep` into it, wrote `cgroup.kill`, observed exit `-9` and `populated 0`, and removed the empty cgroup. No descendant or pre-exec race was tested. Details in `docs/cgroup.md`.
- Security audit: the selected flags disable the static HSTS preload list, and the NaïveProxy import exclude list removes its JSON input. BRP/DPD build compatibility does not prove runtime activation. Details and unresolved conditions are recorded in `docs/security.md`.
- A second isolated cgroup test used a launch gate to migrate the leader before it forked. A descendant called `setsid()` to leave the original process group; both processes remained in the child cgroup and died from `cgroup.kill`. The test subreaper reaped the descendant and removed the subgroup. This is feasibility evidence on this host, not an implemented or race-free general launch API.
- `docs/upstream-commit-inventory.md` indexes all 92 commits after the pinned NaïveProxy import root, with affected paths. It explicitly marks decisions and classifications pending; this index does not cover files excluded before the import or replace the required full Chromium comparison.
- After the process edge tests, a newly bootstrapped four-patch source tree built and ran the full suite from empty Debug and Release output directories. Debug took 2:14.45 and Release 2:45.33 on the recorded host. The Release smoke executable is 14,473,744 bytes; `du -sh` reported 1.4 GiB Debug and 176 MiB Release outputs. Host dependencies remain unpinned.
- Licensing reconnaissance: the reduced checkout contains no LICENSE/COPYING/README.chromium file within two levels of `third_party/protobuf` or `third_party/perfetto`, although both are present in the Foundation GN closure. Other examined components do contain some license metadata. This is not a complete license inventory; restore and audit authoritative notices from the corresponding source distributions before creating a distributable third-party notices file.

## HSTS preload restoration and freshness

- The fixed upstream import excludes `net/http/transport_security_state_static.json`. Bootstrap now downloads that file from pinned Chromium commit `ba187acfd59909f7d8d4fe0b5e9faa3a71ff0e92` and verifies its recorded SHA-256 `1880b63bf18e1e2ecca582a22d896688b1f08759f3bdd08771449bddf0b5f08e`; this digest was locally derived, not an independently authenticated archive checksum. A new bootstrap completed successfully.
- Debug and Release incremental builds and full suites passed with preload generation enabled. A deterministic test clock one day after build time verifies that `paypal.com` is present and an unlisted domain is absent. This test does not override production clocks. With the real 2026-12-06 clock, a separate experiment failed to find the preloaded domain: the generated build time was 2026-09-06 and Chromium ignores its preloads after 70 days. Updating to a current pinned upstream is required for meaningful current preload protection; this is a security limitation and is not solved by enabling the flag alone.
- Controlled Debug memory-safety experiment: a separate binary built with `enable_backup_ref_ptr_support=true` and `enable_dangling_raw_ptr_checks=true` called `ReconfigureEarlyish`, initialized FeatureList, checked `GetBrpConfiguration("").enable_brp`, then called `ReconfigureAfterFeatureListInit` and `ReconfigureAfterTaskRunnerInit`. Freeing an allocation still referenced by `raw_ptr` then releasing that pointer produced Chromium's `[DanglingPtr]` report and exited by SIGTRAP (133), as expected for this deliberate fault. This is evidence for that Debug configuration and initialization sequence only, not the current default builds or a complete memory-safety audit. Local log: `foundation-security-experiment.log`.
- Downloaded the pinned official Chromium source archive (4,174,901,816 bytes). Its MD5 `fd4eb1add848ca5084745d4db1eac294` matches Google Storage's `x-goog-hash` metadata; locally computed SHA-256 is `c1beebcab554af17c4705141891fb13dd5573cf0a93818c1b267cebd9ac14ddd`. The server MD5 is a transfer-integrity check, not an independently signed SHA-256. Archive inspection and licensing comparison are pending.
- The HSTS-restoring bootstrap was subsequently validated from a new staged source tree with empty output directories. Debug and Release builds and full suites passed, taking 1:56.77 and 1:59.97 respectively. Debug output occupied 1.4 GiB and Release 187 MiB; the as-built Release smoke executable was 15,265,072 bytes. These times and sizes are host-specific and the HSTS freshness limitation above remains.
- Recovered `LICENSE` and `README.chromium` for `third_party/protobuf` and `third_party/perfetto` from the fixed Chromium source archive into the source overlay; bootstrap restores these only when the target files are absent. These are two identified gaps, not a complete third-party license inventory or notices file.

## HTTP/2 reset padding

- Removed NaïveProxy `0898b860cf` behavior that inserted padded END_STREAM DATA before RST_STREAM. The local h2 fixture first failed upon receiving the extra DATA; after the patch, it observed RST_STREAM without the added DATA and full Debug and Release suites passed incrementally. The cancellation test also encountered the valid synchronous `ERR_ABORTED` read callback and handles it. Clean builds with the new patch and unrelated h2 cancellation cases remain unverified.
- Added `tools/collect-license-notices.py`, which builds a **review-only** evidence bundle from GN-declared sources reachable from the Foundation smoke target. With the recovered component-root metadata installed, the current Release graph yielded 22 component roots and no missing root-level declared license files. This is not a complete notice inventory: nested components, code generators, toolchains, generated inputs, non-GN files and actual distribution obligations remain to be audited. An initial run against an older prepared tree correctly reported the three missing metadata sets.
- Bootstrap and build scripts now read pinned revision and toolchain fields from the data-only `UPSTREAM.lock` rather than embedding the current values in shell. Values are syntax-checked, and a new pinned bootstrap plus Debug/Release incremental builds and suites passed. A candidate updater has not yet been completed.
- Added experimental `tools/update.py` for staged updates. It never replaces the active tree and reports failure or validation under a new destination. It accepts an exact tag/commit and restores HSTS and selected license inputs from a storage-MD5-verified Chromium archive. Validation against the current pinned source and against a different release are pending.
- Measured one Release smoke executable and no-op incremental build; see `docs/measurements.md`. These values are not idle RSS or throughput measurements.
- A local Chromium `PreExecDelegate` experiment successfully moved the child into a delegated subgroup before exec and killed an escaped-process-group descendant; production failure handshake and containment remain unimplemented. See `docs/cgroup.md`.
- Build commands now call `tools/verify-source.py`: it reconstructs tracked patched files from the pinned commit in a temporary directory, compares them byte-for-byte, rejects unexpected tracked source edits, and checks the Foundation overlay, selected license metadata and HSTS digest. Debug/Release incremental builds and suites passed; an isolated modification to `net/BUILD.gn` was detected and then restored. Untracked files and extracted toolchains are not comprehensively covered.
- Staged updater end-to-end validation against the existing pinned tag/commit and the verified local archive passed Debug/Release builds, both suites and GN dependency audits; the active tree was not replaced. A separate mismatched-commit test failed safely and generated a failure report. The candidate was built from the project snapshot at the start of the update; the subsequently added `verify-source.py` was also run successfully against its source tree. No different release has been tested.
- Dependency evidence collected from the HSTS/HTTP2 Release worktree: `gn refs out/Release //net:naive --all` reported no reverse references; `ninja -t compdb` emitted 9,446 records (including non-compiler rules), and `ninja -t deps` emitted 2,477,651 dependency entries, including 327 distinct `/usr/include/` headers. These are graph/tool observations rather than a complete extraction closure; the system-header evidence confirms the host environment is not pinned. Local generated evidence is ignored by Git.

- Pinned the Linux GN archive SHA-256 in `UPSTREAM.lock` and verify it during bootstrap; nine independently downloaded copies of the current CIPD revision produced the same locally computed digest. A fresh bootstrap passed. This is a local pin, not an independently authenticated upstream checksum. The updater now records a candidate GN archive digest; its earlier end-to-end pass predates this updater change and must be repeated.

## Experimental extracted snapshot clean builds (2026-12-06 UTC)

- `tools/extract.py` was run against the fully patched `work/foundation-h2-clean` tree after `tools/verify-source.py` passed. A fresh snapshot was created without overwriting any prior source directory; `verify-extraction.py` verified 35,179 source/config/tool entries. It contains both Chromium and NaïveProxy license texts.
- From empty output directories, `extracted-build.sh debug` and `extracted-build.sh release` each built all eight selected targets, ran `gn check` on each, and then `test.sh` passed the local Foundation suite. `/usr/bin/time -v`: Debug 1:54.28, Release 1:54.91; Debug output 1.4 GiB, Release 187 MiB, full snapshot plus outputs 2.1 GiB. Release smoke executable: 15,264,416 bytes as built, not stripped. Full command logs are local ignored artifacts under `work/`.
- One attempted extraction using the default older `work/foundation` source failed safely because its patch set did not include the HTTP/2 reset-padding patch. The verified source was then selected explicitly. This demonstrated the guard preventing a stale source worktree from being packaged; the extraction instructions now require explicit `FOUNDATION_WORKTREE` selection.
- `docs/extraction.md` records the procedure and limits. This validates a conservative source snapshot, not a portable SDK distribution: host dependencies are still unpinned, the notice inventory is incomplete, and public CA trust/HTTP3 and other acceptance gaps remain.

## Pinned Linux sysroot and clean builds (2026-12-06 UTC)

- Added the Chromium-pinned Debian Bullseye amd64 sysroot SHA-256 to `UPSTREAM.lock`. Bootstrap verifies it matches `sysroots.json` from the pinned NaïveProxy/Chromium source and calls Chromium's installer, which verifies the tarball digest before extraction. Fresh bootstrap installed a 214 MiB sysroot.
- `tools/build.sh` now sets `use_sysroot=true`. `tools/verify-source.py` checks the lock against pinned `sysroots.json`; `tools/update.py` extracts candidate sysroot metadata from the pinned Chromium archive and carries its digest into the staged lock.
- Clean Debug and Release builds from the fresh bootstrap and all local Foundation runtime/network fixtures passed. The Release clean build took 1:52.85; its output directory occupied 179 MiB and the smoke executable was 15,259,104 bytes as built. Debug output occupied 1.4 GiB. `ninja -t deps` showed no `/usr/include/` entries in either configuration's target dependency graph.
- The same sysroot configuration was independently built and tested in isolated `FoundationSysrootDebug` and `FoundationSysrootRelease` output directories. This constrains target headers/libraries; it does not pin the host OS, Python, Ninja, pkg-config, or every host build tool. GN and Clang digests retain the previously documented provenance limitations.
- The first Debug invocation had a stale-target verification failure because `FOUNDATION_WORKTREE` was scoped to a preceding shell command; rerunning with the variable on the build command passed. One Release invocation likewise fell back to the default old source tree and safely rejected its missing patch; the correctly scoped invocation passed. These were invocation errors, not source/build failures.

## Staged update and sysroot source extraction revalidation (2026-12-06 UTC)

- Re-ran the staged updater against the exact pinned release after adding sysroot metadata handling. The first attempt hit an HTTP 503 before candidate creation; on retry, both Debug/Release builds, all local tests and both GN dependency audits passed. The successful report is `work/foundation-update-sysroot-retry1/UPDATE_REPORT.md`; the updater does not replace the active worktree. This verifies the updater on the pinned version only, not a different release.
- After adding deterministic third-party notice generation, reran the staged updater against the pinned release. Both configurations, tests and GN audits passed; report: `work/foundation-update-notices-retry1/UPDATE_REPORT.md`. The staged snapshot includes the generated notice review draft and has 53,283 verified manifest entries. Empty-output Debug and Release builds, GN checks and all local tests passed; see `docs/extraction.md` for timings, sizes and limitations.

## Unix certificate-directory trust fixture (2026-12-06 UTC)

- Extended the deterministic TLS fixture to place the test trust anchor in `SSL_CERT_DIR` while `SSL_CERT_FILE` points to an empty file. The request succeeds only through the directory trust path; the no-trust rejection and file-based trust cases remain covered.
- Debug and Release runtime suites passed against the staged sysroot build. A new extracted snapshot containing the updated fixture passed source-manifest verification, clean Debug and Release builds, `gn check`, and the full test suite. Results and measured build sizes are in `docs/extraction.md`.
- This validates the Unix directory loading path for one PEM certificate. It does not verify system bundle precedence, hash-named OpenSSL directories, public CA interoperability or revocation behavior.

## Certificate-chain validation fixture (2026-12-06 UTC)

- Replaced the single self-signed server test with a generated root CA, intermediate CA and SAN-bearing server certificate. OpenSSL validates the chain before the Foundation request; Foundation rejects the chain without its root and accepts it when that root is loaded from either `SSL_CERT_FILE` or `SSL_CERT_DIR`.
- The updated fixture passed against Debug and Release binaries and in a fresh extracted sysroot snapshot. Clean Debug/Release builds, all tests, `gn check` and manifest verification passed. Timings are in `docs/extraction.md`.
- This is local PKI path-building evidence. Public CA interoperability, certificate revocation, AIA fetching, policy constraints, and the full upstream blocklist remain outside the tested cases.

## GN consumer integration instructions

- Added `docs/architecture.md` with a concrete Chromium-root GN target example, pinned build requirements, root target inclusion, Chromium runtime initialization order, and context/task shutdown lifetime guidance.
- This documents source-tree integration only. A foreign GN root cannot import Chromium as an ordinary library; the app target must be added to the Chromium GN root or to a maintained overlay. No portable binary SDK or external GN wrapper target exists.

## Optional ccache developer builds

- Added `FOUNDATION_CCACHE=1` to `tools/build.sh` and `tools/extracted-build.sh`; GN uses its supported `cc_wrapper="ccache"`. Default remains uncached, and ccache is an unpinned host utility.
- On this host ccache 4.12.3 had a 5 GiB limit and 3.1 GiB in use before the experiment. The first ccache Debug build and full suite passed in 2:08.66 but was cold for this compiler command set. A subsequent rebuild after cleaning generated Ninja outputs added 2,707 cache hits with no increase in misses, and the rebuilt smoke executable passed. This supports incremental use; it is not a clean-build speed comparison or an acceptance measurement.

## Third-party notice draft generation

- Added pinned source URLs and SHA-256 values for the LLVM/Clang and GN license texts, fetched from their exact locked revisions. Bootstrap verifies these texts and regenerates the root `THIRD_PARTY_NOTICES` from the retained source tree; staged updates fetch the matching candidate texts and write candidate notices. Source verification reproduces and compares the notice draft.
- Current inventory: 36 `README.chromium` records, 44 license paths and 38 distinct license texts, including Chromium, NaïveProxy, Clang and GN. The generated 374,545-byte `THIRD_PARTY_NOTICES` is explicitly labeled a review draft.
- Distribution clearance remains blocked: the Debian sysroot archive is minimized and lacks complete per-package copyright metadata, and the all-component scope and other licensing obligations still need manual review. The notices file is not represented as complete.

## Upstream commit audit progress (initial pass)

- Audited the pinned import's `.gitignore` commit as repository hygiene and retained it; it changes no compiled code or runtime behavior.
- Audited `base: Remove Rust`: it removes Base/Crypto Rust targets and FFI, restores the C++ JSON parser and uses QUICHE's C++ Structured Headers parser. Foundation's JSON tests pass in Debug/Release; dedicated Structured Headers conformance tests and a complete Rust build-configuration audit remain open.
- Updated `docs/upstream-commit-inventory.md` with these decisions and a scoped decision for the test/source-minimization commit. At this initial pass, 3 of 92 records had explicit decisions; the overall downstream patch audit remained incomplete.

## Android-only compatibility commit audit (2026-12-06 UTC)

- Reviewed six Android-specific commits: network/base stubs, JNI Zero reduction, URL Android source selection, Java-template disabling and the atomic link dependency. Retained them provisionally because they are scoped to Android compatibility or reduced-build configuration and do not modify Linux behavior.
- Linux Debug/Release builds provide regression evidence only; Android build and runtime behavior remain explicitly unverified. The inventory now has decisions for 9 of 92 commits; 83 remain pending.
