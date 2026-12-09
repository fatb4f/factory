#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: $0 <type> <issue-number> <slug>" >&2
  echo "       $0 --project <profile> [--baseline <full-commit>] [--sparse|--full] <type> <issue-number> <slug>" >&2
  echo "project default: sparse checkout at cached origin/main" >&2
  echo "types: feat fix docs chore contracts test" >&2
  echo "IVAC options before the type: --provision [--offline]" >&2
}

die() {
  echo "create-task-worktree: $*" >&2
  exit 1
}

provision=false
offline=false
project=""
baseline=""
checkout=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --provision) provision=true; shift ;;
    --offline) offline=true; shift ;;
    --project) [[ $# -ge 2 && -z "$project" && -n "${2:-}" ]] || die "supply one project profile"; project="$2"; shift 2 ;;
    --baseline) [[ $# -ge 2 && -z "$baseline" && -n "${2:-}" ]] || die "supply one baseline"; baseline="$2"; shift 2 ;;
    --sparse|--full)
      [[ -z "$checkout" ]] || die "choose --sparse or --full only once"
      checkout="${1#--}"
      shift ;;
    --*) die "unknown option: $1" ;;
    *) break ;;
  esac
done
[[ $# -eq 3 ]] || {
  usage
  exit 2
}

[[ "$provision" == false || "$project" == ivac ]] || die "--provision requires --project ivac"
[[ "$offline" == false || "$provision" == true ]] || die "--offline requires --provision"

task_type="$1"
issue_number="$2"
task_slug="$3"

case "$task_type" in
  feat|fix|docs|chore|contracts|test) ;;
  *) die "unsupported type: $task_type" ;;
esac

