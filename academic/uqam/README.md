# UQAM academic substrate

`academic.uqam` contains the institutional catalog and term-specific syllabus records.

## Catalog

Semantic authority: `contracts/academic/uqam/catalog/`

The catalog models slower-changing UQAM substrate such as university units, programs, associations, student groups, community resources, services and explicit source-supported relationships.

## Syllabus

Semantic shape: `contracts/academic/uqam/syllabus/`

`academic/uqam/syllabus/` stores term-qualified course corpora. Current course authority, topic resources, historical assessment evidence, concept dependencies, assessment structure and course-specific correction constraints stay distinct. Relationship edges carry both a derivation basis and evidence source IDs so inferred topology cannot masquerade as an explicit source fact.

The syllabus substrate is not scheduled by `registry.cue`; it changes when course material is acquired or revised.

## Scheduling

The catalog is available for research. The dispatcher reads its scheduled tasks from [the Factory registry](../../registry.cue), which has no task for this unit.
