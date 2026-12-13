# Compute admission

Read root `AGENTS.md`, `operations/AGENTS.md` and `compute/contract.cue`.
Export `domain` for the active entrypoint and `admission` for the disposition
and pinned evidence. The separate `qualification` value preserves the baseline.
Technology dispositions and prerequisites are in `compute/harness-review.cue`.

A proposal, deferral, rejection or scope-only acceptance retains the
qualification home. For an accepted candidate, review the scope, set
`admission.disposition` to `accepted` and bind `domain` to `candidateAuthority`
in the same change. Record the review rationale. Effective admission requires
the reviewed accepted change on Factory main. Track review and integration
revisions separately from the inspected baseline.

After effective admission and closure of #326, a bounded offline follow-up
can qualify one manual profile and deterministic instruction projection.
Runtime effects require separate qualification. Keep native bindings, account
inventories, observations and source conversations outside Git.

Qualify admission with CUE v0.18 and the latest stable CPython 3 release.
Record the exact versions from `cue version` and `python -VV` for each run.
With the pinned baseline commit available locally, run `cue vet -c ./compute`
and `python -m pytest -q compute/tests`.

For the desktop settings qualification fixture in #434, read
[`desktop-settings.md`](desktop-settings.md). Its locked uv script produces a
temporary preview from `desktopSettings`. The Compute tests require uv on PATH.
Keep client configuration and live activation outside this fixture.
