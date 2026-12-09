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

## Start a task on the refreshed default

1. Fetch current GitHub state and inspect `main`, open pull requests, registered
   worktrees, and the working tree.
2. Read `AGENTS.md`, then the narrow contract and procedure that own the work.
3. For durable work, reconcile an existing `factory-issue-key` or create a
   tracker-compliant issue before branching.
4. Start from `origin/main` in one of two ways:
   - In the Codex app, select **Worktree**, base it on `main`, and use **Create
     branch here** when the change is ready to retain.
   - From a checkout, run:

     ```text
     bash scripts/create-task-worktree.sh <type> <issue-number> <slug>
     ```

The helper refuses a dirty or divergent primary `main`, existing local or
remote branches, invalid names, and worktree path collisions. Its default root
is a `factory-worktrees` directory beside the primary checkout. Override it for
a different local location with `FACTORY_WORKTREE_ROOT`.

## Start an IVAC task from a pinned baseline

Use the refreshed default for repository-wide and shared-contract changes.
For existing IVAC tasks, reuse the issue worktree rather than provisioning
another one. When opening a new task, follow the tracker procedure once for
the issue and choose a commit from locally known canonical history.

From a checkout containing this helper and the [IVAC worktree profile](../../ivac/worktree.cue),
with CUE 0.16.1 and Python 3 on PATH:

```bash
baseline=$(git rev-parse refs/remotes/origin/main)
bash scripts/create-task-worktree.sh --project ivac --baseline "$baseline" feat 123 example
```

Use the actual issue number. Record the full baseline SHA from the helper output
with the task so it can be reused. To start from a previously recorded baseline,
pass that SHA instead of resolving the cached tip again. The helper verifies
the commit and required paths against cached `origin/main` history, with no
fetch, live branch lookup, or changes to the primary checkout. Verification
and checkout ignore local Git replacements and grafts. A dirty primary
checkout does not block this mode. A shallow clone that cannot establish
ancestry, an unknown commit, or a missing project dependency fails before
branch creation. Fetch or deepen explicitly if needed.

The helper reads the CUE profile at the invoking checkout. The worktree itself
uses the requested baseline, which may predate the helper. GitHub and the
integration target remain authoritative for current upstream state. The issue
worktree may persist across sessions on its host. Keep one worktree per task
branch and no long-lived project integration branch.

### Checkout and environment

A full checkout is the default. Add `--sparse` before the task type for the
admitted IVAC paths and shared inputs. This reduces filesystem context only.
It does not isolate the Git object store or grant access to case evidence.
Use `git sparse-checkout disable` in that worktree if broader documentation,
cross-project dependencies or repository-wide validation are needed. The
switch does not change the pinned commit. A pinned full checkout does not
inherit the invoking worktree's sparse settings.

Relative `FACTORY_WORKTREE_ROOT` overrides are resolved from the caller's
directory. Locked or otherwise registered destinations are refused even if
their directories are missing. If Git fails after worktree creation starts,
inspect the reported path and branch with `git worktree list --porcelain`
and `git branch --list` before retrying. The helper leaves existing and
partially created worktrees alone.

For IVAC validation, prepare an independent environment in the worktree
using the repository workflow's Python version:

```bash
python3 -I scripts/worktree_environment.py provision --project ivac
```

#### Provision and validate IVAC

Checkout alone does not install packages. To prepare a new IVAC worktree
in the same operation, add `--provision` before the task type. Add `--offline`
to require a cached interpreter, resolution metadata and wheels. This example uses a recorded baseline.

```bash
bash scripts/create-task-worktree.sh --project ivac --baseline "$baseline" --sparse --provision --offline feat 123 example
```

Older baselines remain available for checkout without provisioning. A failed
sync after checkout retains the issue branch and worktree. Retry in that
worktree. Do not create a second issue branch.

Use Linux x86-64 with uv 0.13.13, CUE 0.16.1 and Poppler `pdftotext` 24.02.0
on PATH, matching the hosted Gazette extraction baseline. The adapter uses
the checked-out CUE profile to select Python 3.12 and worktree-local `.venv`.
The bootstrap Python needs only the standard library. There is no activation
step. After provisioning, run both IVAC suites.

```bash
bash scripts/validate-ivac-regulatory.sh
bash scripts/validate-ivac-regulatory-integration.sh
```

Use a full checkout for `bash scripts/validate-contracts.sh` or for
`python3 -I scripts/worktree_environment.py validate --project ivac --suite all`.
The repository suite also needs jq and sha256sum. Each public validator
rechecks the qualification, then runs its shell payload with both Python
aliases bound to the environment. The payloads in `scripts/validation/` are
internal. The contracts suite includes the core regulatory suite.

Use `qualify` in place of `provision` to check an existing environment without
synchronizing. After a revision or input change, qualify again or provision
to repair missing packages. An incompatible interpreter or unsafe path fails
closed. Move aside a verified disposable environment before recreating it.
Do not share environments between checkouts. Synchronization removes extra
distributions from this dedicated environment.

The last JSON line and `$(git rev-parse --absolute-git-dir)/ivac-environment.json`
record the latest attempt, including input hashes, observed versions, phase
outcomes, failure reason and suite exit codes. The file is local to this
worktree. An interrupted or failed attempt cannot replace live import checks.
When CUE is unavailable only a bootstrap diagnostic can be emitted.

#### Dependency and projection updates

IVAC remains independent of any Python workspace. Update direct pins in
`scripts/requirements-ivac-regulatory.txt` and run
`bash scripts/compile-ivac-requirements.sh` on the supported platform.
Review the complete uv-generated hash closure, then stage both inputs before
provisioning. The adapter rejects untracked or unstaged dependency overrides,
checks the manifest digest and dependency graph, and syncs only hashed wheels.
A normal provisioning run never rewrites the reviewed pins.

CUE validates the complete plan and receipt. Regenerate the transport with
`.venv/bin/python scripts/generate_worktree_environment_types.py` and verify
with `--check`. JSON Schema and Pydantic cannot preserve all CUE pattern-key,
list uniqueness, lifecycle, cross-field and plan-dependent constraints.
Neither generated representation proves interpreter isolation, importability,
artifact identity or actual suite execution. Run
`.venv/bin/python scripts/test_worktree_environment.py` after staging changes
to exercise a disposable sparse checkout from the Git index.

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
compatibility or conflict resolution. Use the refreshed workflow if the task
expands into shared changes.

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