[[ "$issue_number" =~ ^[1-9][0-9]*$ ]] || die "issue number must be a positive integer"
[[ "$task_slug" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || die "slug must be lowercase kebab-case"

repository_root="$(git rev-parse --show-toplevel 2>/dev/null)" || die "run from a Factory checkout"
[[ -f "$repository_root/contracts/state/tracker.cue" ]] || die "run from a Factory checkout"
git -C "$repository_root" remote get-url origin >/dev/null 2>&1 || die "origin remote is required"

task_git() {
  if [[ -n "$project" ]]; then
    git -c advice.graftFileDeprecated=false "$@"
  else
    git "$@"
  fi
}

git_in_repo() { task_git -C "$repository_root" "$@"; }

start=origin/main
sparse_dirs=()
if [[ -n "$project" ]]; then
  [[ "$project" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || die "invalid project profile name"
  # Resolve the default once. Verification and checkout use original objects.
  export GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null GIT_NO_LAZY_FETCH=1
  if [[ -z "$baseline" ]]; then
    baseline="$(git_in_repo show-ref --verify --hash refs/remotes/origin/main 2>/dev/null)" ||
      die "cached origin/main is unavailable (refresh explicitly if needed)"
  fi
  case "$(git_in_repo rev-parse --show-object-format)" in
    sha1) sha_len=40 ;;
    sha256) sha_len=64 ;;
    *) die "unknown Git object format" ;;
  esac
  [[ "${#baseline}" -eq "$sha_len" && "$baseline" =~ ^[a-f0-9]+$ ]] ||
    die "pinned mode requires the full lowercase commit ID"
  [[ "$(git_in_repo cat-file -t "$baseline" 2>/dev/null)" == commit ]] ||
    die "baseline is not an available commit"
  git_in_repo merge-base --is-ancestor "$baseline" refs/remotes/origin/main 2>/dev/null ||
    die "baseline is not verifiable in cached origin/main history (refresh explicitly if needed)"
  start="$baseline"

  projected="$(cd "$repository_root" && CUE_REGISTRY=none cue export "./$project" -e worktreeProfile --out json)" ||
    die "could not project the CUE worktree profile: $project"
  manifest="$(python3 -c '
import json, sys

p = json.load(sys.stdin)
if p["apiVersion"] != "factory.project-worktree/v1" or p["project"] != sys.argv[1]:
    sys.exit("unexpected worktree profile identity")
if p["baseline"] != "cached-origin-main-or-explicit-ancestor" or p["publish"] != "create-only-first-push":
    sys.exit("unsupported worktree policy")
if p["checkout"]["default"] not in ("sparse", "full"):
    sys.exit("unsupported checkout default")
print("default", p["checkout"]["default"])
for directory in p["checkout"]["sparseDirs"]:
    print("dir", directory)
env = p["environment"]
if "requirements" in env and "pyproject" not in env and "lockfile" not in env:
    inputs = (env["requirements"],)
    if sys.argv[2] == "true":
        q = env["qualification"]
        inputs += (q["closure"], *q["requiredFiles"])
elif "requirements" not in env and "pyproject" in env and "lockfile" in env:
    inputs = (env["pyproject"], env["lockfile"])
else:
    sys.exit("unsupported uv environment inputs")
for file in dict.fromkeys([*p["checkout"]["requiredFiles"], *inputs]):
    print("file", file)
' "$project" "$provision" <<<"$projected")" || die "invalid projected worktree profile"
  while read -r kind path; do
    if [[ "$kind" == default ]]; then
      checkout="${checkout:-$path}"
      continue
    fi
    # Only relative literal paths are sent to Git, even if a profile is
    # malformed or does not use the shared schema.
    [[ "$path" =~ ^[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*(/[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*)*$ ]] ||
      die "invalid projected profile path"
    entry="$(git_in_repo ls-tree "$start" -- "$path")" || die "cannot inspect baseline path: $path"
    case "$kind" in
      dir)
        [[ "$entry" == "040000 tree "* ]] || die "baseline is missing profile directory: $path"
        sparse_dirs+=("$path")
        ;;
      file)
        [[ "$entry" == "100644 blob "* || "$entry" == "100755 blob "* ]] ||
          die "baseline is missing regular profile file: $path"
        if [[ "$checkout" == sparse && "$path" == */* ]]; then
          included=false
          for dir in "${sparse_dirs[@]}"; do
            # Cone mode includes files along parent paths as well.
            if [[ "$path" == "$dir/"* || "$dir" == "${path%/*}/"* ]]; then
              included=true
              break
            fi
          done
          [[ "$included" == true ]] || die "sparse profile omits required file: $path"
        fi
        ;;
      *) die "unknown projected entry kind" ;;
    esac
  done <<<"$manifest"
else
  [[ -z "$baseline" && -z "$checkout" ]] || die "--baseline, --sparse and --full require --project"
fi

# Use Git's common directory only for locating the default sibling root. The
# pinned path does not require local main to be checked out anywhere.
common_dir="$(git_in_repo rev-parse --path-format=absolute --git-common-dir)"
canonical_worktree=""
if [[ -z "$project" ]]; then
  listed_path=""
  while IFS= read -r -d '' record; do
    case "$record" in
      "worktree "*) listed_path="${record#worktree }" ;;
      "branch refs/heads/main") canonical_worktree="$listed_path" ;;
    esac
  done < <(git_in_repo worktree list --porcelain -z)
  [[ -n "$canonical_worktree" ]] || die "no worktree has local main checked out"
  [[ -z "$(git -C "$canonical_worktree" status --porcelain)" ]] || die "primary main worktree is not clean: $canonical_worktree"

  git -C "$canonical_worktree" fetch --no-tags origin refs/heads/main:refs/remotes/origin/main
  git -C "$canonical_worktree" merge --ff-only origin/main
  [[ "$(git_in_repo rev-parse refs/heads/main)" == "$(git_in_repo rev-parse refs/remotes/origin/main)" ]] ||
    die "local main is not identical to origin/main"
fi

branch_name="$task_type/$issue_number-$task_slug"
worktree_name="$task_type-$issue_number-$task_slug"
if [[ -n "${canonical_worktree:-}" ]]; then
  default_parent="$(dirname "$canonical_worktree")"
elif [[ "${common_dir##*/}" == .git ]]; then
  default_parent="$(dirname "$(dirname "$common_dir")")"
else
  default_parent="$(dirname "$common_dir")"
fi
worktree_root="${FACTORY_WORKTREE_ROOT:-$default_parent/factory-worktrees}"

git_in_repo show-ref --verify --quiet "refs/heads/$branch_name" && die "local branch already exists: $branch_name"

if [[ -z "$project" ]]; then
  set +e
  git_in_repo ls-remote --exit-code --heads origin "refs/heads/$branch_name" >/dev/null 2>&1
  remote_branch_status=$?
  set -e
  case "$remote_branch_status" in
    0) die "remote branch already exists: $branch_name" ;;
    2) ;;
    *) die "could not verify remote branch availability" ;;
  esac
