# Status

Phase 0 has a working upstream Release baseline. Phase 1 has a small Foundation smoke and preliminary base I/O tests; the SDK is not complete.

- Initial reference checkout: `references/naiveproxy` at master, deliberately preserved.
- Candidate release: v154.0.8037.49-5, commit d04efe1ea4477c2db24a7d0e2f068b3bee931e45, verified against the remote tag and GitHub release.
- Host: Fedora Linux 44, Linux x86-64, 24 logical CPUs; initial available workspace space approximately 137 GiB.
- Upstream `src/build.sh` uses GN/Ninja, Clang, system libraries by default, and builds `naive`. It sets `disable_file_support=true`, `use_nss_certs=false`, `enable_backup_ref_ptr_support=false` and `enable_dangling_raw_ptr_checks=false`; their suitability for Foundation is unresolved.
- Upstream `tools/import-upstream.sh` rewrites history and deletes `src`; it must not be used as the update mechanism here.
- Source archive checksum, fully pinned host sysroot/dependencies, complete test coverage, patch inventory and measurements remain pending.
- `FilePathWatcher`'s common implementation is gated on `use_blink` in `src/base/BUILD.gn`; enabling its Linux implementation independently requires investigation and a clean build, rather than assuming the source listing makes it usable.
- The pinned upstream `80305a0dcc` commit explicitly says forced tunneling breaks ordinary HTTP client sockets through HTTP/1 proxies; a later commit also changes this code. No changes have yet been made.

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
