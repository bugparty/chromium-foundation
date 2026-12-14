# NaïveProxy downstream patch audit

This is a scoped audit of the commits and build changes that touch the retained Foundation targets or their runtime configuration. The broad index in [upstream-commit-inventory.md](upstream-commit-inventory.md) lists 92 post-import commits, but it is only a locator. It does not yet classify every platform, allocator, performance or source-reduction change, and it is not a complete diff against Chromium's original archive. Items marked provisional are review decisions, not claims of complete security or interoperability validation.

## Build infrastructure and platform compatibility

| Patch / commit | Affected files or area | Purpose | Decision and justification | Validation |
| --- | --- | --- | --- | --- |
| Foundation `build/0001` | `src/BUILD.gn` | Connect `root_extra_deps` to `gn_all`. | Retain; this exposes independent GN targets without introducing a browser target. | Foundation targets generate, pass `gn check`, and build in clean Debug/Release. |
| Foundation `build/0002` | `src/net/BUILD.gn` | Gate `//components/unexportable_keys` on the disabled device-bound-session feature. | Retain provisionally; avoids the observed missing-provider link failure without adding a dummy crypto provider. | Foundation Debug/Release builds pass. Device-bound sessions and full NaïveProxy Debug remain unvalidated. |
| Foundation `build/0005` | `src/base/BUILD.gn`, `src/base/i18n/BUILD.gn` | Define a `//base:i18n` with what `net` and `url` need, and skip the targets that need Rust. | Retain while ICU is enabled. Together with `use_platform_icu_alternatives=false` it takes the stubs added by NaïveProxy `3741d04fde` out of the Foundation build. | `icu_test` passes in Debug, static Debug and Release (2026-12-13). |
| Foundation `build/0003` | `src/base/BUILD.gn` | Compile the Linux FilePathWatcher implementation without Blink. | Retain; it restores a required filesystem capability on Linux while leaving other platform conditions untouched. | Inotify watcher and descriptor tests pass in clean Debug/Release. |
| NaïveProxy `4cf000cdb0` | Debug build settings / upstream build files | Make upstream Debug builds possible. | Retain for investigation; Foundation Debug now builds, but the upstream NaïveProxy Debug link previously failed on unexportable-key symbols and is not yet revalidated after the gate. | Foundation Debug clean builds pass; upstream Debug is pending. |
| NaïveProxy `7d192bbd28` | Test and source import rules | Remove tests and minimize imported sources. | Modify at the project layer: retain the conservative source closure and Foundation fixtures; upstream tests and all their dependencies have not been restored. | Foundation suites pass; full upstream test coverage is pending. |
| NaïveProxy `e42e9f8d32`, `74ea8d0808`, `682f1acc49` | ThinLTO, determinism, `build_with_chromium` settings | Tune official builds and NaïveProxy's Chromium embedding mode. | Retain provisionally as upstream build configuration; Foundation overrides and supported release characteristics still need a full flag-by-flag review. | Clean Foundation Debug/Release pass; reproducibility across independent hosts is not established. |
| NaïveProxy Android, Windows, macOS, musl, OpenWrt, ARM and MIPS commits | Conditional platform files and GN config | Support non-Linux targets/toolchains. | Retain upstream files where they remain in the imported source; do not add Linux-specific edits to these paths. Linux x86-64 is the only validated platform. | Not tested on those platforms. |

The project build additionally pins a Debian Bullseye amd64 sysroot through the digest in `UPSTREAM.lock`. Bootstrap checks it against the pinned source's `sysroots.json` and runs Chromium's installer, which verifies the downloaded archive. This is a Foundation build choice, not a blanket change to Chromium's portable GN files.

## TLS, certificate handling and security

