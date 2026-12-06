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
- Smoke verifies construction of a URLRequestContext configured for direct connections, URL parsing, a SHA-256 byte, ThreadPool task/reply, RunLoop, and ThreadPool shutdown. No request is issued; networking, certificate validation, JSON, filesystem and process requirements remain untested. Runtime and shutdown are only verified for this simple smoke.
- First run failed with SIGILL inside `ConfiguredProxyResolutionService` during default context construction. The backtrace identified the default proxy service path; supplying the native explicit direct proxy service and NetLog resolved this smoke failure. The root cause has not been fully investigated and system-proxy behavior remains unverified.
- The smoke inherits upstream Release flags, including disabled safety options and the unpinned system environment. The produced smoke executable is 12,057,744 bytes as built. Do not treat it as a release-ready or stripped SDK artifact.

## Debug dependency repair and bootstrap (2026-12-06 UTC)

- `patches/build/0002-gate-device-bound-key-dependency.patch` makes `//net` depend on `//components/unexportable_keys` only when device-bound sessions are enabled, matching the existing source guard. With the feature disabled, the pinned tree built the Debug Foundation smoke and upstream `naive`; upstream HTTP and HTTPS proxy smoke tests each passed 30/30. Enabling device-bound sessions is not validated; the reduced crypto target still lacks its implementation dependencies.
- `tools/bootstrap.sh` imported the pinned local Git commit into a new staged worktree and verified the downloaded Clang archive against the SHA-256 in pinned Chromium `DEPS`. GN is downloaded by pinned CIPD Git revision, but its archive has not been independently checksum-verified. Host system libraries and sysroot remain unpinned. The bootstrap refuses to overwrite an existing destination and retains failed stages and archives.
- A clean Debug build compiled and linked the Foundation smoke, but its wrapper exited 2 because the build script was edited while that very process was running, resulting in `unexpected EOF while looking for matching quote`. After updating the staged overlay and rerunning the final script, Debug `gn gen`, `gn check`, both Foundation executables and `tools/test.sh debug` passed. The rerun was incremental, not a clean build of the newly added base I/O target.
- `base_io_test` exercises RFC JSON parsing, serialization, nested values, UTF-8 and invalid input, plus temp directory, file reading/writing, bounded reads, enumeration, file length and memory mapping. It is a standalone CHECK-based test, not GoogleTest. Filesystem watchers, important file writer, process handling, networking and the remaining runtime requirements are not covered.
