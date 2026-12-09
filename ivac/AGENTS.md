# IVAC project home

Read root `AGENTS.md` and `ivac/contract.cue`, then follow the existing
[`personal/ivac/AGENTS.md`](../personal/ivac/AGENTS.md) dispatcher. It routes each
task to the narrower CUE authority, implementation and required checks.

This top-level home does not relocate domain contracts, adapters or evidence.
Keep the `personal.ivac` registry identity and existing procedure paths. Preserve
source-anchored private snapshots outside Git and follow the existing disclosure
and professional qualification boundaries.

For project-local development, use the [IVAC pinned worktree
profile](worktree.cue) and the [repository worktree
procedure](../docs/development/codex-github-workflow.md#start-an-ivac-task-from-a-pinned-baseline).
This does not change the domain authority, private storage, or GitHub issue
tracking procedure.

## Validation environment

From the worktree root, use CUE 0.18.0, uv 0.13.13 and Poppler 24.02.0.

```sh
python3 python-stack/project_to_toml.py check .
uv sync --locked --all-packages --python 3.15.3
. .venv/bin/activate
bash scripts/validate-ivac-regulatory.sh
bash scripts/validate-ivac-regulatory-integration.sh
```

The [IVAC profile](profile.cue) owns direct dependencies. The root workspace
owns the lockfile. Use a full checkout for repository-wide validation.
