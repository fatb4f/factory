#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
helper="$script_dir/create-task-worktree.sh"
test_root="$(mktemp -d)"

cleanup() {
  case "$test_root" in
    /tmp/*) rm -rf -- "$test_root" ;;
    *) echo "refusing to remove unexpected test path: $test_root" >&2 ;;
  esac
}
trap cleanup EXIT

fail() {
  echo "test-create-task-worktree: $*" >&2
  exit 1
}

expect_failure() {
  if "$@" >"$test_root/expected-failure.log" 2>&1; then
    fail "command unexpectedly succeeded: $*"
  fi
}

expect_error() {
  local message="$1"
  shift
  expect_failure "$@"
  grep -Fq -- "$message" "$test_root/expected-failure.log" ||
    fail "expected '$message': $(cat "$test_root/expected-failure.log")"
}

(cd "$script_dir/.." && CUE_REGISTRY=none cue export ./ivac -e worktreeProfile --out json >/dev/null)

remote="$test_root/origin.git"
seed="$test_root/seed"
canonical="$test_root/factory"
worktrees="$test_root/worktrees"

git init --bare --initial-branch=main "$remote" >/dev/null
git init -b main "$seed" >/dev/null
git -C "$seed" config user.name "Factory workflow test"
git -C "$seed" config user.email "workflow-test@example.invalid"
mkdir -p "$seed/contracts/state" "$seed/cue.mod" "$seed/ivac" "$seed/scripts" "$seed/unrelated"
cp "$script_dir/../contracts/state/project-worktree.cue" "$seed/contracts/state/"
cat >"$seed/cue.mod/module.cue" <<'EOF'
module: "github.com/fatb4f/factory"
language: version: "v0.16.0"
EOF
cat >"$seed/ivac/worktree.cue" <<'EOF'
package ivac
import "github.com/fatb4f/factory/contracts/state"
worktreeProfile: state.#ProjectWorktreeProfile & {
  project: "ivac"
  checkout: {
    sparseDirs: ["ivac", "scripts", "contracts", "cue.mod"]
    requiredFiles: ["README.md", "scripts/requirements.txt", "contracts/state/tracker.cue"]
  }
  environment: requirements: "scripts/requirements.txt"
}
EOF
: >"$seed/scripts/requirements.txt"
: >"$seed/unrelated/fixture.txt"
printf '%s\n' "seed" >"$seed/README.md"
cat >"$seed/contracts/state/tracker.cue" <<'EOF'
package state
#Slug: string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
EOF
git -C "$seed" add .
git -C "$seed" commit -m "seed" >/dev/null
git -C "$seed" remote add origin "$remote"
git -C "$seed" push -u origin main >/dev/null
git -C "$remote" symbolic-ref HEAD refs/heads/main
git clone "$remote" "$canonical" >/dev/null

(
  cd "$canonical"
  FACTORY_WORKTREE_ROOT="$worktrees" bash "$helper" feat 42 example-task
) >/dev/null

first_worktree="$worktrees/feat-42-example-task"
[[ "$(git -C "$first_worktree" branch --show-current)" == "feat/42-example-task" ]] || fail "unexpected task branch"
[[ "$(git -C "$first_worktree" rev-parse HEAD)" == "$(git -C "$canonical" rev-parse origin/main)" ]] || fail "task did not start at origin/main"
[[ -z "$(git -C "$canonical" status --porcelain)" ]] || fail "canonical main became dirty"

(
  cd "$canonical"
  expect_failure env FACTORY_WORKTREE_ROOT="$worktrees" bash "$helper" feat 42 example-task
  expect_failure env FACTORY_WORKTREE_ROOT="$worktrees" bash "$helper" feat 43 Not-Kebab-Case
)

printf '%s\n' "dirty" >>"$canonical/README.md"
(
  cd "$canonical"
  expect_failure env FACTORY_WORKTREE_ROOT="$worktrees" bash "$helper" fix 44 dirty-main
)
git -C "$canonical" restore README.md

printf '%s\n' "second" >>"$seed/README.md"
git -C "$seed" add README.md
git -C "$seed" commit -m "advance main" >/dev/null
git -C "$seed" push origin main >/dev/null

(
  cd "$canonical"
  FACTORY_WORKTREE_ROOT="$worktrees" bash "$helper" docs 45 refreshed-main
) >/dev/null

second_worktree="$worktrees/docs-45-refreshed-main"
[[ "$(git -C "$canonical" rev-parse main)" == "$(git -C "$seed" rev-parse main)" ]] || fail "canonical main was not fast-forwarded"
[[ "$(git -C "$second_worktree" rev-parse HEAD)" == "$(git -C "$seed" rev-parse main)" ]] || fail "second task used a stale base"

# Advance the offline source separately. The cached baseline may be older than
# upstream, and the primary checkout can be dirty while the remote is unusable.
pin="$(git -C "$first_worktree" rev-parse HEAD)"
git -C "$seed" commit --allow-empty -m "unfetched main" >/dev/null
git -C "$seed" push origin main >/dev/null
git -C "$canonical" remote set-url origin "$test_root/unavailable.git"
printf '%s\n' "unsaved main edit" >>"$canonical/README.md"
cached_main="$(git -C "$canonical" rev-parse origin/main)"
main_before="$(git -C "$canonical" rev-parse main)"
main_content="$(cat "$canonical/README.md")"

(
  cd "$canonical"
  export FACTORY_WORKTREE_ROOT="$worktrees"
  bash "$helper" --project ivac --baseline "$pin" feat 46 pinned-full >/dev/null
  bash "$helper" --project ivac --baseline "$pin" --sparse feat 47 pinned-sparse >/dev/null
  expect_error "full lowercase commit ID" bash "$helper" --project ivac --baseline origin/main feat 48 symbolic-base
  expect_error "local branch already exists" bash "$helper" --project ivac --baseline "$pin" feat 46 pinned-full

  git -C "$first_worktree" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -m "not on main" >/dev/null
  unverified="$(git -C "$first_worktree" rev-parse HEAD)"
  expect_error "not verifiable in cached origin/main" bash "$helper" --project ivac --baseline "$unverified" feat 49 unverified-base
  git update-ref refs/remotes/origin/feat/50-cached-collision "$pin"
  expect_error "cached remote branch already exists" bash "$helper" --project ivac --baseline "$pin" feat 50 cached-collision
  ln -s "$test_root/absent" "$worktrees/feat-51-path-collision"
  expect_error "worktree path already exists" bash "$helper" --project ivac --baseline "$pin" feat 51 path-collision

  cp ivac/worktree.cue "$test_root/valid-profile.cue"
  sed -i 's|scripts/requirements.txt|../outside.txt|g' ivac/worktree.cue
  expect_error "could not project the CUE worktree profile" bash "$helper" --project ivac --baseline "$pin" feat 52 invalid-profile
  cp "$test_root/valid-profile.cue" ivac/worktree.cue
  sed -i 's|"README.md"|"unrelated/fixture.txt"|' ivac/worktree.cue
  expect_error "sparse profile omits required file" bash "$helper" --project ivac --baseline "$pin" --sparse feat 53 missing-cone
  cp "$test_root/valid-profile.cue" ivac/worktree.cue
  sed -i 's|"README.md"|"missing.txt"|' ivac/worktree.cue
  expect_error "missing regular profile file" bash "$helper" --project ivac --baseline "$pin" feat 54 missing-baseline-path
  cp "$test_root/valid-profile.cue" ivac/worktree.cue
)
[[ "$(git -C "$canonical" rev-parse main)" == "$main_before" ]] || fail "pinned mode moved local main"
[[ "$(git -C "$canonical" rev-parse origin/main)" == "$cached_main" ]] || fail "pinned mode moved cached origin/main"
[[ "$(cat "$canonical/README.md")" == "$main_content" ]] || fail "pinned mode touched primary checkout"
for s in feat-46-pinned-full feat-47-pinned-sparse; do
  [[ "$(git -C "$worktrees/$s" rev-parse HEAD)" == "$pin" ]] || fail "wrong pinned baseline"
  [[ -z "$(git -C "$worktrees/$s" status --porcelain)" ]] || fail "new checkout not clean"
  [[ -f "$worktrees/$s/scripts/requirements.txt" ]] || fail "required file is absent"
done
[[ -f "$worktrees/feat-46-pinned-full/unrelated/fixture.txt" ]] || fail "full mode excluded a tracked file"
[[ ! -e "$worktrees/feat-47-pinned-sparse/unrelated" ]] || fail "sparse mode included unrelated directory"
for ref in 48-symbolic-base 49-unverified-base 50-cached-collision 51-path-collision 52-invalid-profile 53-missing-cone 54-missing-baseline-path; do
  if git -C "$canonical" show-ref --verify --quiet "refs/heads/feat/$ref"; then
    fail "failed bootstrap created branch feat/$ref"
  fi
done

# An uncached remote name can appear while offline. A create-only first push
# must reject even a remote branch that a normal fast-forward could update.
git -C "$canonical" remote set-url origin "$remote"
pinned_full="$worktrees/feat-46-pinned-full"
git -C "$seed" push origin "$pin:refs/heads/feat/46-pinned-full" >/dev/null
git -C "$pinned_full" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -m "local task" >/dev/null
expect_failure git -C "$pinned_full" push --force-with-lease=refs/heads/feat/46-pinned-full: origin HEAD:refs/heads/feat/46-pinned-full
[[ "$(git -C "$remote" rev-parse refs/heads/feat/46-pinned-full)" == "$pin" ]] || fail "existing remote branch was modified"
git -C "$pinned_full" push --force-with-lease=refs/heads/feat/55-fresh-publication: origin HEAD:refs/heads/feat/55-fresh-publication >/dev/null

echo "create-task-worktree tests passed (default, pinned full/sparse, negative cases and publication)"
