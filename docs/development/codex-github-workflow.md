# Codex and GitHub workflow

This procedure keeps Codex tasks independent without creating a second source
of truth.

## Authority and ownership

- CUE owns Factory semantics at the narrowest applicable contract.
- GitHub `fatb4f/factory` owns canonical committed history, pull requests, and
  CI results.
- The primary local `main` checkout is a clean integration mirror of
  `origin/main`; it is not a task workspace.
- Each durable task owns one issue, one branch, and one worktree. The stable
  `factory-issue-key` remains the task identity; issue and branch numbers are
  operational projections.
- A Codex conversation owns context, not repository state. Durable decisions
  belong in CUE, repository documentation, commits, or the correlated issue.

Conversation synchronization does not copy a repository. A Codex-managed
worktree remains on its host and may be removed when its task is archived.
Commit and push work that must survive cleanup.

## Choose a task worktree

Read the root and project instructions and the owning contract. Reconcile the
`factory-issue-key` once and reuse its existing task worktree across sessions.
For a new issue, select the procedure by the scope of the change. Replace the
example numbers and slugs with the actual issue and task.

### Project-local default

For work covered by a project profile, run the helper from a checkout containing
the profile and its CUE imports, with CUE 0.16.1 and Python 3 on PATH. Choose
one command:

```bash
# IVAC
bash scripts/create-task-worktree.sh --project ivac feat 123 example
# Monitoring, Montréal maker resources only
bash scripts/create-task-worktree.sh --project monitoring feat 124 maker-example
```

The helper pins the cached `refs/remotes/origin/main` tip once and applies the
profile's sparse cone. Record the reported project, full SHA and checkout mode
with the task. Work in the reported directory. Options go before the task type:

- `--baseline <full-sha>` selects a recorded commit in cached `origin/main`
  history. It can predate the helper.
- `--full` includes the whole tree at the same pin. `--sparse` remains accepted.
  To widen an existing checkout, run `git sparse-checkout disable` there.

The helper verifies paths and environment inputs against the pin without a
fetch, live branch lookup or primary checkout update. A dirty primary checkout
is allowed. Verification and checkout ignore local replacements and grafts.
A missing cache, unverifiable commit, invalid profile or missing input stops
creation. Inspect the profile or explicitly fetch or deepen history as needed.
Sparse checkout limits visible files. It grants no access to private evidence
and shares Git objects with other worktrees.

### Shared and unprofiled work

For shared contracts, cross-project work, repository-wide changes and tasks
without a qualified profile, inspect current main, open pull requests, worktrees
and local changes. Start from refreshed `origin/main`:

```bash
bash scripts/create-task-worktree.sh chore 125 shared-example
```

This form fetches, fast-forwards a clean primary main and creates a full
checkout. It refuses divergence and checks the live remote branch name.
Alternatively, use the Codex **Worktree** action from refreshed main and
**Create branch here** to retain the task. If a pinned task expands into
shared work, review the current target and affected consumers before continuing.
Keep the existing issue worktree and widen it as needed.

### Adding a project profile

Define `worktreeProfile` in `<profile>/worktree.cue` using the shared
[`#ProjectWorktreeProfile`](../../contracts/state/project-worktree.cue).
List the project and shared directories, required regular files and independent
environment inputs. See [IVAC](../../ivac/worktree.cue) for requirements and
[Monitoring](../../monitoring/worktree.cue) for a locked uv project. Document
the qualified scope and local checks in the project instructions. Exercise
the default in a disposable checkout, verify the required files and exclusions,
and run those checks before routing tasks to the profile. Directory placement
alone does not qualify a project.

### Location and recovery

The default root is `factory-worktrees` beside the primary checkout. Override
it with `FACTORY_WORKTREE_ROOT`. Both modes reject existing local branches and
worktree path collisions. Pinned mode checks cached remote names.
Relative `FACTORY_WORKTREE_ROOT` overrides are resolved from the caller's
directory. Locked or otherwise registered destinations are refused even if
their directories are missing. If Git fails after worktree creation starts,
inspect the reported path and branch with `git worktree list --porcelain`
and `git branch --list` before retrying. The helper leaves existing and
partially created worktrees alone.

