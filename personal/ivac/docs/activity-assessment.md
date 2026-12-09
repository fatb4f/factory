# Functional assessment contracts

Consumers can read a task, compare two periods or audit the underlying evidence without a portal. No UI state or application file format is needed. Keep manifests, observations, links, source bytes and derived exports outside Git. The repository contains a general reference catalogue and synthetic fixtures.

## Authority and projections

- `contracts/personal/ivac/workbench/activity_assessment.cue` defines the closed transport. A task groups stable activity IDs. Each observation specifies performance, help, measurements and optional context. Its parent activity and finding retain the original task wording, degree, frequency, assistance, period, attribution, limits and anchors.
- `activity_references.cue` contains published examples, source URLs and locators. Their scope identifies the regulatory unit, temporary provisions, separate assistance and relocation measures, or external instruments. Annex II offsets are pinned to the text digest. References can prompt a question. They cannot supply a case observation or select a class.
- `activity_links.cue` unifies the transport with the [longitudinal index](longitudinal-index.md). The task and observation sets must cover the original activity IDs exactly once. Related findings identify context or contrary material separately. An earlier/later comparison requires distinct findings for the same task, a question and an alternative reading. Periods may be textual. The author is responsible for checking chronology and comparability.

A task cannot cite a finding behind one of its own observations as contrary evidence. Different questions may compare the same two observations. Repeating an identical comparison under another ID is invalid.

An empty list means no item was encoded. An unknown outcome does not imply independence, failure or zero help. Keep achieved performance separate from assistance that was needed, offered, recommended or actually received. A frequency requires a positive number of comparable opportunities in its observation window. Never count entries, scheduled appointments or copied reports as independent events. Do not convert test percentiles into impairment percentages.

## Reproduction

Use the IVAC integration environment from the repository root. Run the type generator with `--check` for drift and run `python scripts/test_ivac_activity_assessment.py` for synthetic positive and negative checks. To refresh the generated transport after a schema change, run `python scripts/generate_ivac_workbench_types.py`.

In private storage, CUE fragments in one package can define `index` and `assessment` across multiple files. Export the complete input, preserving the original baseline and supplement as distinct fragments. The Python entry point `ivac_activity_assessment.project(index, baseline_bytes, blobs, assessment)` takes caller-supplied bytes keyed by SHA-256. It verifies both transports, the baseline and source digests, and obtains the pinned annex corpus independently. It validates the full CUE conjunction before exporting paths, joined records and references. A digest establishes byte identity only. Source interpretation, completeness and professional review remain separate.

For a native CUE consumer, bind `activityAssessment.index.input`, `activityAssessment.index.corpus` and `activityAssessment.input` to the verified index, verified public corpus and assessment. Validate the complete `#ActivityAssessment` before exporting `activityAssessment.projection`. Use the shared source verification procedure for external bytes. No records or filenames are discovered from the input.

From `paths.byTask`, follow an observation ID to `records` and its finding ID to `paths.byFinding`. Existing evidence and contrary roles remain available through questions, source elements and candidate Annex I or II targets. Traverse `paths.byExample` for prompts only. Use `references.examples` and `references.sources` to retrieve the published source. Neither an empty path nor a populated one determines causation, permanence, severity or eligibility.
