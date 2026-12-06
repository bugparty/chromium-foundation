#!/usr/bin/env bash
# Failure-injection checks for tools/update.py: every failure must leave the active
# source tree, the project checkout and any pre-existing destination untouched.
# Needs network (the updater queries Chromium/Gitiles before it fails on some cases).
set -uo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
active=${FOUNDATION_WORKTREE:-"$root/work/foundation"}
scratch=$(mktemp -d "$root/work/.update-failure-test.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
tag=v154.0.8037.49-5
good=$(git -C "$root/references/naiveproxy" rev-parse "refs/tags/$tag^{commit}")
other=$(git -C "$root/references/naiveproxy" rev-parse "refs/tags/v154.0.8037.49-4^{commit}")
fingerprint() { { git -C "$active" rev-parse HEAD; git -C "$active" diff | sha256sum; git -C "$active" status --porcelain | sha256sum;
  git -C "$root" rev-parse HEAD; git -C "$root" status --porcelain | sha256sum; } | sha256sum; }
[[ -z $(git -C "$root" status --porcelain) ]] || { echo "commit or stash local changes first: updater requires a clean project tree" >&2; exit 2; }
before=$(fingerprint); fail=0
# check NAME EXPECTED-TEXT CMD...: the command must fail, print EXPECTED-TEXT (so it
# failed for the intended reason, not for e.g. a dirty checkout), and change nothing.
check() {
  local name=$1 want=$2; shift 2
  "$@" >"$scratch/$name.out" 2>&1; local rc=$?
  if ! grep -q -- "$want" "$scratch/$name.out"; then echo "FAIL $name: expected message '$want' not seen:"; tail -2 "$scratch/$name.out"; fail=1; fi
  local after; after=$(fingerprint)
  if [[ $rc -eq 0 ]]; then echo "FAIL $name: updater succeeded unexpectedly"; fail=1
  elif [[ $after != "$before" ]]; then echo "FAIL $name: active or project state changed"; fail=1
  else echo "PASS $name (exit $rc; active and project state unchanged)"; fi
}
python=python3
u="$root/tools/update.py"
check mismatched-commit "not requested commit" $python "$u" "$tag" "$other" --destination "$scratch/d1"
[[ -f $scratch/d1/UPDATE_REPORT.md && ! -d $scratch/d1/project ]] && grep -q FAILED "$scratch/d1/UPDATE_REPORT.md" \
  && echo "PASS mismatched-commit report: FAILED, no staged project" || { echo "FAIL mismatched-commit report"; fail=1; }
check overlaps-active "overlaps the active" $python "$u" "$tag" "$good" --destination "$active/src/inside"
[[ ! -e $active/src/inside ]] && echo "PASS overlaps-active: nothing created" || { echo "FAIL overlaps-active created a path"; fail=1; }
mkdir "$scratch/existing"; echo keep > "$scratch/existing/marker"
check existing-destination "FileExistsError" $python "$u" "$tag" "$good" --destination "$scratch/existing"
[[ $(cat "$scratch/existing/marker") == keep && $(ls "$scratch/existing" | wc -l) -eq 1 ]] \
  && echo "PASS existing-destination: contents untouched" || { echo "FAIL existing-destination modified"; fail=1; }
head -c 4096 /dev/zero > "$scratch/short.tar.xz"
check truncated-archive "size mismatch" $python "$u" "$tag" "$good" --archive "$scratch/short.tar.xz" --destination "$scratch/d2"
grep -q 'size mismatch' "$scratch/d2/UPDATE_REPORT.md" && [[ ! -d $scratch/d2/project ]] \
  && echo "PASS truncated-archive: rejected before staging a project" || { echo "FAIL truncated-archive handling"; fail=1; }
check bad-commit-format "invalid tag or commit" $python "$u" "$tag" "not-a-commit" --destination "$scratch/d3"
[[ ! -e $scratch/d3 ]] && echo "PASS bad-commit-format: nothing created" || { echo "FAIL bad-commit-format created a path"; fail=1; }
exit $fail
