# Upstream commit inventory (review pending)

Import root: `f44a65df491a7f6093cb2ab2e251c19fb58d3de4`; release commit: `d04efe1ea4477c2db24a7d0e2f068b3bee931e45`.
Commit subjects express upstream intent, not an audited decision. Files and commit history are a review index, not a substitute for comparing the import with the complete Chromium archive.

## `90336a85b7e517ae3746894bfc90cf3e438e6285` Add .gitignore

Files: `.gitignore`

Classification: repository hygiene / source import support. Decision: **retain**. It ignores generated Chromium toolchain/output directories and editor/Python artifacts only; it does not alter compiled sources or runtime behavior. Validation: the pinned source import and Foundation extraction/build succeeded with these generated paths excluded from version control.

## `7d192bbd2892bdce5d93a3b21c64b3b8cf2ad598` build: Remove tests and minimize

Files: `src/BUILD.gn`, `src/base/BUILD.gn`, `src/base/numerics/BUILD.gn`, `src/components/cbor/BUILD.gn`, `src/components/network_time/time_tracker/BUILD.gn`, `src/components/unexportable_keys/BUILD.gn`, `src/crypto/BUILD.gn`, `src/net/BUILD.gn`, `src/net/dns/BUILD.gn`, `src/net/dns/public/BUILD.gn`, `src/net/third_party/quiche/BUILD.gn`, `src/net/third_party/uri_template/BUILD.gn`, `src/net/tools/huffman_trie/BUILD.gn`, `src/net/tools/transport_security_state_generator/BUILD.gn`, `src/third_party/brotli/BUILD.gn`, `src/third_party/googletest/BUILD.gn`, `src/third_party/perfetto/gn/BUILD.gn`, `src/third_party/perfetto/src/base/BUILD.gn`, `src/third_party/perfetto/src/tracing/BUILD.gn`, `src/tools/grit/BUILD.gn`, `src/url/BUILD.gn`

Classification: test/source reduction and build infrastructure. Decision: **modify at the Foundation layer** by restoring a conservative extracted source closure and adding focused Foundation tests; do not re-enable every removed upstream test target without its dependency audit. The extraction and selected Debug/Release integration suites pass. Full upstream test coverage and a source-by-source completeness comparison remain outstanding.

## `c2546efb063f5df1f2b4d799ffcc7eb1ab51babb` base: Remove Rust

Files: `src/base/BUILD.gn`, `src/base/json/json_parser.cc`, `src/base/json/json_parser.h`, `src/base/json/json_reader.cc`, `src/base/logging.cc`, `src/base/logging/BUILD.gn`, `src/crypto/BUILD.gn`, `src/net/http/structured_headers.cc`

Classification: build infrastructure and implementation language reduction. Decision: **retain provisionally**. This removes Rust targets and FFI dependencies from Base/Crypto, reinstates the C++ JSON parser, and routes Structured Headers through QUICHE's C++ parser. Foundation's exercised paths use C++; nested JSON parse/serialize tests pass in Debug and Release. Dedicated Structured Headers conformance tests and a full audit of remaining Rust-enabled GN configuration are still required.

## `31bae8d4eea8d08dbd54b885e3ab3660dd58f40b` android: net: Add Android stubs

Files: `src/net/BUILD.gn`, `src/net/android/network_activation_request_stub.cc`, `src/net/android/network_library_stub.cc`, `src/net/android/radio_activity_tracker_stub.cc`, `src/net/base/BUILD.gn`

Classification: platform compatibility (Android). Decision: **retain**; the stubs replace JNI-backed Android network APIs for the non-browser embedding configuration and their GN source selection is Android-specific. Linux Debug/Release builds remain unaffected; Android compilation and runtime behavior are untested.

## `47feb56f19657a640023c199e6fb448b9ccc3dae` android: base: Add Android stubs

