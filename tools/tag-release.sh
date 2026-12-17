#!/usr/bin/env bash
# Tags origin/main as a release and pushes the tag. Pushing a v* tag makes
# .github/workflows/release-source.yml build, test and publish a public GitHub release.
#
# Usage: tools/tag-release.sh [--yes] VERSION SUMMARY
# e.g.   tools/tag-release.sh v0.2.2 "what changed, in one line"
# VERSION must be vMAJOR.MINOR.PATCH and newer than every tag on origin. The tag is annotated
# "Foundation VERSION: SUMMARY". It asks before creating anything; --yes skips the question.
set -euo pipefail

die() { echo "tag-release: $*" >&2; exit 1; }

yes=0
if [[ ${1:-} == --yes ]]; then yes=1; shift; fi
[[ $# -eq 2 && -n $2 ]] || die 'usage: tools/tag-release.sh [--yes] VERSION SUMMARY'
version=$1 summary=$2
[[ $version =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || die "not vMAJOR.MINOR.PATCH: $version"

cd "$(dirname "${BASH_SOURCE[0]}")/.."
git fetch --quiet origin main
tags=$(git ls-remote --tags --refs origin 'v*' | sed 's|.*refs/tags/||')
if grep -qxF "$version" <<<"$tags"; then die "$version is already on origin"; fi
git rev-parse -q --verify "refs/tags/$version" >/dev/null &&
  die "$version exists locally but not on origin; delete it with: git tag -d $version"
latest=$(sort -V <<<"$tags" | tail -n 1)
if [[ -n $latest && $(printf '%s\n' "$latest" "$version" | sort -V | tail -n 1) != "$version" ]]; then
  die "$version is older than $latest"
fi

commit=$(git rev-parse 'refs/remotes/origin/main^{commit}')
echo "Latest release tag: ${latest:-none}"
echo "New tag:            $version on origin/main"
git log -1 --format='Commit:             %h %s' "$commit"
if [[ $yes -eq 0 ]]; then
  read -r -p "Push it and publish a public release? [y/N] " answer || answer=
  [[ $answer == [yY] ]] || die "nothing was tagged"
fi

git tag -a "$version" "$commit" -m "Foundation $version: $summary"
if ! git push --quiet origin "refs/tags/$version"; then
  git tag -d "$version" >/dev/null
  die "push failed; the local tag was removed"
fi
echo "Pushed $version. Follow the build with: gh run list --workflow release-source.yml --limit 1"
