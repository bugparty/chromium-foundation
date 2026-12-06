#!/usr/bin/env bash
# Builds one sanitizer configuration in a prepared/extracted Foundation tree and
# runs the local suite under it. Usage: tools/sanitizer-check.sh TREE asan|tsan|ubsan
# TREE is a source tree with src/ (for example work/foundation-extracted-current).
# It edits TREE in place: applies patches/optional/0001 (libc++abi exceptions)
# and, for tsan, expects src/tools/memory/tsan_v2/ignores.txt (not in the reduced tree;
# restore it from the Chromium 154.0.8037.49 source archive).
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tree=$(cd "$1" && pwd); kind=${2:?asan|tsan|ubsan}
case $kind in asan) flag=is_asan; out=ASAN;; tsan) flag=is_tsan; out=TSAN;; ubsan) flag=is_ubsan_security; out=UBSAN;; *) exit 2;; esac
cd "$tree/src"
[[ $kind != tsan || -f tools/memory/tsan_v2/ignores.txt ]] || { echo "missing tools/memory/tsan_v2/ignores.txt" >&2; exit 1; }
patch -p1 -N --dry-run < "$root/patches/optional/0001-keep-libcxxabi-exceptions-for-sanitizers.patch" >/dev/null 2>&1 \
  && patch -p1 < "$root/patches/optional/0001-keep-libcxxabi-exceptions-for-sanitizers.patch" || true
targets="foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test public_tls_test structured_headers_test process_edge_test http_edge_test"
deps=$(for t in $targets; do printf '"//foundation:%s", ' "$t"; done)
mkdir -p "out/$out"
grep -v -E '^(is_debug|is_component_build|symbol_level|is_asan|is_tsan|is_ubsan|enable_backup_ref|enable_dangling|root_extra_deps)' out/Release/args.gn \
  | awk '/^  "\/\/foundation|^\]/{next} {print}' > "out/$out/args.gn"
cat >> "out/$out/args.gn" <<ARGS
is_debug = false
is_component_build = false
symbol_level = 1
$flag = true
enable_backup_ref_ptr_support = false
enable_dangling_raw_ptr_checks = false
root_extra_deps = [ $deps ]
ARGS
./gn/out/gn gen "out/$out"
ninja -C "out/$out" $targets
export ASAN_OPTIONS=detect_leaks=1 TSAN_OPTIONS=halt_on_error=0 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=0
o="out/$out"; fail=0
for t in foundation_smoke_test base_io_test runtime_test process_test process_edge_test watcher_test hsts_test; do
  timeout 300 "$o/$t" >/dev/null 2>"$o/$t.err" || { echo "FAIL $t"; fail=1; }
done
python3 foundation/tests/http_stream_fixture.py "$o/http_stream_test" >/dev/null 2>&1 || { echo FAIL stream; fail=1; }
python3 foundation/tests/http_lifecycle_fixture.py "$o/http_lifecycle_test" >/dev/null 2>&1 || { echo FAIL lifecycle; fail=1; }
python3 foundation/tests/http_edge_fixture.py "$o/http_edge_test" >/dev/null 2>&1 || { echo FAIL edge; fail=1; }
"$o/structured_headers_test" foundation/tests/structured_headers_data >/dev/null 2>&1 || { echo FAIL structured_headers; fail=1; }
if grep -l -E 'ERROR: AddressSanitizer|WARNING: ThreadSanitizer|runtime error:|LeakSanitizer' "$o"/*.err 2>/dev/null; then fail=1; fi
((fail)) && echo "$kind: FAILED" || echo "$kind: all local tests passed with no sanitizer reports"
exit $fail
