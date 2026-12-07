# Project layout and private reconciliation

## Contract and data flow

`operations/contract.cue` is the narrow authority for public project layout.
The root `project-layout.cue` instance injects the existing registry and declares
which projects are admitted. `operations/project_layout.py` exports that CUE
value, checks actual descriptor paths, and projects deterministic JSON and
Markdown. No handwritten Python model competes with the schema.

`operations/private-bindings.cue` is a separate schema for private instances.
The adapter combines a freshly exported public layout with one private input
only for validation. Private inputs cannot supply or replace the public layout,
and no private object is passed to a public projection command.

The operations package imports only standard CUE packages and the low-level
registry unit contract. It must not import the root package or concrete project
packages. This keeps the dependency direction acyclic when the root joins
operations, Monitoring, Python-stack and other project instances.

## Admission, hierarchy and physical placement

The admitted homes include Spaces, Python stack, Monitoring, OSS Landscapes and
Factory operations; Cyber Incidents, IVAC, Gym and Opsec provide entrypoints to
their existing domain authorities. Mobile has a qualification entrypoint. Compute records its active boundary
and the review of its proposed bounded harness under `compute/`. Organizational
admission is distinct from admitting domain semantics or execution.

Spaces, OSS Landscapes, Cyber Incidents, IVAC and Gym own their existing registry units without
changing the registered paths or identities. The remaining registered units are
accounted for as candidates. Candidate rows are derived by subtracting admitted
ownership from the registry; every unit must appear exactly once. Neither a unit
nor a public home establishes a native ChatGPT Project identity.

`factory.project-layout/v2` gives each admitted project one public ID, one unique
canonical `projectPath`, and fixed `AGENTS.md` and `contract.cue` paths within
that directory. It replaces v1's slash-free `rootFolder`; old v1 values require
an explicit migration and are rejected by the v2 schema.

The separate closed `groups` map contains organizational records. A group has a
top-level `groupFolder`, colocated entrypoints, a direct Factory parent and depth
one. Group and project IDs are disjoint, group folders are unique, and a project
cannot occupy a group folder. Groups cannot declare registry ownership, native
bindings or a membership list. Member projects are derived from project parent
references in the root instance.

A project's logical parent is Factory, an admitted project, or an admitted group.
A direct group member must use exactly `<group-folder>/<project-id>`. All other
projects use one top-level directory component. Positive depth equal to parent
depth plus one rejects self-parenting and longer cycles. Project hierarchy does
not itself permit physical nesting: Factory → Monitoring → OSS Landscapes still
coexists with `monitoring/` and `oss-landscapes/` homes. The root instance derives
those parent links from the existing Monitoring catalog, preserving its narrow
navigation authority.

Security is the first organizational group. `security/contract.cue` constrains
the Operations group schema and the root instance injects that value. Mobile and
Opsec move to `security/mobile/` and `security/opsec/` while retaining their public
IDs and distinct canonical Spaces. Security gets a navigation Page in Factory,
without an additional native Project or Space. This grouping does not admit a
security program, merge domain semantics or qualify Mobile's unresolved scope.

Current physical roots and descriptor paths are explicit. `pending` records
work still needed; `realized` requires the canonical folder and colocated
entrypoints. The adapter rejects missing paths, traversal, and symlink ancestors.
It also checks all listed current descriptor files, including delegating
authorities for both groups and projects. These are filesystem checks, not claims
that every implementation file has moved.

Monitoring and OSS Landscapes expose thin top-level contract entrypoints that
delegate to existing narrower CUE authorities. Their semantics, profile
ownership and sealed research artifacts do not move. The separately merged Spaces
and Python migrations provide their actual canonical paths. Legacy compatibility
pointers remain explicit rather than becoming a second implementation authority.

Cyber Incidents, IVAC, Gym and Opsec use the same facade pattern. Their retained
domain paths and procedures remain explicit in the layout. Cyber Incidents is
logically under Monitoring and keeps both existing stream views. Opsec's manual
domain authority remains in `projects/opsec/`; its independent UAV research
remains distinct inside the moved canonical home. Mobile constrains the shared `#QualificationHome` schema. Compute retains
its baseline qualification instance and declares its active entrypoint in
`compute/contract.cue`. Its admission decision constrains which entrypoint a
reviewed candidate can bind.

The independent term home was withdrawn under the owner's explicit retirement
decision. Its searchable workstream alias remains in `docs/workstreams/index.cue`
with a typed organizational retirement record. The routing note at
`operations/retirements/term.md` preserves the distinction between retained
material and an admitted project. Native content and container dispositions are
separate private records; this repository change cannot establish their completion.

## Private identities and cardinality

The private format remains `factory.project-bindings/v1`: its rows bind projects,
never organizational groups. Native ChatGPT Project, Space and root Page IDs have
distinct types. Public project IDs are independent stable slugs. Each private binding is `unbound`,
`candidate`, `blocked` or `verified`; candidate possibilities are not canonical
bindings. Verified Space rows require Space/root identities, an observation
timestamp, and authenticated Space/root-association read references. They do not
require a native ChatGPT Project: a Factory operations home may exist without one.

The separate private `nativeProjects` census records every observed native Project
with its identity, timestamp and read receipt. A row is either `unmapped` with a
reason, or `mapped` to one admitted Factory project with mapping evidence. Native
Project association is therefore optional for a Factory home, while every observed
native Project remains explicitly accounted for. No native identity is invented
from a repository folder, registry unit, title or Space.

Within one account/workspace-scoped input, public project IDs are unique.
Verified Space IDs and root Page IDs each have one owner. Census native Project
IDs are unique, and a mapped Factory owner cannot be reused by another native
Project. Private rows can reference only admitted public projects. CUE validates these
declarations and their evidence shape, not the authenticity of a receipt or the
current access state of the service.

`complete` reconciliation has the explicit scope
`admitted-factory-and-observed-native-projects`. It requires every admitted project
to have realized entrypoints and a verified Space binding, every group to have
realized entrypoints, and every observed native Project to be mapped to an
admitted Factory project. Both native enumeration
surfaces must report exhaustive acquisition, exhausted pagination, known totals and
zero acquisition gaps. Complete native Project enumeration additionally requires
its total to equal the census row count. A known Space total cannot be smaller than
the verified Space set. Missing bindings, pending migrations, unmapped native
Projects and incomplete acquisition prevent complete reconciliation.

Enumeration completeness and reconciliation completion are distinct. An exhaustive
Project census can be complete while some observed Projects remain unmapped and
reconciliation stays partial. Registry candidates alone do not block reconciliation
because they have not been admitted as Projects. Observed native Projects awaiting
admission do block it; there is no implicit exclusion or automatic admission.
These container-level constraints do not establish complete archived-chat inventory
or conversation-body review, and cannot authorize content pruning.

## Operational boundaries

The adapter is a local projection and validation boundary. It has no native
transport, credential handling, permission changes, scheduler or publication
operation. Validation outputs only aggregate status; private input and CUE errors
are not copied into generated public artifacts. Public projections reject native
identity markers as an additional egress check.

An executor must inspect authenticated observations and preserve the previous
canonical binding until cutover is verified. Repository placement does not
authorize a destructive move. Native hierarchy, logical project hierarchy, and
physical repository paths are related by explicit contracts and receipts rather
than name matching. Placeholder containers remain candidates until their files,
threads, identity and scope are reconciled.
