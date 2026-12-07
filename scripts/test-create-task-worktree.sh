#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
helper="$script_dir/create-task-worktree.sh"
publisher="$script_dir/publish-pinned-task-branch.sh"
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

(
  cd "$script_dir/.."
  for profile in ivac monitoring; do
    CUE_REGISTRY=none cue export "./$profile" -e worktreeProfile --out json |
      python3 -c '
import json, sys
profile = json.load(sys.stdin)
if profile["project"] != sys.argv[1] or profile["checkout"]["default"] != "sparse":
    sys.exit("unexpected project or checkout default: " + sys.argv[1])
' "$profile"
  done
)

remote="$test_root/origin.git"
seed="$test_root/seed"
canonical="$test_root/factory"
worktrees="$test_root/worktrees"
export FACTORY_WORKTREE_ROOT="$worktrees"

git init --bare --initial-branch=main "$remote" >/dev/null
git init -b main "$seed" >/dev/null
git -C "$seed" config user.name "Factory workflow test"
git -C "$seed" config user.email "workflow-test@example.invalid"
mkdir -p "$seed/contracts/state" "$seed/cue.mod" "$seed/ivac" "$seed/scripts" "$seed/unrelated" "$seed/monitoring/locked" "$seed/monitoring/unlocked"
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
cat >"$seed/monitoring/worktree.cue" <<'EOF'
package monitoring
import "github.com/fatb4f/factory/contracts/state"
worktreeProfile: state.#ProjectWorktreeProfile & {
  project: "monitoring"
  checkout: {
    sparseDirs: ["monitoring", "contracts", "cue.mod"]
    requiredFiles: ["README.md"]
  }
  environment: projectDirectory: "monitoring/locked"
}
EOF
: >"$seed/monitoring/locked/pyproject.toml"
: >"$seed/monitoring/locked/uv.lock"
: >"$seed/monitoring/unlocked/pyproject.toml"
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
  bash "$helper" feat 42 example-task
) >/dev/null

first_worktree="$worktrees/feat-42-example-task"
[[ "$(git -C "$first_worktree" branch --show-current)" == "feat/42-example-task" ]] || fail "unexpected task branch"
[[ "$(git -C "$first_worktree" rev-parse HEAD)" == "$(git -C "$canonical" rev-parse origin/main)" ]] || fail "task did not start at origin/main"
[[ -z "$(git -C "$canonical" status --porcelain)" ]] || fail "canonical main became dirty"

(
  cd "$canonical"
  expect_failure bash "$helper" feat 42 example-task
  expect_failure bash "$helper" feat 43 Not-Kebab-Case
)

printf '%s\n' "dirty" >>"$canonical/README.md"
(
  cd "$canonical"
  expect_failure bash "$helper" fix 44 dirty-main
)
git -C "$canonical" restore README.md

printf '%s\n' "second" >>"$seed/README.md"
git -C "$seed" add README.md
git -C "$seed" commit -m "advance main" >/dev/null
git -C "$seed" push origin main >/dev/null

(
  cd "$canonical"
  bash "$helper" docs 45 refreshed-main
) >/dev/null

second_worktree="$worktrees/docs-45-refreshed-main"
[[ "$(git -C "$canonical" rev-parse main)" == "$(git -C "$seed" rev-parse main)" ]] || fail "canonical main was not fast-forwarded"
[[ "$(git -C "$second_worktree" rev-parse HEAD)" == "$(git -C "$seed" rev-parse main)" ]] || fail "second task used a stale base"

# Advance the offline source separately. The cached baseline may be older than
# upstream, and the primary checkout can be dirty while the remote is unusable.
pin="$(git -C "$first_worktree" rev-parse HEAD)"
# A stale fetch-tracking entry is not authority in refreshed mode.
git -C "$canonical" update-ref refs/remotes/origin/docs/56-stale-cache "$pin"
(
  cd "$canonical"
  bash "$helper" docs 56 stale-cache
) >/dev/null
[[ "$(git -C "$worktrees/docs-56-stale-cache" branch --show-current)" == "docs/56-stale-cache" ]] ||
  fail "refreshed mode rejected a free remote name"
git -C "$seed" commit --allow-empty -m "unfetched main" >/dev/null
git -C "$seed" push origin main >/dev/null
git -C "$canonical" remote set-url origin "$test_root/unavailable.git"
printf '%s\n' "unsaved main edit" >>"$canonical/README.md"
cached_main="$(git -C "$canonical" rev-parse origin/main)"
main_before="$(git -C "$canonical" rev-parse main)"
main_content="$(cat "$canonical/README.md")"

