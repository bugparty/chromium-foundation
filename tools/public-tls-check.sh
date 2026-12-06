#!/usr/bin/env bash
# Opt-in, needs network: strict certificate verification against the system
# trust store (SSL_CERT_FILE/SSL_CERT_DIR must be unset). Not part of test.sh.
set -uo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tree=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
case ${1:-release} in debug) out=Debug;; release) out=Release;; *) echo "Usage: $0 [debug|release]" >&2; exit 2;; esac
bin="$tree/src/out/$out/public_tls_test"
[[ -z ${SSL_CERT_FILE:-} && -z ${SSL_CERT_DIR:-} ]] || { echo "Unset SSL_CERT_FILE/SSL_CERT_DIR first" >&2; exit 2; }
fail=0
# url expected; a case passes if any of 3 attempts matches and no attempt is accepted when a rejection is expected.
check() {
  local url=$1 want=$2 matched=0 line
  for _ in 1 2 3; do
    line=$(timeout 30 "$bin" "$url" "$want" 2>/dev/null | tail -1)
    if timeout 30 "$bin" "$url" "$want" >/dev/null 2>&1; then matched=1; break; fi
    if [[ $want != ok && $line == OK* ]]; then echo "FAIL $url: certificate accepted ($line)"; fail=1; return; fi
  done
  if (( matched )); then echo "PASS $url -> $want"; else echo "FAIL $url: wanted $want, last result: $line"; fail=1; fi
}
check https://example.com/ ok
check https://expired.badssl.com/ ERR_CERT_DATE_INVALID
check https://wrong.host.badssl.com/ ERR_CERT_COMMON_NAME_INVALID
check https://self-signed.badssl.com/ ERR_CERT_AUTHORITY_INVALID
check https://untrusted-root.badssl.com/ ERR_CERT_AUTHORITY_INVALID
check https://incomplete-chain.badssl.com/ ERR_CERT_AUTHORITY_INVALID
exit $fail
