# IVAC project home

Read root `AGENTS.md` and `ivac/contract.cue`, then follow the existing
[`personal/ivac/AGENTS.md`](../personal/ivac/AGENTS.md) dispatcher. It routes each
task to the narrower CUE authority, implementation and required checks.

This top-level home does not relocate domain contracts, adapters or evidence.
Keep the `personal.ivac` registry identity and existing procedure paths. Preserve
source-anchored private snapshots outside Git and follow the existing disclosure
and professional qualification boundaries.

Reuse the existing issue worktree. For a new IVAC-local task, run
`bash scripts/create-task-worktree.sh --project ivac <type> <issue-number> <slug>`.
The [IVAC profile](worktree.cue) defaults to a pinned sparse checkout.
Follow the [repository procedure](../docs/development/codex-github-workflow.md#project-local-default)
for overrides, environment preparation and publication.
This does not change the domain authority, private storage, or GitHub issue
tracking procedure.

Before running the IVAC validators, follow [Provision and validate IVAC](../docs/development/codex-github-workflow.md#provision-and-validate-ivac).
Use the checked-out plan and worktree-local environment for the IVAC contracts
and integration suites. Both run in the pinned sparse checkout. Keep receipts
and virtual environments out of Git.