else
  git_in_repo show-ref --verify --quiet "refs/remotes/origin/$branch_name" &&
    die "cached remote branch already exists: $branch_name"
fi

# Relative overrides are relative to the caller, not to Git's -C directory.
# Resolve parent symlinks before comparing with Git's worktree registrations.
mkdir -p -- "$worktree_root" || die "could not create worktree root: $worktree_root"
worktree_root="$(CDPATH="" cd -- "$worktree_root" && pwd -P)" || die "could not resolve worktree root: $worktree_root"
worktree_path="$worktree_root/$worktree_name"
[[ ! -e "$worktree_path" && ! -L "$worktree_path" ]] || die "worktree path already exists: $worktree_path"

# Git can retain registrations whose directories are gone, including locked
# worktrees. Its branch creation can precede rejection of such destinations.
while IFS= read -r -d '' record; do
  case "$record" in
    "worktree $worktree_path") die "worktree path already registered: $worktree_path" ;;
    factory-worktree-list-failed) die "could not inspect registered worktree paths" ;;
  esac
done < <(git_in_repo worktree list --porcelain -z || printf '%s\0' factory-worktree-list-failed)

creation_failed() {
  printf 'create-task-worktree: %s for %s at %s\n' "$1" "$branch_name" "$worktree_path" >&2
  if git_in_repo show-ref --verify --quiet "refs/heads/$branch_name"; then
    printf 'create-task-worktree: local branch currently exists: %s\n' "$branch_name" >&2
  fi
  die "no cleanup attempted. Inspect git worktree list --porcelain and local branch ownership before retrying."
}

if [[ -n "$project" ]]; then
  git_in_repo worktree add --no-checkout --no-track -b "$branch_name" "$worktree_path" "$start" ||
    creation_failed "worktree creation failed"
  if [[ "$checkout" == sparse ]]; then
    printf '%s\n' "${sparse_dirs[@]}" | task_git -C "$worktree_path" sparse-checkout set --cone --stdin ||
      creation_failed "sparse setup failed"
  else
    # Git can inherit sparse settings from the invoking linked worktree.
    task_git -C "$worktree_path" sparse-checkout disable || creation_failed "full checkout setup failed"
  fi
  task_git -C "$worktree_path" read-tree -mu HEAD || creation_failed "checkout population failed"
else
  git -C "$canonical_worktree" worktree add --no-track -b "$branch_name" "$worktree_path" "$start" ||
    creation_failed "worktree creation failed"
fi

echo "branch: $branch_name"
echo "worktree: $worktree_path"
if [[ -n "$project" ]]; then
  echo "project: $project"
  echo "baseline: $baseline"
  echo "checkout: $checkout"
  echo "remote branch availability: deferred to create-only first push"
fi

if [[ "$provision" == true ]]; then
  options=(provision --project "$project")
  if [[ "$offline" == true ]]; then options+=(--offline); fi
  (cd "$worktree_path" && python3 -I scripts/worktree_environment.py "${options[@]}") ||
    creation_failed "environment provisioning failed; rerun provision in the retained worktree"
fi