Files: `src/base/BUILD.gn`, `src/base/android/android_info_stub.cc`, `src/base/android/apk_info_stub.cc`, `src/base/android/application_status_listener_stub.cc`, `src/base/android/build_info_stub.cc`, `src/base/android/content_uri_utils_stub.cc`, `src/base/android/device_info_stub.cc`, `src/base/android/input_hint_checker.h`, `src/base/android/jni_android_stub.cc`, `src/base/android/sys_utils_stub.cc`, `src/base/android/virtual_document_path.cc`, `src/base/files/file_util_android.cc`, `src/base/message_loop/message_pump_android.cc`, `src/base/system/sys_info_android.cc`, `src/base/threading/platform_thread_android_stub.cc`, `src/base/uuid.h`

Classification: platform compatibility (Android). Decision: **retain**; the commit supplies Android base/JNI stubs and adjusts Android file/path handling to support the reduced embedding build. Linux Debug/Release builds remain unaffected; these stubs are not a validated replacement for browser/JNI services on Android.

## `f4bda65dba3918afdc8e60e7a9e0f16b6460dc8d` android: third_party/jni_zero: Remove JNI functions

Files: `src/third_party/jni_zero/BUILD.gn`, `src/third_party/jni_zero/jni_zero.cc`, `src/third_party/jni_zero/jni_zero.h`

Classification: platform compatibility / dependency reduction (Android). Decision: **retain provisionally**; it removes JNI Zero function implementations and dependencies for the reduced Android build. No Linux impact was observed in clean builds; Android callers and linking have not been validated.

## `d69431f04cb96f21fcc1fa3f3053ea0e39f738a3` android: url: Remove Android

Files: `src/url/BUILD.gn`

Classification: platform compatibility (Android). Decision: **retain provisionally**; it changes the URL GN source selection to omit Android-only code in this configuration. Linux URL targets build and pass tests; Android URL behavior is untested.

## `063389d65f1b42abe672add1b01a0ebe8d2adb6e` android: build: Disable Android java templates

Files: `src/build_overrides/build.gni`

Classification: build infrastructure (Android). Decision: **retain provisionally**; disabling Android Java templates is consistent with this C++-only reduced build and does not affect Linux GN generation. No Android build validates the consequence for consumers that still require generated Java targets.

## `5e20f934244244a8ae51657f6efc05e9d7fcab2f` android: base: Fix build adding extra -latomic

Files: `src/base/BUILD.gn`

Classification: platform compatibility (Android linking). Decision: **retain provisionally**; it adds the required atomic link dependency for Android Base. Linux clean Debug/Release builds pass and do not exercise this linker path; Android linking remains unverified.

## `682f1acc490abb3dea60a26e8260b58cd275131b` build: Disable build_with_chromium

Files: `src/build/config/gclient_args.gni`

Classification, decision, justification and validation: **pending review**.

## `74ea8d0808c5b3fdc39b0ed2a42d19f7d834a3dd` build: Force determinism in official build

Files: `src/build/config/compiler/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `da2e4505e6f115105b6dc0edcf930e17b99486f8` build: Never explicitly link clang_rt.builtins

Files: `src/build/config/clang/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `e42e9f8d323d17b6fd893672699f631d98824e78` build: Use thinlto max optimization for everything

Files: `src/build/config/BUILDCONFIG.gn`

Classification, decision, justification and validation: **pending review**.

## `7ee1e3e1d9a4b74f53cc2e311bf15ea1690d01af` build: Minimize sysroot creator script

Files: `src/build/linux/sysroot_scripts/generate_keyring.sh`, `src/build/linux/sysroot_scripts/reversion_glibc.py`, `src/build/linux/sysroot_scripts/sysroot_creator.py`

Classification, decision, justification and validation: **pending review**.

## `1b51d8038e793aa28b4822def6db9d9dc3d35ad5` tools: Remove Android arm64 custom profile path

Files: `src/build/config/compiler/pgo/BUILD.gn`, `src/tools/update_pgo_profiles.py`

Classification, decision, justification and validation: **pending review**.

