# Factory operations

Read root `AGENTS.md`, `operations/contract.cue`,
`operations/private-bindings.cue`, `project-layout.cue`, `registry.cue`, and
`operations/design.md` before changing project organization or reconciliation.

## Authority

This folder owns the cross-Factory project layout and its reconciliation
constraints. It is the entrypoint for daily organizational operations; it does
not establish a daily schedule, enable an automation, or replace task-native
outcomes. Registry tasks, selected monitor profiles, substrates, project
semantics, and account access rules keep their existing authorities.

Follow CUE schema → constrained instance → projection → adapter. Edit the root
instance, then run `python3 operations/project_layout.py project`. Validate
with `python3 operations/project_layout.py project --check` and
`python3 operations/tests/check_layout.py` using the repository CUE version.
Do not hand-edit generated `README.md` or `project-layout.json`.

## Admission and physical state

An admitted project requires one unique canonical directory with `AGENTS.md` and
`contract.cue`, and one canonical ChatGPT Space. Layout v2 separates organizational
groups from projects. A group has a top-level folder and direct Factory parent;
its member projects use exactly `<group-folder>/<project-id>`. Membership comes
from project parent references, without a second editable list. Other projects
keep top-level homes even when their logical parent is a project. Group and
project identities and canonical locations must not conflict.

Groups have their own `AGENTS.md` and `contract.cue`, but do not own registry
units, tasks, native Project mappings or canonical Spaces. Security has a Factory
navigation Page and distinct Mobile and Opsec homes. Registered units are
candidates until explicitly admitted; registry names do not establish native
Project or Space identities.

Record current paths and pending migrations honestly. Mark entrypoints realized
only when the adapter verifies every listed descriptor exists without symlinks
or path escape. Canonical home instructions dispatch to narrower task procedures;
they do not replace local `.agents` files. A facade contract may delegate to a
narrower authority without relocating its semantics.

An organizational home may be admitted while domain qualification remains
unresolved. Compute, Mobile and term use `#QualificationHome` constrained
instances: their entrypoints exist, but their scope, domain authority and
implementation need the evidence declared locally. A name or adjacent document
does not admit domain work. Establish any new domain contract through a separate
bounded engineering issue before replacing that qualification boundary.

## Private reconciliation

Keep private binding instances, account identifiers, acquisition receipts, and
native inventories outside Git. Validate a local private instance with
`python3 operations/project_layout.py validate-bindings /private/bindings.json`.
This operation emits aggregate status only and performs no native writes.

Complete reconciliation requires complete native Project and Space enumeration,
realized group entrypoints, verified unique Space bindings for every admitted
Factory project, and an explicit mapping for every observed native Project.
A Factory home need not have a native
ChatGPT Project; never fabricate one to satisfy its Space binding. Keep observed
native Projects in the separate private census and leave unresolved scope unmapped.
Enumeration completeness is separate from mapping completion and does not establish
archived-chat or conversation-content disposition coverage. Inspect authenticated
read receipts separately: CUE validates declarations, not whether an external
resource exists or permissions were respected.

Preserve original content, access controls, immutable runs, and canonical
bindings during cutover. Retain placeholder containers as mapping candidates
until backing files and history are accounted for; an empty Page tree alone
does not justify pruning a Space or Project.