### IVAC environment

For IVAC validation, prepare an independent environment in the worktree
using the repository workflow's Python version:

```bash
uv venv --python 3.12 .venv
uv pip sync --python .venv/bin/python scripts/requirements-ivac-regulatory.txt
PATH="$PWD/.venv/bin:$PATH" bash scripts/validate-ivac-regulatory.sh
```

The core suite uses `defusedxml`. For exact source reproduction, put
Poppler `pdftotext` 24.02.0 on PATH, matching the hosted workflow. Run
`bash scripts/validate-ivac-regulatory-integration.sh` in the prepared
environment when changing projections or analytical adapters. Dependency
preparation can need package access. The
existing requirements list pins direct dependencies and is not a new workspace
lockfile. Nothing is auto-synced during checkout.

Do not copy private IVAC evidence, credentials, or machine-local state into a
worktree. Do not add a private file to `.worktreeinclude`. Keep evidence outside
every checkout and use the existing authorized IVAC snapshot procedures.

### Publish a pinned task branch

The offline helper checks local branches and cached remote names only. From
the task branch, run the publisher from a checkout that contains it:

```bash
bash /path/to/factory/scripts/publish-pinned-task-branch.sh
```

The publisher uses an empty lease to prevent updating an existing ref and
requires Git to confirm creation of the new ref before setting upstream
tracking. An up-to-date response is a collision even when both tips match.
If the name now exists, inspect the issue and branch ownership before
choosing a different issue-correlated branch. Do not retry with force or a weaker
lease. After the first push, use normal non-forced pushes.

Offline success is not integration approval. Fetch the current target when
ready to integrate, inspect the task diff for overlapping changes, and qualify
affected shared-contract consumers. Bring in the target only when needed for
compatibility or conflict resolution. Record the integration check separately
from the starting pin.

## Branch names

Use `<type>/<issue-number>-<slug>`:

| Type | Use |
| --- | --- |
| `feat` | Product or runtime capability |
| `fix` | Defect correction |
| `contracts` | CUE authority or schema change |
| `docs` | Documentation-only change |
| `test` | Test-only change |
| `chore` | Repository procedure or maintenance |

Use a lowercase hyphenated slug. Do not reuse a branch for a second issue or
use one issue to hide independent authorities.

## Validate and integrate

Run the smallest relevant validation while developing. Before marking a pull
request ready:

1. run the changed domain's CUE and implementation gates;
2. run `bash scripts/test-create-task-worktree.sh` when this repository workflow
   changes;
3. run `bash scripts/validate-contracts.sh` for cross-cutting contract changes;
4. record exact commands and any pre-existing or environment-specific failures
   in the pull request;
5. push the task branch and open a pull request to `main` with the stable issue
   key and closing issue reference.

`repository-policy` is the stable required check for branch protection. The
full contract workflow remains visible on every pull request; promote it to a
required check only when its current cross-platform IVAC source-conversion
baseline is green. A failing required check is never bypassed by resetting or
rewriting another task.

Prefer a squash merge for one-purpose tasks. Preserve a merge commit when the
individual commits carry useful review or provenance boundaries. GitHub may
delete a merged branch automatically; that does not delete the pull request or
committed history.

## Handoff and cleanup

Git permits a branch to be checked out in only one worktree. Use Codex
**Handoff** to move a task between Worktree and Local. Do not force another
checkout of the same branch.

Archive a Codex task only after one of these terminal states is verified:

- its pull request is merged;
- its retained work is committed and pushed on an explicitly named branch; or
- it made no repository changes and its final result is already summarized.

Keep tasks with uncommitted or unpushed work visible and label their title as
WIP. Do not delete conversations as cleanup. Archiving is reversible, and
Codex saves a snapshot before automatically removing a managed worktree, but a
pushed branch is the durable recovery point.

After merge, refresh the primary checkout with a fast-forward-only update and
remove a manual worktree only after verifying its branch is merged or retained
remotely. Never use a destructive reset as a synchronization mechanism.
