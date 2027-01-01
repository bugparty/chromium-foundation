#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tree=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
case ${1:-} in
  debug) out=Debug; mode='is_debug=true is_component_build=true' ;;
  debug-static) out=DebugStatic; mode='is_debug=true is_component_build=false' ;;
  release) out=Release; mode='is_debug=false is_component_build=false symbol_level=0' ;;
  *) echo "Usage: $0 debug|debug-static|release [x64|arm64]" >&2; exit 2 ;;
esac
# arm64 is cross-compiled on x86-64 into out/<Config>-arm64.
cpu=${2:-x64}
case $cpu in
  x64) ;;
  arm64) out=$out-arm64; mode+=' target_cpu="arm64"' ;;
  *) echo "Usage: $0 debug|debug-static|release [x64|arm64]" >&2; exit 2 ;;
esac
FOUNDATION_WORKTREE="$tree" "$root/tools/verify-source.py"
cd "$tree/src"
commit=$(python3 "$root/tools/lock-value.py" "$root/UPSTREAM.lock" naiveproxy_commit)
[[ $commit =~ ^[a-f0-9]{40}$ ]] || { echo "Invalid pinned commit" >&2; exit 1; }
[[ $(git -C "$tree" rev-parse HEAD) == "$commit" ]] || { echo 'Unexpected upstream revision' >&2; exit 1; }
[[ $cpu != arm64 ]] || "$root/tools/fetch-sysroot.sh" . arm64
cc_wrapper=
case ${FOUNDATION_CCACHE:-0} in
  0) ;;
  1)
    command -v ccache >/dev/null || { echo 'FOUNDATION_CCACHE=1 requires ccache on PATH' >&2; exit 1; }
    cc_wrapper=ccache
    ;;
  *) echo 'FOUNDATION_CCACHE must be 0 or 1' >&2; exit 2 ;;
esac
args="$mode
root_extra_deps = [ \"//foundation:foundation_smoke_test\", \"//foundation:base_io_test\", \"//foundation:http_stream_test\", \"//foundation:runtime_test\", \"//foundation:process_test\", \"//foundation:watcher_test\", \"//foundation:http_lifecycle_test\", \"//foundation:hsts_test\", \"//foundation:public_tls_test\", \"//foundation:brp_probe\", \"//foundation:structured_headers_test\", \"//foundation:process_edge_test\", \"//foundation:http_edge_test\", \"//foundation:foundation_lib\", \"//foundation:exceptions_test\", \"//foundation:icu_test\" ]
chrome_pgo_phase=0
is_clang=true
cc_wrapper = \"$cc_wrapper\"
use_sysroot=true
fatal_linker_warnings=false
treat_warnings_as_errors=false
is_cronet_build=true
use_udev=false
use_aura=false
use_ozone=false
use_gio=false
use_platform_icu_alternatives=false
icu_use_data_file=false
use_glib=false
is_perfetto_embedder=true
disable_file_support=true
enable_websockets=false
use_kerberos=false
disable_zstd_filter=false
enable_mdns=false
enable_reporting=false
include_transport_security_state_preload_list=true
enable_device_bound_sessions=false
enable_bracketed_proxy_uris=true
enable_quic_proxy_support=true
enable_disk_cache_sql_backend=false
use_nss_certs=false
enable_backup_ref_ptr_support=true
enable_dangling_raw_ptr_checks=false
use_clang_modules=false
use_cfi_icall=false"
./gn/out/gn gen "out/$out" --args="$args"
# FOUNDATION_GEN_ONLY=1 stops here. tools/extract.py only needs out/<Config>/args.gn.
[[ ${FOUNDATION_GEN_ONLY:-0} != 1 ]] || exit 0
./gn/out/gn check "out/$out" //foundation:foundation_smoke_test
./gn/out/gn check "out/$out" //foundation:base_io_test
./gn/out/gn check "out/$out" //foundation:http_stream_test
./gn/out/gn check "out/$out" //foundation:runtime_test
./gn/out/gn check "out/$out" //foundation:process_test
./gn/out/gn check "out/$out" //foundation:watcher_test
./gn/out/gn check "out/$out" //foundation:http_lifecycle_test
./gn/out/gn check "out/$out" //foundation:hsts_test
./gn/out/gn check "out/$out" //foundation:public_tls_test
./gn/out/gn check "out/$out" //foundation:brp_probe
./gn/out/gn check "out/$out" //foundation:structured_headers_test
./gn/out/gn check "out/$out" //foundation:process_edge_test
./gn/out/gn check "out/$out" //foundation:http_edge_test
./gn/out/gn check "out/$out" //foundation:foundation_lib
./gn/out/gn check "out/$out" //foundation:exceptions_test
./gn/out/gn check "out/$out" //foundation:icu_test
ninja -C "out/$out" foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test public_tls_test brp_probe structured_headers_test process_edge_test http_edge_test foundation_lib exceptions_test icu_test