(
  cd "$canonical"
  # A project alone must use cached origin/main even from a stale task checkout.
  output="$(cd "$first_worktree" && bash "$helper" --project ivac feat 68 project-default)"
  default_task="$worktrees/feat-68-project-default"
  grep -Fxq "baseline: $cached_main" <<<"$output" || fail "missing resolved baseline"
  grep -Fxq "checkout: sparse" <<<"$output" || fail "missing checkout mode"
  [[ "$(git -C "$default_task" rev-parse HEAD)" == "$cached_main" &&
     "$(git -C "$default_task" config --bool core.sparseCheckoutCone)" == true &&
     -f "$default_task/scripts/requirements.txt" && ! -e "$default_task/unrelated" &&
     -z "$(git -C "$default_task" status --porcelain)" ]] || fail "incorrect project default"
  expect_error "choose --sparse or --full only once" bash "$helper" --project ivac --full --sparse feat 69 conflict
  expect_error "require --project" bash "$helper" --full feat 70 no-project
  expect_error "could not project" bash "$helper" --project unknown feat 71 unknown
  git update-ref -d refs/remotes/origin/main
  expect_error "cached origin/main is unavailable" bash "$helper" --project ivac feat 72 missing-cache
  git update-ref refs/remotes/origin/main "$cached_main"

  bash "$helper" --project ivac --baseline "$pin" --full feat 46 pinned-full >/dev/null
  bash "$helper" --project ivac --baseline "$pin" --sparse feat 47 pinned-sparse >/dev/null
  bash "$helper" --project monitoring feat 66 uv-lock-sparse >/dev/null
  locked_project="$worktrees/feat-66-uv-lock-sparse"
  [[ "$(git -C "$locked_project" rev-parse HEAD)" == "$cached_main" && -f "$locked_project/monitoring/locked/uv.lock" &&
     -f "$locked_project/monitoring/locked/pyproject.toml" && ! -e "$locked_project/unrelated" &&
     ! -e "$locked_project/monitoring/locked/.venv" ]] || fail "incorrect locked sparse checkout"
  cp monitoring/worktree.cue "$test_root/monitoring-profile.cue"
  sed -i 's|monitoring/locked|monitoring/unlocked|' monitoring/worktree.cue
  expect_error "baseline is missing regular profile file: monitoring/unlocked/uv.lock" \
    bash "$helper" --project monitoring --baseline "$pin" --sparse feat 67 missing-lock
  cp "$test_root/monitoring-profile.cue" monitoring/worktree.cue
  expect_error "full lowercase commit ID" bash "$helper" --project ivac --baseline origin/main feat 48 symbolic-base
  expect_error "local branch already exists" bash "$helper" --project ivac --baseline "$pin" feat 46 pinned-full

  git -C "$first_worktree" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -m "not on main" >/dev/null
  unverified="$(git -C "$first_worktree" rev-parse HEAD)"
  expect_error "not verifiable in cached origin/main" bash "$helper" --project ivac --baseline "$unverified" feat 49 unverified-base

  # A synthetic replacement changes both ancestry and the materialized tree.
  git replace --graft "$cached_main" "$unverified" >/dev/null
  git merge-base --is-ancestor "$unverified" "$cached_main" || fail "replacement fixture did not alter ancestry"
  expect_error "not verifiable in cached origin/main" bash "$helper" --project ivac --baseline "$unverified" feat 57 replacement-ancestry
  git replace -d "$cached_main" >/dev/null
  printf '%s %s\n' "$cached_main" "$unverified" >"$test_root/grafts"
  GIT_GRAFT_FILE="$test_root/grafts" git -c advice.graftFileDeprecated=false merge-base --is-ancestor "$unverified" "$cached_main" ||
    fail "graft fixture did not alter ancestry"
  expect_error "not verifiable in cached origin/main" env GIT_GRAFT_FILE="$test_root/grafts" bash "$helper" --project ivac --baseline "$unverified" feat 63 graft-ancestry
  altered_tree="$(printf 'synthetic replacement tree\n' | git -c user.name=Test -c user.email=test@example.invalid commit-tree "$cached_main^{tree}")"
  git replace "$pin" "$altered_tree"
  bash "$helper" --project ivac --baseline "$pin" feat 58 replacement-checkout >/dev/null
  [[ "$(cat "$worktrees/feat-58-replacement-checkout/README.md")" == seed ]] ||
    fail "pinned checkout materialized a replacement tree"
  git replace -d "$pin" >/dev/null

  git update-ref refs/remotes/origin/feat/50-cached-collision "$pin"
  expect_error "cached remote branch already exists" bash "$helper" --project ivac --baseline "$pin" feat 50 cached-collision
  ln -s "$test_root/absent" "$worktrees/feat-51-path-collision"
  expect_error "worktree path already exists" bash "$helper" --project ivac --baseline "$pin" feat 51 path-collision

  cp ivac/worktree.cue "$test_root/valid-profile.cue"
  sed -i 's|scripts/requirements.txt|../outside.txt|g' ivac/worktree.cue
  expect_error "could not project the CUE worktree profile" bash "$helper" --project ivac --baseline "$pin" feat 52 invalid-profile
  cp "$test_root/valid-profile.cue" ivac/worktree.cue
  sed -i 's|"README.md"|"unrelated/fixture.txt"|' ivac/worktree.cue
  expect_error "sparse profile omits required file" bash "$helper" --project ivac --baseline "$pin" feat 53 missing-cone
  cp "$test_root/valid-profile.cue" ivac/worktree.cue
  sed -i 's|"README.md"|"missing.txt"|' ivac/worktree.cue
  expect_error "missing regular profile file" bash "$helper" --project ivac --baseline "$pin" feat 54 missing-baseline-path
  cp "$test_root/valid-profile.cue" ivac/worktree.cue

  # Displacement keeps the destination registered and locked but nonexistent.
  locked="$worktrees/feat-59-locked-registration"
  git worktree add --detach --lock --reason "locked fixture" "$locked" "$pin" >/dev/null
  mv -- "$locked" "$test_root/displaced"
  before="$(git worktree list --porcelain)"
  expect_error "worktree path already registered" bash "$helper" --project ivac --baseline "$pin" feat 59 locked-registration
  [[ "$(git worktree list --porcelain)" == "$before" ]] ||
    fail "failed creation touched the locked worktree registration"
  [[ -f "$test_root/displaced/README.md" ]] || fail "failed creation touched the displaced checkout"

  cd scripts
  FACTORY_WORKTREE_ROOT="nested-targets" bash "$helper" --project ivac --baseline "$pin" --sparse feat 60 relative-root >/dev/null
  relative="$canonical/scripts/nested-targets/feat-60-relative-root"
  [[ -f "$relative/scripts/requirements.txt" && ! -e "$relative/unrelated" ]] ||
    fail "relative path was not resolved from the caller or sparse setup was incomplete"
  [[ -z "$(git -C "$relative" status --porcelain)" ]] || fail "relative sparse checkout is not clean"
  git worktree remove "$relative"
  rmdir -- "$canonical/scripts/nested-targets"
)
(
  cd "$worktrees/feat-47-pinned-sparse"
  bash "$helper" --project ivac --full feat 61 from-sparse >/dev/null
  [[ ! -e unrelated/fixture.txt ]] || fail "full mode changed the invoking sparse checkout"
  full="$worktrees/feat-61-from-sparse"
  [[ "$(git -C "$full" rev-parse HEAD)" == "$cached_main" ]] || fail "full override changed the default pin"
  [[ -f "$full/unrelated/fixture.txt" ]] || fail "full mode inherited the invoking checkout's cone"
  [[ "$(git -C "$full" config --bool core.sparseCheckout)" == false ]] || fail "full mode did not disable sparse config"
  [[ -z "$(git -C "$full" status --porcelain)" ]] || fail "full checkout from sparse is not clean"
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
for ref in 48-symbolic-base 49-unverified-base 50-cached-collision 51-path-collision 52-invalid-profile 53-missing-cone 54-missing-baseline-path 57-replacement-ancestry 59-locked-registration 63-graft-ancestry 67-missing-lock 69-conflict 70-no-project 71-unknown 72-missing-cache; do
  if git -C "$canonical" show-ref --verify --quiet "refs/heads/feat/$ref"; then
    fail "failed bootstrap created branch feat/$ref"
  fi
done

# Fail checkout population after Git registers the new task. Report the state
# without deleting the branch/worktree or disturbing other checkouts.
mkdir "$test_root/mock-bin"
cat >"$test_root/mock-bin/git" <<'EOF'
#!/usr/bin/env bash
args=("$@")
if [[ "${args[0]:-}" == -c ]]; then
  args=("${args[@]:2}")
fi
if [[ "${args[0]:-}" == -C && "${args[1]:-}" == */feat-64-partial-checkout && "${args[2]:-}" == read-tree ]]; then
  exit 88
fi
exec "$FACTORY_TEST_REAL_GIT" "$@"
EOF
chmod +x "$test_root/mock-bin/git"
(
  cd "$canonical"
  expect_error "local branch currently exists: feat/64-partial-checkout" \
    env FACTORY_TEST_REAL_GIT="$(command -v git)" PATH="$test_root/mock-bin:$PATH" \
    bash "$helper" --project ivac --baseline "$pin" feat 64 partial-checkout
  grep -Fq "no cleanup attempted" "$test_root/expected-failure.log" || fail "missing recovery guidance"
  [[ "$(git -C "$worktrees/feat-64-partial-checkout" rev-parse HEAD)" == "$pin" ]] ||
    fail "failed checkout did not preserve the reported worktree"

  successes=0
  for candidate in a b; do
    bash "$helper" --project ivac --baseline "$pin" --sparse feat 65 concurrent >"$test_root/concurrent-$candidate.log" 2>&1 &
    if [[ "$candidate" == a ]]; then
      first_pid=$!
    else
      second_pid=$!
    fi
  done
  for pid in "$first_pid" "$second_pid"; do
    if wait "$pid"; then
      successes=$((successes + 1))
    fi
  done
  [[ "$successes" -eq 1 ]] || fail "expected exactly one concurrent success"
  [[ "$(git worktree list --porcelain | grep -Fxc "worktree $worktrees/feat-65-concurrent")" -eq 1 ]] ||
    fail "expected exactly one concurrent registration"
  [[ -z "$(git -C "$worktrees/feat-65-concurrent" status --porcelain)" ]] ||
    fail "concurrent winner did not populate its worktree"
)

# An uncached remote name can appear while offline. A create-only first push
# must reject even a remote branch that a normal fast-forward could update.
git -C "$canonical" remote set-url origin "$remote"
pinned_full="$worktrees/feat-46-pinned-full"
git -C "$seed" push origin "$pin:refs/heads/feat/46-pinned-full" >/dev/null
git -C "$pinned_full" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -m "local task" >/dev/null
(
  cd "$pinned_full"
  expect_error "first push failed" bash "$publisher"
  if git config --get branch.feat/46-pinned-full.remote >/dev/null; then
    fail "failed publication configured tracking"
  fi
  [[ "$(git -C "$remote" rev-parse refs/heads/feat/46-pinned-full)" == "$pin" ]] ||
    fail "existing remote branch was modified"
)
same_tip="$worktrees/feat-55-same-tip"
git -C "$canonical" worktree add --no-track -b feat/55-same-tip "$same_tip" "$pin" >/dev/null
git -C "$seed" push origin "$pin:refs/heads/feat/55-same-tip" >/dev/null
(
  cd "$same_tip"
  expect_error "did not create a new remote ref" bash "$publisher"
  if git config --get branch.feat/55-same-tip.remote >/dev/null; then
    fail "same-tip publication configured tracking"
  fi
)
fresh="$worktrees/feat-62-fresh-publication"
git -C "$canonical" worktree add --no-track -b feat/62-fresh-publication "$fresh" "$pin" >/dev/null
(
  cd "$fresh"
  bash "$publisher" >/dev/null
  [[ "$(git rev-parse '@{upstream}')" == "$pin" ]] || fail "new remote ref did not get upstream tracking"
  [[ "$(git -C "$remote" rev-parse refs/heads/feat/62-fresh-publication)" == "$pin" ]] ||
    fail "successful publication did not create the remote ref"
  expect_error "did not create a new remote ref" bash "$publisher"
  [[ "$(git rev-parse '@{upstream}')" == "$pin" ]] || fail "same-tip rerun changed existing tracking"
)

# Shared work launched from a project checkout must not inherit its cone.
git -C "$canonical" restore README.md
(
  cd "$worktrees/feat-68-project-default"
  bash "$helper" chore 73 shared >/dev/null
  [[ ! -e unrelated && -f "$worktrees/chore-73-shared/unrelated/fixture.txt" &&
     "$(git -C "$worktrees/chore-73-shared" rev-parse HEAD)" == "$(git -C "$seed" rev-parse main)" ]] ||
    fail "shared task did not refresh into a separate full checkout"
)

echo "create-task-worktree tests passed (refreshed full, project sparse, overrides, negative cases and publication)"
