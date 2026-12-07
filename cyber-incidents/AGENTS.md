# Cyber Incidents project home

Read root `AGENTS.md`, `cyber-incidents/contract.cue`, and
[`projects/cyber-incidents/README.md`](../projects/cyber-incidents/README.md).
This home delegates to existing authorities and implementations.

For source acquisition, incident bundles and replay, use
`contracts/projects/cyber-incidents/acquisition.cue` and `incident.cue`, then the
existing adapters and fixture checks under `projects/cyber-incidents/`.

For the registered watch, read `registry.cue`, the shared upstream-monitor
`AGENTS.md` and CUE contracts under `contracts/workers/upstream-monitor/`, the
selected `profiles_cyber_incidents/` contracts, and
[`projects/cyber-incidents/.agents/AGENTS.md`](../projects/cyber-incidents/.agents/AGENTS.md).
The existing task owns acquisition, comparison, publication and notification.

The project is logically under Monitoring. Its global and Canadian stream views
remain in the Monitoring catalog. Preserve registry identities and paths, sealed
runs, source provenance and the separation between claims, observations and
candidate hypotheses. This entrypoint adds no execution or publication authority.
