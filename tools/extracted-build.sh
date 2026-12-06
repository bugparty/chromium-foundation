#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
case ${1:-} in debug) out=Debug;; release) out=Release;; *) echo "Usage: $0 debug|release" >&2; exit 2;; esac
python3 "$root/tools/verify-extraction.py"
cd "$root/src"
./gn/out/gn gen "out/$out" --args="$(cat "$root/config/$out.gn")"
for target in foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test; do
  ./gn/out/gn check "out/$out" "//foundation:$target"
done
ninja -C "out/$out" foundation_smoke_test base_io_test http_stream_test runtime_test process_test watcher_test http_lifecycle_test hsts_test
