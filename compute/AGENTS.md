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

Run `python -m pytest -q compute/tests` with the repository CUE version and
the pinned baseline commit available locally.
