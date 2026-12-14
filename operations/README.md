# Factory project layout

Generated from `project-layout.cue` by `operations/project_layout.py`. Edit the constrained instance and regenerate.

Each admitted project has one canonical directory and requires one canonical ChatGPT Space. Native identity and verification remain in a separate private input; this public projection does not establish a binding.

## Organizational groups

Groups organize canonical project homes and Factory navigation. They are not projects and receive no canonical Space or native Project binding. Membership is derived from each project's logical parent.

| Group | Canonical folder | Member projects | Entrypoints |
| --- | --- | --- | --- |
| security | `security/` | mobile, opsec | realized |

## Admitted projects

An admitted group's direct member projects live under its folder. Project-to-project hierarchy remains logical, with top-level homes. `realized` means the listed entrypoints exist; it does not relocate delegated semantic authority or imply a verified native binding.

| Project | Logical parent | Canonical folder | Entrypoints | Current CUE authority / entrypoints |
| --- | --- | --- | --- | --- |
| compute | factory | `compute/` | realized | `compute/contract.cue`, `compute/harness-review.cue`, `operations/contract.cue` |
| cyber-incidents | monitoring | `cyber-incidents/` | realized | `cyber-incidents/contract.cue`, `contracts/projects/cyber-incidents/acquisition.cue`, `contracts/projects/cyber-incidents/incident.cue`, `contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue` |
| gym | factory | `gym/` | realized | `gym/contract.cue`, `contracts/personal/gym/contract.cue` |
| ivac | factory | `ivac/` | realized | `ivac/contract.cue`, `contracts/personal/ivac/contract.cue` |
| mobile | security | `security/mobile/` | realized | `security/mobile/contract.cue`, `operations/contract.cue` |
| monitoring | factory | `monitoring/` | realized | `monitoring/contract.cue`, `contracts/architecture/monitoring-catalog.cue` |
| observatory | factory | `observatory/` | realized | `observatory/contract.cue`, `contracts/state/workbook.cue`, `contracts/state/introspection.cue` |
| operations | factory | `operations/` | realized | `operations/contract.cue`, `operations/private-bindings.cue` |
| opsec | security | `security/opsec/` | realized | `security/opsec/contract.cue`, `projects/opsec/opsec_operational_root.cue`, `projects/opsec/phase_02_observe.cue` |
| oss-landscapes | monitoring | `oss-landscapes/` | realized | `oss-landscapes/contract.cue`, `oss-landscapes/contracts/landscape.cue` |
| python-stack | factory | `python-stack/` | realized | `python-stack/contract.cue` |
| spaces | factory | `spaces/` | realized | `spaces/contract.cue` |

### Physical state and authority

- **compute:** Compute records its active domain boundary and the disposition of its bounded harness proposal. Operations owns organizational placement.
- **cyber-incidents:** Canonical entrypoints delegate to existing incident and watch authorities; implementation, registry paths and immutable runs remain under projects/cyber-incidents.
- **gym:** Canonical entrypoints delegate to existing Gym semantics and the active local workflow; programming, implementation and capture paths remain under their current owners.
- **ivac:** Canonical entrypoints delegate to the existing IVAC package and task router; domain implementation and evidence paths remain unchanged.
- **mobile:** Qualification entrypoints are grouped under Security; domain scope, semantic authority and implementation remain unresolved. Existing device integration notes remain evidence to qualify.
- **monitoring:** The colocated entrypoint delegates to the narrower architecture catalog; domain authority was not relocated.
- **observatory:** The canonical home owns workbook and inspector qualification. It composes the shared semantic contracts and the Industrial Signals reference workbook.
- **operations:** Cross-Factory layout and reconciliation only; schedules and task-native outcomes remain with the registry and task owners.
- **opsec:** The canonical home is grouped under Security and delegates to the manual operational contract in projects/opsec; independent UAV research and draft qualification boundaries remain separate.
- **oss-landscapes:** The colocated entrypoint delegates to the existing landscape contract; selected monitor profiles keep their authority.
- **python-stack:** The shared compatibility profile has its own top-level home; domain semantics and runtime dependency pins retain their narrower owners.
- **spaces:** The canonical top-level home contains the existing contract, adapter, generated types and task dispatcher; registry identity and plan-only qualification remain unchanged.

## Registry candidates

These registered units are accounted for without automatically admitting them as distinct ChatGPT Projects. Their existing task agents and schedules retain their authority. Admission requires explicit evidence and a unique canonical folder.

| Registered unit | Current physical root | Admission |
| --- | --- | --- |
| `academic.uqam` | `academic/uqam` | candidate |
| `projects.biochemical-wearables` | `projects/biochemical-wearables` | candidate |
| `projects.ctrl` | `projects/ctrl` | candidate |
| `projects.engineering-pocs` | `projects/engineering-pocs` | candidate |
| `projects.epistemic-plant-bootstrap` | `projects/epistemic-plant-bootstrap` | candidate |
| `world.canada-clean-energy` | `world/canada-clean-energy` | candidate |
| `world.canada-climate-readiness` | `world/canada-climate-readiness` | candidate |
| `world.engineering-signals` | `world/engineering-signals` | candidate |
| `world.financial-opportunities` | `world/financial-opportunities` | candidate |
| `world.financial-signals` | `world/financial-signals` | candidate |
| `world.industrial-constraints` | `world/industrial-constraints` | candidate |
| `world.industrial-signals` | `world/industrial-signals` | candidate |
| `world.resource-allocation` | `world/resource-allocation` | candidate |

## Inventory coverage

| Surface | Status | Total |
| --- | --- | --- |
| chatgptProjects | not-observed | unknown |
| chatgptSpaces | not-observed | unknown |
| repositoryUnits | complete | 18 |

The projection contains 1 organizational groups, 12 admitted projects, 13 candidates, 18 registered units, and 8 registered tasks. These are repository counts, not a native Project or Space census.

## Private reconciliation

`private-bindings.cue` validates a private account-scoped input. Every admitted Factory project requires realized entrypoints and one verified, unique Space binding for complete reconciliation; group entrypoints must also be realized. Groups cannot be binding owners. A native ChatGPT Project association is optional for a Factory home; observed native Projects are enumerated separately and must each map to one admitted Factory project before reconciliation can be complete. Both enumeration surfaces must be complete, with exhausted pagination and no acquisition gaps; the native Project total must equal its census row count. Registry candidates are not silently admitted or discarded.

The validator checks declarations and emits aggregate status only. It does not authenticate receipts, perform native operations, change permissions, run schedules, or establish archived-chat/content disposition coverage.

## Reproduce

```sh
python3 operations/project_layout.py project
python3 operations/project_layout.py project --check
python3 operations/tests/check_layout.py
python3 operations/project_layout.py validate-bindings /private/bindings.json
```

Use the repository CUE version. Keep private instances outside Git. See [AGENTS.md](AGENTS.md) for procedures and [design.md](design.md) for authority boundaries, migration states, and reconciliation scope.