## `c34dfa2119c5bd5c18b862240af4a33184c01694` components/embedder_support: Trim dependencies

Files: `src/components/embedder_support/BUILD.gn`, `src/components/embedder_support/user_agent_utils.cc`

Classification, decision, justification and validation: **pending review**.

## `9cdcd125267769dfea08d5ea5640c7bd7183f1d7` chrome: Parrot Google Chrome branding

Files: `src/chrome/app/theme/chromium/BRANDING`

Classification, decision, justification and validation: **pending review**.

## `3741d04fde4b0cea7d8db679d1871a208f034f3b` net, url: Remove icu

Files: `src/net/BUILD.gn`, `src/net/base/filename_util_icu_dummy.cc`, `src/net/base/net_string_util_icu_alternatives_dummy.cc`, `src/url/BUILD.gn`, `src/url/url_canon_icu_alternatives_dummy.cc`

Classification, decision, justification and validation: **pending review**.

## `c6026a38e48ba3bdf6d5b1d680cb673d99e6f12e` base: Don't fix Y2038 problem with icu

Files: `src/base/BUILD.gn`, `src/base/time/time.h`, `src/base/time/time_exploded_posix.cc`

Classification, decision, justification and validation: **pending review**.

## `3435ba30494dc4cd256ac436e8fd436f061078e7` base: Fix build for CPU yield

Files: `src/base/synchronization/lock_subtle.h`

Classification, decision, justification and validation: **pending review**.

## `b8d81e7ebd7140cf1a6c546a11a8fcc081069c33` libc++: Disable exceptions and RTTI

