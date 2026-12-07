#!/usr/bin/env bash
# Publish selected files under data/synoptic_charts/ onto the latest origin/main.
#
# Only the named paths change. Files that other workflows committed in the
# meantime (fronts, audits, browser probes) stay exactly as they are on main.
# The commit is built in a temporary index, so the working tree and the
# checkout's own index are not touched and later workflow steps keep their
# inputs.
#
# Usage: publish_synoptic_paths.sh "<commit message>" <path>...
#   Paths are relative to the repository root. A path that no longer exists in
#   the working tree is deleted on main; a directory is replaced as a whole.
# Environment (for tests): PUBLISH_REMOTE, PUBLISH_BRANCH, PUBLISH_ATTEMPTS,
#   PUBLISH_RETRY_DELAY (seconds, multiplied by the attempt number).
set -euo pipefail

message=${1:?commit message required}
shift
if [ "$#" -eq 0 ]; then
  echo "publish_synoptic_paths: no paths given" >&2
  exit 2
fi
for path in "$@"; do
  case "$path" in
    data/synoptic_charts/*) ;;
    *) echo "publish_synoptic_paths: refusing path outside data/synoptic_charts/: $path" >&2; exit 2 ;;
  esac
  case "$path" in
    *..*) echo "publish_synoptic_paths: refusing path with '..': $path" >&2; exit 2 ;;
  esac
done

remote=${PUBLISH_REMOTE:-origin}
branch=${PUBLISH_BRANCH:-main}
attempts=${PUBLISH_ATTEMPTS:-3}
delay=${PUBLISH_RETRY_DELAY:-5}
index=$(mktemp)
trap 'rm -f "$index"' EXIT

for attempt in $(seq 1 "$attempts"); do
  git fetch -q "$remote" "$branch"
  base=$(git rev-parse FETCH_HEAD)
  rm -f "$index"
  GIT_INDEX_FILE=$index git read-tree "$base"
  for path in "$@"; do
    GIT_INDEX_FILE=$index git rm -r -q --cached --ignore-unmatch -- "$path"
    if [ -e "$path" ]; then
      GIT_INDEX_FILE=$index git add -A -- "$path"
    fi
  done
  tree=$(GIT_INDEX_FILE=$index git write-tree)
  if [ "$tree" = "$(git rev-parse "$base^{tree}")" ]; then
    echo "No changes in: $*"
    exit 0
  fi
  commit=$(git commit-tree "$tree" -p "$base" -m "$message")
  if git push -q "$remote" "$commit:refs/heads/$branch"; then
    # Tree comparison only: works in blobless checkouts without fetching file contents.
    changed=$(git diff --name-status --no-renames "$base" "$commit")
    echo "Published $(printf '%s\n' "$changed" | wc -l | tr -d ' ') file(s) as ${commit:0:7}"
    printf '%s\n' "$changed" | head -n 20
    exit 0
  fi
  echo "Push rejected (attempt $attempt of $attempts); refetching main" >&2
  sleep $((attempt * delay))
done
echo "publish_synoptic_paths: giving up after $attempts attempts" >&2
exit 1
