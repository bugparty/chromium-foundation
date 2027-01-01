#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tree=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
for cmd in python3 openssl timeout; do
  command -v "$cmd" >/dev/null || { echo "Missing test prerequisite: $cmd" >&2; exit 1; }
done
usage="Usage: $0 [debug|debug-static|release] [x64|arm64]"
case ${1:-debug} in debug) out=Debug;; debug-static) out=DebugStatic;; release) out=Release;; *) echo "$usage" >&2; exit 2;; esac
# arm64 tests need an arm64 machine (or an emulator registered to run arm64 programs).
case ${2:-x64} in x64) ;; arm64) out=$out-arm64;; *) echo "$usage" >&2; exit 2;; esac
timeout 30s "$tree/src/out/$out/foundation_smoke_test"
timeout 30s "$tree/src/out/$out/base_io_test"
timeout 30s "$tree/src/out/$out/runtime_test"
timeout 30s "$tree/src/out/$out/process_test"
timeout 60s "$tree/src/out/$out/process_edge_test"
timeout 30s "$tree/src/out/$out/watcher_test"
timeout 30s "$tree/src/out/$out/hsts_test"
timeout 30s "$tree/src/out/$out/brp_probe"
timeout 30s "$tree/src/out/$out/exceptions_test"
timeout 30s "$tree/src/out/$out/icu_test"
timeout 60s "$tree/src/out/$out/structured_headers_test" "$tree/src/foundation/tests/structured_headers_data" | tail -3
python3 "$tree/src/foundation/tests/http_stream_fixture.py" "$tree/src/out/$out/http_stream_test"
python3 "$tree/src/foundation/tests/http_lifecycle_fixture.py" "$tree/src/out/$out/http_lifecycle_test"
python3 "$tree/src/foundation/tests/http_edge_fixture.py" "$tree/src/out/$out/http_edge_test"
echo "Foundation $out runtime, base I/O, watchers, process, HTTP streaming and TLS tests passed"