Files: `src/buildtools/third_party/libc++/BUILD.gn`, `src/buildtools/third_party/libc++abi/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `955d991c7aacb9e246f4073dc283ee59aea4a432` libc++: Fix noexception build

Files: `src/third_party/libc++/src/src/support/runtime/exception_pointer_msvc.ipp`

Classification, decision, justification and validation: **pending review**.

## `64d2befbceaa3c3b5111dffa6208949b94c1dd77` net/cert: Add SystemTrustStoreStaticUnix

Files: `src/net/cert/internal/system_trust_store.cc`

Classification, decision, justification and validation: **pending review**.

## `72fb43f8902ddd1d52d208425b880beb573cf1d7` net/cert: Use builtin verifier on Android and Linux

Files: `src/net/BUILD.gn`, `src/net/cert/ev_root_ca_metadata.h`, `src/net/features.gni`

Classification, decision, justification and validation: **pending review**.

## `cc0162e4f52e2715679bce18a65136d5cb11b509` net/cert: Handle AIA response in PKCS#7 format

Files: `src/net/cert/internal/cert_issuer_source_aia.cc`

Classification, decision, justification and validation: **pending review**.

## `c61ed0046f361d95784041e2a6617c75d89fff58` net/socket: Allow higher limits for proxies

Files: `src/net/socket/client_socket_pool_manager.cc`

Classification, decision, justification and validation: **pending review**.

## `80305a0dccaabb468887098f6d08097590cc8ec2` net/socket: Force tunneling for all sockets

Files: `src/net/socket/client_socket_pool_manager_impl.cc`

Classification, decision, justification and validation: **pending review**.

## `d18e48de05958f4e7dfb366a82173620bbb96022` net/socket: Use SO_REUSEPORT for server sockets

Files: `src/net/socket/tcp_socket_posix.cc`

Classification, decision, justification and validation: **pending review**.

## `74732a803498a890b5ea5ba42a81ccdb5013b8b6` net: Allow http proxies in proxy chains

Files: `src/net/base/proxy_chain.cc`, `src/net/http/http_proxy_connect_job.cc`, `src/net/http/http_proxy_connect_job.h`

Classification, decision, justification and validation: **pending review**.

## `44b379d1eab5b9ffed1c33472cdbe197d702af8e` net/dns: Fix iwyu on win

Files: `src/net/dns/host_resolver_system_task.cc`

Classification, decision, justification and validation: **pending review**.

## `5b02919a56ed813831ed6656594c0e7228b85f2a` net/spdy: Reduce warnings about RST on invalid streams

Files: `src/net/spdy/spdy_session.cc`

Classification, decision, justification and validation: **pending review**.

## `0898b860cf835aa34dde35ac1e80b1b2f4875887` net/spdy: Pad RST_STREAM frames

Files: `src/net/spdy/spdy_session.cc`

Classification, decision, justification and validation: **pending review**.

## `4f502fdb8ed1e5da46eaefe63e8d873972f6847e` net/spdy: Add support for HTTP/2 CONNECT Fast Open

Files: `src/net/spdy/spdy_proxy_client_socket.cc`, `src/net/spdy/spdy_proxy_client_socket.h`

Classification, decision, justification and validation: **pending review**.

## `6296dc59ff9c5b60d72772903d560dd07ec21401` net/quic: Add support for HTTP/3 CONNECT Fast Open

Files: `src/net/quic/quic_chromium_client_stream.cc`, `src/net/quic/quic_proxy_client_socket.cc`, `src/net/quic/quic_proxy_client_socket.h`

Classification, decision, justification and validation: **pending review**.

## `727eb766c9c34d79a1d29e5c554f7d23cf33383b` net/spdy: Support tunnel preamble requests

Files: `src/net/spdy/spdy_proxy_client_socket.cc`, `src/net/spdy/spdy_proxy_client_socket.h`

Classification, decision, justification and validation: **pending review**.

## `a281738f8d90037e13abc12f8a04cb65c35ecdd5` net/quic: Support tunnel preamble requests

Files: `src/net/quic/quic_proxy_client_socket.cc`, `src/net/quic/quic_proxy_client_socket.h`

Classification, decision, justification and validation: **pending review**.

## `241c33ff89c47f1f96b4ea84142fb633451a2885` net: Support preamble headers in ProxyDelegate

Files: `src/net/base/proxy_delegate.h`

Classification, decision, justification and validation: **pending review**.

## `df43683ee48bf3154676dfbd45992126a27cfef5` net/socket: Disable backup connection for preamble requests

Files: `src/net/socket/transport_client_socket_pool.cc`

Classification, decision, justification and validation: **pending review**.

## `1a9f41b0995be58036357a8ae4ceec50ec3218d3` third_party/brotli: Fix missing import in BUILD.gn

Files: `src/third_party/brotli/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `b7f87e9e290bd465570259345c039c0df57141ee` third_party/perfetto: Add libperfetto when build_with_chromium=false

Files: `src/third_party/perfetto/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `30e573a23f83ccd7cb8a9774f462c0b16591e49d` macos: allocator: Disable double registration check

Files: `src/base/allocator/early_zone_registration_apple.cc`

Classification, decision, justification and validation: **pending review**.

## `4eb2100bfde63457a448113f799b02abdc1ed303` arm: build: Support -mcpu= on ARM and ARM64

Files: `src/build/config/arm.gni`, `src/build/config/compiler/BUILD.gn`, `src/build/config/compiler_cpu_abi.gn`

Classification, decision, justification and validation: **pending review**.

## `036f927e361607aea27002f4b893fba74405c5f8` arm: build: Support ARM build without FPU

Files: `src/build/config/arm.gni`, `src/build/config/compiler/BUILD.gn`, `src/third_party/zlib/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `ffef80d477a492f8a5f7fc70431a7ff77b8d2161` mipsel: build: Work around MIPS floating point ABI passing in LTO

Files: `src/build/config/compiler/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `e9b696ac6b6b72e853eeb946598b1b562ac820f4` mipsel: build: Disable ELF CREL

Files: `src/build/config/compiler/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `1c79e7057231d6eb3939058326ba919cca16ce9d` mipsel: build: Fix -z execstack link error

