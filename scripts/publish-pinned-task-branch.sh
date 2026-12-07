#!/usr/bin/env bash
set -euo pipefail

die() {
  printf 'publish-pinned-task-branch: %s\n' "$*" >&2
  exit 1
}

[[ $# -eq 0 ]] || die "run from the task branch without arguments"
ref="$(git symbolic-ref --quiet HEAD)" || die "check out the task branch first"
[[ "$ref" =~ ^refs/heads/(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*$ ]] ||
  die "not a Factory task branch: $ref"
branch="${ref#refs/heads/}"

# An empty lease prevents updates, but Git treats a same-tip push as an
# up-to-date no-op with exit status zero. Require a new-ref porcelain record
# for this exact refspec before writing the normal upstream settings.
if ! result="$(git push --porcelain --no-follow-tags --recurse-submodules=no --force-with-lease="$ref:" origin "$ref:$ref")"; then
  printf '%s\n' "$result" >&2
  die "first push failed. Inspect remote branch ownership before retrying."
fi
printf '%s\n' "$result"
if ! awk -F '\t' -v mapping="$ref:$ref" '$1 == "*" && $2 == mapping { created = 1 } END { exit !created }' <<<"$result"; then
  die "first push did not create a new remote ref. Inspect remote branch ownership before retrying."
fi

if ! git config --local "branch.$branch.remote" origin ||
   ! git config --local "branch.$branch.merge" "$ref"; then
  die "remote branch was created but tracking setup failed. Repair local tracking without repeating the first push."
fi