| Patch / commit | Affected files | Purpose | Decision and justification | Validation |
| --- | --- | --- | --- | --- |
| NaïveProxy `23953c90e3` | `src/net/cert/cert_verify_proc_blocklist.inc` | Add compromised eMudhra intermediate certificates to Chromium's blocklist. | Retain; it is a certificate-security measure and does not disable ordinary verification. | TLS fixture verifies rejection of an untrusted self-signed certificate. The named intermediates are not directly tested. |
| NaïveProxy `64d2befbce` | `src/net/cert/internal/system_trust_store.cc` | Load Unix trust roots from `SSL_CERT_FILE`, known certificate bundles and `SSL_CERT_DIR` directories. | Retain provisionally; this supplies Linux system trust without NSS and reports an empty trust store. Precedence across populated system bundles still needs coverage. | Clean Debug and Release TLS fixtures validate a root/intermediate/server chain, reject it without the root, and accept it through both `SSL_CERT_FILE` and `SSL_CERT_DIR`. Test host has no system CA bundle, so public-root acceptance is unverified. |
| NaïveProxy `72fb43f890` | `src/net/BUILD.gn`, `src/net/cert/ev_root_ca_metadata.h`, `src/net/features.gni` | Select the built-in verifier and Chrome Root Store behavior on Linux/Android. | Retain provisionally; consistent with Linux operation without NSS. Root-store policy, EV behavior and freshness require continued audit. | Invalid certificate rejection and explicit test trust pass. No public CA chain, EV or current-root-store test was run. |
| NaïveProxy `cc0162e4f5` | `src/net/cert/internal/cert_issuer_source_aia.cc` | Accept AIA issuer responses encoded as PKCS#7. | Retain provisionally as certificate-chain interoperability handling. | No AIA/PKCS#7 fixture yet. |
| NaïveProxy `2655ebc38c` | `src/net/tools/naive/naive_proxy_bin.cc` | Configure QUIC origin exceptions for locally trusted proxy certificates before the QUIC session pool is built. | Exclude with the NaïveProxy application. It is application-specific configuration; Foundation does not create its proxy context. | NaïveProxy executable is absent from the extracted target graph; no application-specific local-trust exception is used by Foundation tests. |

No TLS verification bypass was added. The local negative TLS test is intentional and must continue to reject untrusted certificates. HSTS is restored from the pinned Chromium commit and enabled, but the selected preload data is older than Chromium's 70-day validity window on the recorded host; see [security.md](security.md).

## Networking behavior and proxy-specific changes

| Patch / commit | Affected files | Purpose | Decision and justification | Validation |
| --- | --- | --- | --- | --- |
| NaïveProxy `80305a0dcc`, `e78d109a1d`; Foundation `network/0001` | `src/net/socket/client_socket_pool{,_manager_impl}.cc` | Force CONNECT tunneling for all sockets, then refine the rule. | Modify: restore Chromium's conditional tunneling behavior so ordinary HTTP clients and HTTP/1 proxy requests can send origin-form/absolute-form requests correctly. The two upstream changes are reviewed together. | Before the patch the local HTTP proxy saw CONNECT and the request failed; after it the fixture received an absolute-form GET. Direct HTTP, HTTPS, JSON POST and HTTP/2 fixtures pass. HTTPS through an HTTP proxy and WebSockets remain untested. |
| NaïveProxy `0898b860cf`; Foundation `network/0002` | `src/net/spdy/spdy_session.cc` | Send padded END_STREAM DATA before RST_STREAM to disguise proxy resets. | Remove from the shared HTTP/2 session implementation; it changes normal stream cancellation semantics and is not needed for a normal HTTP client. | Local HTTP/2 peer observed the extra DATA before the patch and a plain RST_STREAM afterward. Full Foundation Debug/Release suites pass. |
| NaïveProxy `4f502fdb8e`, `6296dc59ff`, `241c33ff89`, `a281738f8d`, `727eb766c9`, `df43683ee4` | Shared `net` proxy delegate, SPDY and QUIC proxy socket code | Add HTTP/2 or HTTP/3 CONNECT fast open and tunnel preamble requests. | Isolate at the application boundary for now: keep shared `//net` code because it is compiled as part of Chromium's network target, but exclude `//net:naive` and do not configure NaïveProxy's custom proxy delegate. These APIs could be used by another delegate; their ordinary-request side effects are not fully audited. | GN confirms the NaïveProxy executable target is removed and is not linked. Foundation exercises direct HTTP, HTTPS, HTTP/2 and streaming without a proxy delegate. No CONNECT fast-open or HTTP/3 test. |
| NaïveProxy `0640ef8177`, `367dae7264`, `77144595b9`, `dad448f386` | `src/net/tools/naive/*` | Change NaïveProxy netlog format, QUIC parameters and proxy tunnel cleanup/read handling. | Exclude with the NaïveProxy application directory; these changes do not belong in the independent Foundation executable. | The extracted tree omits `src/net/tools/naive`; `gn desc //net:naive` reports the target absent. Upstream proxy smoke was validated at the Phase 0 baseline before extraction. |
| NaïveProxy `74732a8034`, `c61ed0046f` | Proxy chain and proxy socket-pool limits | Expand proxy-chain handling and remove proxy-specific connection limits. | Retain upstream behavior provisionally; these are in the shared networking API and are not required by direct requests. Side effects under ordinary proxy loads need further tests. | Direct local HTTP/HTTPS works; proxy chain and high-concurrency proxy behavior are untested. |
| NaïveProxy `d18e48de05` | `src/net/socket/tcp_socket_posix.cc` | Enable `SO_REUSEPORT` for listening server sockets. | Retain provisionally; it is server-side and outside the Foundation HTTP client path. | No server socket fixture. |
| NaïveProxy `2095452093` | QUIC flow-control constants and session scaling | Enable dynamic scaling of QUIC flow-control windows. | Retain provisionally as a general QUIC performance change; its global effect should be measured before claiming suitability. | QUIC/HTTP/3 performance and interoperability were not tested. |