Files: `src/build/config/compiler/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `1f332274db7b7a633438ce45d884c77739cfc2ee` mipsel: allocator: Fix mipsel build config

Files: `src/base/allocator/partition_allocator/partition_alloc.gni`

Classification, decision, justification and validation: **pending review**.

## `ba7fa6f32e32fe555686188eb994a2f07d24e0d9` mipsel: allocator: Disable musttail compile error

Files: `src/base/allocator/partition_allocator/src/partition_alloc/partition_alloc_base/compiler_specific.h`

Classification, decision, justification and validation: **pending review**.

## `d1ca193cf124436810449c7ba49cc31bcac6dbfe` mipsel: base: Disable lockfree assert

Files: `src/base/sampling_heap_profiler/lock_free_bloom_filter.h`

Classification, decision, justification and validation: **pending review**.

## `e5161dce213b2ea9c5fb9fa5f78688022538d931` loong64: boringssl: Enable support for loong64

Files: `src/third_party/boringssl/src/include/openssl/target.h`

Classification, decision, justification and validation: **pending review**.

## `cb556997336f42f00ff529574eecdf0aaacc24d0` openwrt: build: Add OpenWrt toolchains

Files: `src/build/config/BUILDCONFIG.gn`, `src/build/config/compiler/BUILD.gn`, `src/build/config/compiler_cpu_abi.gn`, `src/build/config/openwrt/BUILD.gn`, `src/build/toolchain/openwrt/BUILD.gn`

Classification, decision, justification and validation: **pending review**.

## `29ead6136c1f2e957eee48f98d60216bdfd7b39b` openwrt: base: Fix broken overloading of libc close in static build

Files: `src/base/files/scoped_file_linux.cc`

Classification, decision, justification and validation: **pending review**.

## `1b6f97a8db50249e2ed1376a42dd4c61205cfbf9` openwrt: allocator: Fix recommitted pages not being zeroed when madvise is not available.

Files: `src/base/allocator/partition_allocator/src/partition_alloc/page_allocator.h`, `src/base/allocator/partition_allocator/src/partition_alloc/page_allocator_internals_posix.h`

Classification, decision, justification and validation: **pending review**.

## `baf5044eb30014a8f7e447d023429f87ea4b91b6` openwrt: third_party/lss: Avoid naming conflict in fstatat64

Files: `src/third_party/lss/linux_syscall_support.h`

Classification, decision, justification and validation: **pending review**.

## `dd0a6694fe6f5a198dab26277819b42fc28668c8` openwrt: base: Disable lock-free assert on ARMv6

Files: `src/base/metrics/persistent_sample_map.cc`, `src/base/threading/thread_collision_warner.h`

Classification, decision, justification and validation: **pending review**.

## `0e7255c3c214000acacbc7baba8deeec19c2b359` openwrt: third_party: Disable lock-free assert on ARMv5

Files: `src/third_party/compiler-rt/src/lib/builtins/atomic.c`

Classification, decision, justification and validation: **pending review**.

## `dfa9f3e30cdda123e7954da37db2d24e6af1b381` openwrt: Disable C++ modules support

Files: `src/build/config/clang/clang.gni`

Classification, decision, justification and validation: **pending review**.

## `88878d1772fcb254f4d1d68716add987ce9d6b76` openwrt, windows: Use PartitionAlloc even in Cronet build to remove dependency on glibc

Files: `src/build_overrides/partition_alloc.gni`

Classification, decision, justification and validation: **pending review**.

## `051edd7d6c14a3458d2ea334c8d9cf8d5b3585c0` musl: libc++: Allow setting musl

Files: `src/buildtools/third_party/libc++/__config_site`

Classification, decision, justification and validation: **pending review**.

## `07fdaf242cad0a4c1dca8c7b0c5fb78cf519df45` musl: base: Remove use of mallinfo

Files: `src/base/process/process_metrics_posix.cc`, `src/base/trace_event/malloc_dump_provider.cc`

Classification, decision, justification and validation: **pending review**.

## `083c1b32efc537ef30cd5cb20543f94a4205ed30` musl: base: Fix stack trace printing

Files: `src/base/debug/stack_trace_posix.cc`

Classification, decision, justification and validation: **pending review**.

## `66383006dfe5d790e5f79bef5de058b272ed2da8` musl: base: Don't use memfd when unavailable

Files: `src/base/memory/platform_shared_memory_region_posix.cc`

Classification, decision, justification and validation: **pending review**.

## `d1af5b18e542d478dcf39369c7ff418a03372e97` musl: base: Work around thread_local breakage in musl 1.1.19

Files: `src/base/threading/platform_thread.h`

Classification, decision, justification and validation: **pending review**.

## `be844938f044efaebe6084bcdafc1bfeaf3bdbb2` musl: allocator: Fix __THROW and mallinfo

Files: `src/base/allocator/partition_allocator/src/partition_alloc/shim/allocator_shim_default_dispatch_to_partition_alloc.cc`, `src/base/allocator/partition_allocator/src/partition_alloc/shim/allocator_shim_internals.h`, `src/base/allocator/partition_allocator/src/partition_alloc/shim/allocator_shim_override_libc_symbols.h`

Classification, decision, justification and validation: **pending review**.

## `ae603dccd68512bb9760da654283fd3b26dc7961` musl: allocator: Avoid deadlock in pthread_atfork

Files: `src/base/allocator/partition_allocator/src/partition_alloc/partition_root.cc`

Classification, decision, justification and validation: **pending review**.

## `70cec9ece9d697f28e146ae0814ab65b0d3aac93` musl: allocator: Disable memory tagging

Files: `src/base/allocator/partition_allocator/partition_alloc.gni`

Classification, decision, justification and validation: **pending review**.

## `d403f187b119d79b00d2c292fab54b02043b23fd` musl: allocator: Disable ifunc on aarch64

Files: `src/base/allocator/partition_allocator/src/partition_alloc/aarch64_support.h`

Classification, decision, justification and validation: **pending review**.

## `091e991144d785ae190eb74fd9cb2c7a1d0336bc` musl: net: Fix DNS res_init

Files: `src/net/dns/dns_reloader.cc`, `src/net/dns/public/scoped_res_state.cc`, `src/net/dns/public/scoped_res_state.h`

Classification, decision, justification and validation: **pending review**.

## `337aaf92a558860b08f03fcf8bda43f7fbb37107` musl: third_party/lss: Fix missing sgidefs.h

Files: `src/third_party/lss/linux_syscall_support.h`

Classification, decision, justification and validation: **pending review**.

## `be2701d9e1b1e32af3d5c58e1af9a7636afb2d10` musl: third_party/perfetto: Support old Musl with missing pthread_getname_np

Files: `src/third_party/perfetto/include/perfetto/ext/base/thread_utils.h`

Classification, decision, justification and validation: **pending review**.

## `b8786b7dd9347a612de2493f3db6c642a0795621` musl: Disable copy_file_range

Files: `src/third_party/libc++/src/src/filesystem/operations.cpp`

Classification, decision, justification and validation: **pending review**.

## `120f39e68e21f545a54022ba0bfa56c81808415e` Add Naive

Files: `src/net/BUILD.gn`, `src/net/log/net_log_event_type_list.h`, `src/net/tools/naive/http_proxy_server_socket.cc`, `src/net/tools/naive/http_proxy_server_socket.h`, `src/net/tools/naive/naive_command_line.cc`, `src/net/tools/naive/naive_command_line.h`, `src/net/tools/naive/naive_config.cc`, `src/net/tools/naive/naive_config.h`, `src/net/tools/naive/naive_connection.cc`, `src/net/tools/naive/naive_connection.h`, `src/net/tools/naive/naive_padding_framer.cc`, `src/net/tools/naive/naive_padding_framer.h`, `src/net/tools/naive/naive_padding_socket.cc`, `src/net/tools/naive/naive_padding_socket.h`, `src/net/tools/naive/naive_protocol.cc`, `src/net/tools/naive/naive_protocol.h`, `src/net/tools/naive/naive_proxy.cc`, `src/net/tools/naive/naive_proxy.h`, `src/net/tools/naive/naive_proxy_bin.cc`, `src/net/tools/naive/naive_proxy_delegate.cc`, `src/net/tools/naive/naive_proxy_delegate.h`, `src/net/tools/naive/padding_utils.cc`, `src/net/tools/naive/padding_utils.h`, `src/net/tools/naive/preamble_getter.cc`, `src/net/tools/naive/preamble_getter.h`, `src/net/tools/naive/redirect_resolver.cc`, `src/net/tools/naive/redirect_resolver.h`, `src/net/tools/naive/socks5_server_socket.cc`, `src/net/tools/naive/socks5_server_socket.h`

Classification, decision, justification and validation: **pending review**.

## `e6ab71ea8b15733bbc137a885b081c98d68e0166` Add source import tool

Files: `CHROMIUM_VERSION`, `tools/build_test.sh`, `tools/build_test_stats.sh`, `tools/exclude.txt`, `tools/import-upstream.sh`, `tools/include.txt`, `tools/list-openwrt.sh`, `tools/list-tls-sni-stream.sh`, `tools/parse-pcap-stream.py`, `tools/parse_trust_anchors.py`, `tools/sample-chrome.sh`, `tools/sample-naive.sh`, `tools/sample-traffic.sh`

Classification, decision, justification and validation: **pending review**.

## `c1706a7b1dac22a3bbc2afa840f70ab6fe177fc5` Add README

Files: `LICENSE`, `README.md`, `USAGE.txt`, `src/config.json`

Classification, decision, justification and validation: **pending review**.

## `5aa732cb550d619ac9b1b71c770378bfae5d4d9e` Add build scripts

Files: `src/.gn`, `src/build.sh`, `src/get-clang.sh`, `src/get-openwrt.sh`, `src/get-sysroot.sh`

Classification, decision, justification and validation: **pending review**.

## `5c7298a389b265b4a0603bee34c5ad98d0fa839c` Add apk build

Files: `apk/.gitignore`, `apk/app/build.gradle.kts`, `apk/app/src/main/AndroidManifest.xml`, `apk/app/src/main/java/io/nekohasekai/sagernet/plugin/NativePluginProvider.kt`, `apk/app/src/main/java/io/nekohasekai/sagernet/plugin/PathProvider.kt`, `apk/app/src/main/java/io/nekohasekai/sagernet/plugin/PluginContract.kt`, `apk/app/src/main/java/io/nekohasekai/sagernet/plugin/naive/BinaryProvider.kt`, `apk/app/src/main/res/drawable/ic_launcher_foreground.xml`, `apk/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml`, `apk/app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml`, `apk/app/src/main/res/mipmap-hdpi/ic_launcher.png`, `apk/app/src/main/res/mipmap-hdpi/ic_launcher_round.png`, `apk/app/src/main/res/mipmap-mdpi/ic_launcher.png`, `apk/app/src/main/res/mipmap-mdpi/ic_launcher_round.png`, `apk/app/src/main/res/mipmap-xhdpi/ic_launcher.png`, `apk/app/src/main/res/mipmap-xhdpi/ic_launcher_round.png`, `apk/app/src/main/res/mipmap-xxhdpi/ic_launcher.png`, `apk/app/src/main/res/mipmap-xxhdpi/ic_launcher_round.png`, `apk/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png`, `apk/app/src/main/res/mipmap-xxxhdpi/ic_launcher_round.png`, `apk/app/src/main/res/values/ic_launcher_background.xml`, `apk/build.gradle`, `apk/gradle.properties`, `apk/gradle/wrapper/gradle-wrapper.jar`, `apk/gradle/wrapper/gradle-wrapper.properties`, `apk/gradlew`, `apk/gradlew.bat`, `apk/release.keystore`, `apk/settings.gradle`

Classification, decision, justification and validation: **pending review**.

## `4cf000cdb019700267b9409eb9027d19ab2926be` Support debug build

Files: `src/base/BUILD.gn`, `src/net/socket/client_socket_pool_manager.cc`

Classification, decision, justification and validation: **pending review**.

## `e945bbec23dc77a2c02522102dec396ef0dcd779` Add continuous integration and tests

Files: `.github/workflows/build.yml`, `src/get-android-sys.sh`, `tests/basic.py`, `tests/basic.sh`, `tests/qemu-howto.md`

Classification, decision, justification and validation: **pending review**.

## `11c798a9894077492316c9972d2090b0b141969e` Lower Windows SDK requirement

Files: `src/base/win/windows_version.cc`, `src/build/config/win/BUILD.gn`, `src/build/toolchain/win/setup_toolchain.py`, `src/build/vs_toolchain.py`

Classification, decision, justification and validation: **pending review**.

## `2655ebc38ceaeae4e755b4c9ab493827dfc6474a` Fix quic locally trusted cert roots

Files: `src/net/tools/naive/naive_proxy_bin.cc`

Classification, decision, justification and validation: **pending review**.

## `d6ba2a2e55416294bca1ae87499bfb31d94ccd4d` Improve tests

Files: `tests/basic.py`, `tests/ssl_cert_file.py`

Classification, decision, justification and validation: **pending review**.

## `dad448f38671afdd9a9389e3197fa2dfc29d1804` Try to fix crash queued reads after disconnect

Files: `src/net/tools/naive/naive_connection.cc`

Classification, decision, justification and validation: **pending review**.

## `e78d109a1d49a581be8f9a91dc93f11ec2ef19fb` net/socket: Improve force tunneling

Files: `src/net/socket/client_socket_pool.cc`, `src/net/socket/client_socket_pool_manager_impl.cc`

Classification, decision, justification and validation: **pending review**.

## `00e07251fbb72bee16ab4384dd2043b8e4258192` Update sysroot riscv64 glibc version

Files: `src/build/linux/sysroot_scripts/reversion_glibc.py`

Classification, decision, justification and validation: **pending review**.

## `209545209301724bbc0cfc3eb16899646c81cce1` net/quic: Enable dynamic scaling of window size

Files: `src/net/third_party/quiche/src/quiche/quic/core/quic_constants.h`, `src/net/third_party/quiche/src/quiche/quic/core/quic_flow_controller.cc`, `src/net/third_party/quiche/src/quiche/quic/core/quic_session.cc`

Classification, decision, justification and validation: **pending review**.

## `367dae726487e5b6fb771f79c64f79b44c0191e5` naive: Set quic settings

Files: `src/net/tools/naive/naive_proxy_bin.cc`

Classification, decision, justification and validation: **pending review**.

## `0640ef8177cf31c7ef1b25d74e82bffab55d2e7c` Use NDJSON in netlog

Files: `src/net/tools/naive/naive_proxy_bin.cc`

Classification, decision, justification and validation: **pending review**.

## `77144595b9be5f8c51c5da28e646986f8ba0550d` naive: Soften old tunnel cleanup

Files: `src/net/tools/naive/naive_connection.h`, `src/net/tools/naive/naive_proxy.cc`

Classification, decision, justification and validation: **pending review**.

## `0539676ac91d9607caa00869b709e66643b91ac5` Update USAGE.txt

Files: `USAGE.txt`

Classification, decision, justification and validation: **pending review**.

## `23953c90e3b9f08f8d0c6ede92ae35f357af6f73` Block compromised eMudhra intermediates

Files: `src/net/cert/cert_verify_proc_blocklist.inc`

Classification, decision, justification and validation: **pending review**.

## `cd5fe462d79155b20f59e81a569d3c03a8d560a7` Update README.md

Files: `README.md`

Classification, decision, justification and validation: **pending review**.

## `d04efe1ea4477c2db24a7d0e2f068b3bee931e45` Update README.md

Files: `README.md`

Classification, decision, justification and validation: **pending review**.

