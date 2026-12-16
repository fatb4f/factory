# Review one Annex I entry across a timeline

[`#AnnexITimelineReview`](../../../contracts/personal/ivac/workbench/annex_timeline.cue) materializes candidate paths and a coverage audit for one unit. All inputs must be authorized for the same audience. Keep the package, database, private bindings and output outside Git.

## Materialization

1. Ingest the complete [timeline exchange](timeline-ingestion.md) using `ivac_timeline.ingest`. Retain the package digest and the event, anchor and comparison counts from the ingestion receipt. Read the acquisition and unfiltered anchor and comparison rows from the same verified package. Reverify the package and table digests before reusing stored rows. Counts alone cannot authenticate rows or establish that the provider supplied every source.
2. Use the package bytes as the [longitudinal](longitudinal-index.md) and [activity](activity-assessment.md) baseline. Key each linked document by resolved source ID and each element by anchor ID. Hash the exact UTF-8 quote for that element. Verify source bytes through `verify_sources` and replay the Gazette through `ivac_annex_corpus.verified`. Retain OCR review status independently of byte verification.
3. Supply one unit number and one disposition per anchor. For a linked anchor, nominate the question, finding, severity marker, criterion passage and rationale. The question must target that marker on this unit. The finding must cite that element. CUE obtains the evidence or contrary role from the existing index. A criterion passage is a review candidate. A marker and a passage in the same unit do not prove a legal pairing or satisfy a criterion.
4. Validate the entire instance with `cue vet -c` before exporting `annexTimeline.projection`. Supply only the inputs shown in the [synthetic test](../../../scripts/test_ivac_annex_timeline.py). The projection is computed. Use the existing analytics IR and Ibis adapter for subsequent relational queries.

| Output | How to read it |
| --- | --- |
| `byUnit` | Unit → severity block, passage and mark → criterion block and passage → question → evidence role → finding → anchor ID and route index. |
| `byAnchor` | Resolve the same route to its attributed statement, period, limits, gaps, tasks, performance, help, comparisons, scheduled contacts and adjacent transitions. Resolve source ID, page, text hash and half-open offsets through the pinned package. |
| `byEvent` | Start from an event and follow its ordered anchor IDs back to candidate routes. Keep events with no anchors and unknown dates visible. |
| `coverage` | Count each anchor once across linked, unrelated, unresolved and inaccessible dispositions. The last three require reasons. Retain provider gaps separately. |

An empty candidate set can be valid. It does not establish absence of impairment. A locator without an exact verified span cannot support a linked route. No class, percentage, causation, permanence, applicability or award is selected.

## Synthetic check

From a qualified IVAC worktree run `.venv/bin/python scripts/test_ivac_annex_timeline.py`. The test builds an invented ZIP and temporary DuckDB database, uses the public Gazette and exercises Unit 1. It accounts for five anchors across two events, including one event without evidence. Two anchors link to the same question in opposite roles. The other three carry reasons for remaining unlinked. The test also exercises an entirely unresolved inventory and invalid inputs. The numbers describe the fixture only.
