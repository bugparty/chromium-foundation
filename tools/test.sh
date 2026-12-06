#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tree=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
case ${1:-debug} in debug) out=Debug;; release) out=Release;; *) echo "Usage: $0 [debug|release]" >&2; exit 2;; esac
timeout 30s "$tree/src/out/$out/foundation_smoke_test"
timeout 30s "$tree/src/out/$out/base_io_test"
echo "Foundation $out smoke and base I/O tests passed"
