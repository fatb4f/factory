# Opsec project home

Read root `AGENTS.md`, `opsec/contract.cue`, and
[`projects/opsec/README.md`](../projects/opsec/README.md). The existing
`projects/opsec/opsec_operational_root.cue` and `phase_02_observe.cue` own the
manual operational contract and its qualification boundaries.

The top-level entrypoint delegates to that package without changing its draft,
manual status or granting execution authority. Keep its current paths and
evidence distinctions; adapter implementation remains separately qualified work.

The existing `opsec/uav/` research package retains its independent data scope.
It is not implicitly merged into the operational contract by sharing this home.
There is no new registry task or scheduled invocation.