## Remaining audit work

All 92 post-import commits have a disposition and a validation statement in the table below (generated from the inventory). The limits:

- 34 entries are first-pass drafts flagged "needs human review"; about 8 were re-checked against the diff and the shipped tree, the rest only had their conditions verified.
- Retained shared-network patches mostly have direct-client coverage only, not dedicated tests; QUIC flow-control scaling and SO_REUSEPORT are unmeasured or untested.
- The commit locator cannot show source changes hidden by the upstream import include/exclude rules; that comparison was not done commit by commit.
- Android, Windows and macOS behavior is untested.

## All 92 commits

Generated by `tools/inventory-summary.py` from `upstream-commit-inventory.md`; edit the inventory, not this table. "re-checked" means a person or the assistant compared the entry with the diff and built tree; "needs human review" entries are first-pass drafts.

<!-- BEGIN GENERATED -->
92 commits: 52 retain provisionally; 30 drop (out of scope); 6 retain; 4 modify at the Foundation layer.

| Commit | Subject | Decision | Evidence or untested boundary | Review |
| --- | --- | --- | --- | --- |
| `90336a85b7` | Add .gitignore | retain | the pinned source import and Foundation extraction/build succeeded with these generated paths excluded from version control |  |
| `7d192bbd28` | build: Remove tests and minimize | modify at the Foundation layer | none recorded |  |
| `c2546efb06` | base: Remove Rust | retain provisionally | none recorded |  |
| `31bae8d4ee` | android: net: Add Android stubs | retain | none recorded |  |
| `47feb56f19` | android: base: Add Android stubs | retain | none recorded |  |
| `f4bda65dba` | android: third_party/jni_zero: Remove JNI functions | retain provisionally | none recorded |  |
| `d69431f04c` | android: url: Remove Android | retain provisionally | none recorded |  |
| `063389d65f` | android: build: Disable Android java templates | retain provisionally | none recorded |  |
| `5e20f93424` | android: base: Fix build adding extra -latomic | retain provisionally | none recorded |  |
| `682f1acc49` | build: Disable build_with_chromium | retain provisionally | `docs/upstream-patches.md` records clean Foundation Debug and Release builds for this commit together with `74ea8d0808` and `e42e9f8d32`; this audit did not rebuild | needs human review |
| `74ea8d0808` | build: Force determinism in official build | retain provisionally | `docs/upstream-patches.md` records clean Foundation Debug and Release builds for this commit; this audit did not rebuild | needs human review |
| `da2e4505e6` | build: Never explicitly link clang_rt.builtins | retain provisionally | no commit-specific build or link evidence was found in the repo docs; `docs/extraction.md` records empty-output Debug and Release builds of the snapshot as a whole, wh... | needs human review |
| `e42e9f8d32` | build: Use thinlto max optimization for everything | retain provisionally | `docs/upstream-patches.md` records clean Foundation Debug and Release builds for this commit; this audit did not rebuild | needs human review |
| `7ee1e3e1d9` | build: Minimize sysroot creator script | retain provisionally | none of the builder or keyring changes were exercised; the recorded sysroot checks cover the pinned digest, not these scripts | needs human review |
| `1b51d8038e` | tools: Remove Android arm64 custom profile path | drop (out of scope) | none; no Android build or PGO profile generation was run or read, and the Linux `pgo` branch was not changed by this diff |  |
| `c34dfa2119` | components/embedder_support: Trim dependencies | drop (out of scope) | none; the file was not built or tested here |  |
| `9cdcd12526` | chrome: Parrot Google Chrome branding | drop (out of scope) | none; no build or test was run for this file |  |
| `3741d04fde` | net, url: Remove icu | retain provisionally | no test covering IDN or non-ASCII hosts was examined here, so the behavior is not validated | needs human review |
| `c6026a38e4` | base: Don't fix Y2038 problem with icu | retain provisionally | x86-64 only |  |
| `3435ba3049` | base: Fix build for CPU yield | retain | the diff does not touch the x86-64 path; Linux Debug and Release builds are regression evidence only |  |
| `b8d81e7ebd` | libc++: Disable exceptions and RTTI | retain provisionally | not validated in this audit (diff read only; no build or test run) | needs human review |
| `955d991c7a` | libc++: Fix noexception build | drop (out of scope) | not built or tested in this audit; the exclusion is based on the include guard in the source, not on a Linux build |  |
| `64d2befbce` | net/cert: Add SystemTrustStoreStaticUnix | retain provisionally | not validated in this audit (diff read only; no build or test run) | needs human review |
| `72fb43f890` | net/cert: Use builtin verifier on Android and Linux | retain provisionally | not validated in this audit (diff read only; no build or test run) | needs human review |
| `cc0162e4f5` | net/cert: Handle AIA response in PKCS#7 format | retain provisionally | not validated in this audit (diff read only; no build or test run) | needs human review |
| `c61ed0046f` | net/socket: Allow higher limits for proxies | retain provisionally | not validated in this audit (diff read only; no build or test run) |  |
| `80305a0dcc` | net/socket: Force tunneling for all sockets | modify at the Foundation layer | not validated in this audit (diff read only; no build or test run) | re-checked |
| `d18e48de05` | net/socket: Use SO_REUSEPORT for server sockets | retain provisionally | not validated in this audit (diff read only; no build or test run) |  |
| `74732a8034` | net: Allow http proxies in proxy chains | retain provisionally | not validated in this audit (diff read only; no build or test run) |  |
| `44b379d1ea` | net/dns: Fix iwyu on win | drop (out of scope) | not built or tested in this audit; the Windows-only guard is visible in the diff, but no Linux build was observed |  |
| `5b02919a56` | net/spdy: Reduce warnings about RST on invalid streams | retain | not validated in this audit (diff read only; no build or test run) |  |
| `0898b860cf` | net/spdy: Pad RST_STREAM frames | modify at the Foundation layer | `docs/upstream-patches.md` records that a local HTTP/2 peer saw the extra DATA frame before the patch and a plain RST_STREAM after; the repo logs `foundation-h2-reset-... | needs human review |
| `4f502fdb8e` | net/spdy: Add support for HTTP/2 CONNECT Fast Open | retain provisionally | `docs/upstream-patches.md` records no CONNECT fast-open test; this behavior was not exercised in this audit |  |
| `6296dc59ff` | net/quic: Add support for HTTP/3 CONNECT Fast Open | retain provisionally | `docs/upstream-patches.md` records no HTTP/3 or CONNECT fast-open test, and Foundation's exercised paths (direct HTTP, HTTPS, HTTP/2) do not reach the HTTP/3 stream ch... |  |
| `727eb766c9` | net/spdy: Support tunnel preamble requests | retain provisionally | none performed in this audit; no preamble test is recorded |  |
| `a281738f8d` | net/quic: Support tunnel preamble requests | retain provisionally | none performed in this audit; no HTTP/3 test is recorded in `docs/upstream-patches.md` |  |
| `241c33ff89` | net: Support preamble headers in ProxyDelegate | retain provisionally | no behavior test; the header changes are only evidenced by the diff, and any Linux build evidence is regression-only |  |
| `df43683ee4` | net/socket: Disable backup connection for preamble requests | retain provisionally | no pool test or preamble test is recorded or was run in this audit |  |
| `1a9f41b099` | third_party/brotli: Fix missing import in BUILD.gn | retain | whether the Foundation Debug/Release GN generation used this import is undetermined from this audit; no UBSan build was seen |  |
| `b7f87e9e29` | third_party/perfetto: Add libperfetto when build_with_chromium=false | retain provisionally | none recorded |  |
| `30e573a23f` | macos: allocator: Disable double registration check | drop (out of scope) | no macOS build or test was seen, and the GN source selection for this file was not checked here, so whether Foundation's tree compiles it is undetermined; Linux builds... | needs human review |
| `4eb2100bfd` | arm: build: Support -mcpu= on ARM and ARM64 | retain provisionally | no ARM build was run; Linux x86-64 Debug/Release builds are regression evidence only, and Android and other ARM targets are untested | needs human review |
| `036f927e36` | arm: build: Support ARM build without FPU | retain provisionally | no build or test was run for this entry in this audit | needs human review |
| `ffef80d477` | mipsel: build: Work around MIPS floating point ABI passing in LTO | retain provisionally | no build or link was run in this audit | needs human review |
| `e9b696ac6b` | mipsel: build: Disable ELF CREL | retain provisionally | no build was run in this audit; the CREL behavior on MIPS is untested | needs human review |
| `1c79e70572` | mipsel: build: Fix -z execstack link error | retain provisionally | no link was run in this audit; MIPS link output and runtime behavior are untested | needs human review |
| `1f332274db` | mipsel: allocator: Fix mipsel build config | retain provisionally | not run in this audit; PartitionAlloc on mipsel and mips64el is untested | needs human review |
| `ba7fa6f32e` | mipsel: allocator: Disable musttail compile error | retain provisionally | not run in this audit; mipsel behavior of PartitionAlloc code that uses `PA_MUSTTAIL` is untested | needs human review |
| `d1ca193cf1` | mipsel: base: Disable lockfree assert | retain provisionally | not run in this audit; mipsel concurrency behavior of the bloom filter is untested | needs human review |
| `e5161dce21` | loong64: boringssl: Enable support for loong64 | retain provisionally | not run in this audit; LoongArch BoringSSL is untested | needs human review |
| `cb55699733` | openwrt: build: Add OpenWrt toolchains | retain provisionally | no OpenWrt toolchain build or static link was run in this audit; OpenWrt is untested | needs human review |
| `29ead6136c` | openwrt: base: Fix broken overloading of libc close in static build | retain provisionally | not run in this audit; the ownership-enforcement behavior in OpenWrt static builds is removed and untested | needs human review |
| `1b6f97a8db` | openwrt: allocator: Fix recommitted pages not being zeroed when madvis | retain provisionally | not run in this audit; OpenWrt kernels without `madvise` are untested | needs human review |
| `baf5044eb3` | openwrt: third_party/lss: Avoid naming conflict in fstatat64 | retain provisionally | diff inspection only; no gn gen, build or test was run for this entry | needs human review |
| `dd0a6694fe` | openwrt: base: Disable lock-free assert on ARMv6 | drop (out of scope) | diff inspection only; no build or test was run |  |
| `0e7255c3c2` | openwrt: third_party: Disable lock-free assert on ARMv5 | drop (out of scope) | diff inspection only; no build or test was run |  |
| `dfa9f3e30c` | openwrt: Disable C++ modules support | drop (out of scope) | diff inspection only; no gn gen, build or test was run for this entry |  |
| `88878d1772` | openwrt, windows: Use PartitionAlloc even in Cronet build to remove de | retain provisionally | GN defaults were read but `gn gen` and a build were not run, so the resulting `use_partition_alloc` value and allocator behavior are not confirmed here | needs human review |
| `051edd7d6c` | musl: libc++: Allow setting musl | drop (out of scope) | diff inspection and tree grep only; no build or test was run |  |
| `07fdaf242c` | musl: base: Remove use of mallinfo | drop (out of scope) | diff inspection only; no build or test was run |  |
| `083c1b32ef` | musl: base: Fix stack trace printing | drop (out of scope) | diff inspection only; no build or test was run |  |
| `66383006df` | musl: base: Don't use memfd when unavailable | drop (out of scope) | diff inspection only; no build or test was run |  |
| `d1af5b18e5` | musl: base: Work around thread_local breakage in musl 1.1.19 | retain provisionally | diff inspection and tree grep only; no build or test was run |  |
| `be844938f0` | musl: allocator: Fix __THROW and mallinfo | drop (out of scope) | diff inspection and tree grep only; no build or test was run, and the glibc allocator shim was not exercised by this entry | needs human review |
| `ae603dccd6` | musl: allocator: Avoid deadlock in pthread_atfork | retain provisionally | not run in this audit | needs human review |
| `70cec9ece9` | musl: allocator: Disable memory tagging | retain provisionally | not run | needs human review |
| `d403f187b1` | musl: allocator: Disable ifunc on aarch64 | retain provisionally | not run | needs human review |
| `091e991144` | musl: net: Fix DNS res_init | retain provisionally | not run; musl DNS resolution is untested and Linux Debug/Release builds are regression evidence only |  |
| `337aaf92a5` | musl: third_party/lss: Fix missing sgidefs.h | retain provisionally | not run; MIPS is outside the Foundation's Linux x86-64 scope, so no evidence is claimed for it |  |
| `be2701d9e1` | musl: third_party/perfetto: Support old Musl with missing pthread_getn | retain provisionally | no tracing or thread-name test was checked; Linux Debug/Release builds are regression evidence only | re-checked |
| `b8786b7dd9` | musl: Disable copy_file_range | retain provisionally | not run; musl filesystem copy behavior is untested |  |
| `120f39e68e` | Add Naive | drop (out of scope) | nothing was built or run for this target |  |
| `e6ab71ea8b` | Add source import tool | retain provisionally | not validated in this audit; the include and exclude lists were not re-run against the pinned Chromium archive |  |
| `c1706a7b1d` | Add README | drop (out of scope) | none required; the commit has no build or runtime effect on the retained code |  |
| `5aa732cb55` | Add build scripts | drop (out of scope) | not run; the interpreter change and build flags are unvalidated for Foundation | needs human review |
| `5c7298a389` | Add apk build | drop (out of scope) | none |  |
| `4cf000cdb0` | Support debug build | retain provisionally | no build was run in this pass | needs human review |
| `e945bbec23` | Add continuous integration and tests | drop (out of scope) | none |  |
| `11c798a989` | Lower Windows SDK requirement | drop (out of scope) | none |  |
| `2655ebc38c` | Fix quic locally trusted cert roots | drop (out of scope) | none |  |
| `d6ba2a2e55` | Improve tests | drop (out of scope) | none |  |
| `dad448f386` | Try to fix crash queued reads after disconnect | drop (out of scope) | none |  |
| `e78d109a1d` | net/socket: Improve force tunneling | modify at the Foundation layer | no build or test was run | needs human review |
| `00e07251fb` | Update sysroot riscv64 glibc version | drop (out of scope) | none |  |
| `2095452093` | net/quic: Enable dynamic scaling of window size | retain provisionally | no build or test was run |  |
| `367dae7264` | naive: Set quic settings | drop (out of scope) | none |  |
| `0640ef8177` | Use NDJSON in netlog | drop (out of scope) | nothing was built or run for this commit in this audit |  |
| `77144595b9` | naive: Soften old tunnel cleanup | drop (out of scope) | nothing was built or run for this commit in this audit; no test output was observed |  |
| `0539676ac9` | Update USAGE.txt | drop (out of scope) | text-only change; nothing was built, and the binary's behavior was not checked against the text in this audit |  |
| `23953c90e3` | Block compromised eMudhra intermediates | retain provisionally | nothing was built or run for this change in this audit | needs human review |
| `cd5fe462d7` | Update README.md | drop (out of scope) | documentation text only; nothing was built or run |  |
| `d04efe1ea4` | Update README.md | drop (out of scope) | documentation text only; nothing was built or run |  |
<!-- END GENERATED -->
