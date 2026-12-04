# Factory project layout

Generated from `project-layout.cue` by `operations/project_layout.py`. Edit the constrained instance and regenerate.

Each admitted project has one canonical top-level folder and requires one canonical ChatGPT Space. Native identity and verification remain in a separate private input; this public projection does not establish a binding.

## Admitted projects

Logical hierarchy is independent of flat repository storage. `realized` means the listed entrypoints exist; it does not relocate delegated semantic authority or imply a verified native binding.

| Project | Logical parent | Canonical folder | Entrypoints | Current CUE authority / entrypoints |
| --- | --- | --- | --- | --- |
| monitoring | factory | `monitoring/` | realized | `monitoring/contract.cue`, `contracts/architecture/monitoring-catalog.cue` |
| operations | factory | `operations/` | realized | `operations/contract.cue`, `operations/private-bindings.cue` |
| oss-landscapes | monitoring | `oss-landscapes/` | realized | `oss-landscapes/contract.cue`, `oss-landscapes/contracts/landscape.cue` |
| python-stack | factory | `python-stack/` | realized | `python-stack/contract.cue` |
| spaces | factory | `spaces/` | realized | `spaces/contract.cue` |

### Physical state and authority

- **monitoring:** The colocated entrypoint delegates to the narrower architecture catalog; domain authority was not relocated.
- **operations:** Cross-Factory layout and reconciliation only; schedules and task-native outcomes remain with the registry and task owners.
- **oss-landscapes:** The colocated entrypoint delegates to the existing landscape contract; selected monitor profiles keep their authority.
- **python-stack:** The shared compatibility profile has its own top-level home; domain semantics and runtime dependency pins retain their narrower owners.
- **spaces:** The canonical top-level home contains the existing contract, adapter, generated types and task dispatcher; registry identity and plan-only qualification remain unchanged.

## Registry candidates

These registered units are accounted for without automatically admitting them as distinct ChatGPT Projects. Their existing task agents and schedules retain their authority. Admission requires explicit evidence and a unique canonical folder.

| Registered unit | Current physical root | Admission |
| --- | --- | --- |
| `academic.uqam` | `academic/uqam` | candidate |
| `personal.gym` | `personal/gym` | candidate |
| `personal.ivac` | `personal/ivac` | candidate |
| `projects.biochemical-wearables` | `projects/biochemical-wearables` | candidate |
| `projects.ctrl` | `projects/ctrl` | candidate |
| `projects.cyber-incidents` | `projects/cyber-incidents` | candidate |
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
| repositoryUnits | complete | 17 |

The projection contains 5 admitted projects, 16 candidates, 17 registered units, and 15 registered tasks. These are repository counts, not a native Project or Space census.

## Private reconciliation

`private-bindings.cue` validates a private account-scoped input. Every admitted Factory project requires realized entrypoints and one verified, unique Space binding for complete reconciliation. A native ChatGPT Project association is optional for a Factory home; observed native Projects are enumerated separately and must each map to one admitted Factory project before reconciliation can be complete. Both enumeration surfaces must be complete, with exhausted pagination and no acquisition gaps; the native Project total must equal its census row count. Registry candidates are not silently admitted or discarded.

The validator checks declarations and emits aggregate status only. It does not authenticate receipts, perform native operations, change permissions, run schedules, or establish archived-chat/content disposition coverage.

## Reproduce

```sh
python3 operations/project_layout.py project
python3 operations/project_layout.py project --check
python3 operations/tests/check_layout.py
python3 operations/project_layout.py validate-bindings /private/bindings.json
```

Use the repository CUE version. Keep private instances outside Git. See [AGENTS.md](AGENTS.md) for procedures and [design.md](design.md) for authority boundaries, migration states, and reconciliation scope.
