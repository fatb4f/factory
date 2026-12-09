# Monitoring result projections

The [target audit](audit.md) covers every Monitoring leaf and registry task. The first native reader projects committed engineering-signals, canada-clean-energy and canada-climate-readiness manifests. Their narrow CUE contracts must select event-watch and validate each input. The [watch mapping](watch.cue) verifies the live catalog and procedure binding, maps events to observations and unifies every result with its enclosing [run](contract.cue).

Use CUE 0.16.1 and Python 3.12 from a Factory clone with full Git history.

```sh
uv run --no-project --python 3.12 python -m monitoring.results.project engineering-signals 20261127T153805Z
uv run --no-project --python 3.12 python -m monitoring.results.project engineering-signals 20261127T153805Z --format markdown
uv run --no-project --python 3.12 python -m monitoring.results.project engineering-signals 20261127T153805Z --publish
```

The source URI identifies the retained commit, file and evidence locator. The SHA-256 covers the original manifest bytes. The reader ignores local Git replacements and grafts when resolving source objects and history. Each item retains its source, channel, record identity, URI and revision. The watch observation time is the recorded acquisition time. Optional publication dates retain their original precision. An opaque record ID without a source URI fails admission. Coverage describes the bounded upstream run. A gap on a published run remains visible in both outputs. A result's title, summary and epistemic state are separate fields. The native mapping emits unassessed observations. A supported claim in an interchange envelope requires an explicit upstream decision reference and compatible evidence. CUE can check that declaration's structure; only a qualified native adapter may publish.

`--publish` creates `monitoring/results/<target-id>/<run-id>.json` and `<run-id>.md`. Readers follow `index.json`, which contains both digests per run and the greatest indexed UTC run ID as `latest`. Backfilling an older run preserves that pointer. It represents normalized publication and can include a partial run. Native comparison baselines remain task-owned.

Writers on a local POSIX filesystem lock the target directory, verify indexed bytes, link immutable files without replacement, read each installed artifact back and compare it with the admitted deterministic bytes, sync the directory, then replace and sync the index. The indexed SHA-256 values come from those readbacks, including when recovering an interrupted write. Repeating an indexed run fails. After interruption, repeat the identical publication to finish an exact unindexed pair or single file. A conflicting orphan, damaged pointer or modified indexed file stops publication. Readers should ignore unindexed files. A normalized projection can be regenerated offline from its retained upstream bytes and the corresponding adapter revision.

## Read-only review

```sh
uv run --no-project --python 3.12 python -m monitoring.results.review /path/to/first.json /path/to/second.json > /tmp/monitoring-review.json
```

The adapter validates each envelope, reproduces it from its retained native manifest, and exports two generic `review-desk/1` collections for one target and task. Runs link to adjacent selected runs for manual comparison. Records expose summaries, source URIs, locators and provenance. The run view includes coverage gaps. The Collections Browser of [Review Desk at `7359030`](https://github.com/fatb4f/factory/tree/7359030259e9d99854fc70b0f5de115f57dc77f4/personal/ivac/review-desk) can inspect these records offline. Its source-link renderer supports HTTPS. The IVAC annex enricher on main requires its own evidence profile and sequela units. This projection uses only generic collections. The Markdown files are a standalone reader.

## Qualification

```sh
cue vet -c=false ./monitoring/results
uv run --no-project --python 3.12 python -m unittest -v monitoring.tests.test_results
uv run --no-project --python 3.12 --with-requirements scripts/requirements-ivac-regulatory.txt python monitoring/results/generate_types.py --check
```

The last command checks the generated Python transport types using the existing pinned generator. The runtime requires only CUE and the Python standard library. To reproduce the offline Chromium compatibility trial, make the inspected public Desk commit available in the local object database and run the following commands.

```sh
git fetch origin refs/pull/364/head
uv run --no-project --python 3.12 python -m monitoring.tests.check_results_desk
```

## Industrial Constraints

`python -m monitoring.results.project industrial-constraints 20261127T153805Z`
selects the [event-watch mapping](industrial_constraints.cue). The native
manifest selects the admitted events. Its explicit document references resolve
opaque record IDs. The publisher verifies the exact report, summary and evidence
bytes from the same Git tree, then preserves the primary source family,
publisher, channel, record ID, URI, revision and acquisition time. Observation
dates preserve native precision. The manifest URI and SHA-256 bind the run to
its decision and declared digests. Evidence locators identify both the event
and the retained documents within the pinned evidence artifact. Publication
preserves affected record references in the coverage gaps.

| Native run | Admitted native references | Exact artifact digests | Normalized disposition |
| --- | ---: | ---: | --- |
| 20260905T171620Z | 4 | 3/3 | 4 unassessed observations, partial coverage |
| 20260907T121304Z | 2 | 2/3 | Rejected at byte verification. Separately, the NRC document kind fails its declared native schema in both serializations. |
| 20260914T123204Z | 0 | 3/3 | Empty admitted run, partial coverage |
| 20260921T122705Z | 1 | 3/3 | Rejected. The event kind `funding-awarded` is outside the native vocabulary. |
| 20261127T153805Z | 1 | 3/3 | 1 unassessed observation, partial coverage, day-precision observation date |

The September 21 manifest records the Git blob ID of its contract file. The
reader verifies the exact path and blob in the sealing tree before evaluating
that revision’s domain and phase. The remaining contract revisions identify
commits. The reader qualifies both manifest and evidence against the declared
native revision and current mapping. A diagnostic replay of September 7
found that record 1, `doc.nrc.advanced-manufacturing-initiative.2026-09-04`,
uses `documentKind: government-program`. Both equal parsed inputs fail the
original `#DocumentKind` at `ac5721e`. The other three records pass
their individual native types. The date-only observation on November 27 remains `2026-11-23`.

Run `python -m unittest monitoring.tests.test_constraints_results` to
reproduce all five dispositions, the adversarial fixtures, backfill and Desk
reproduction. The offline Chromium trial above also exercises Industrial
Constraints, including source links and the empty run.

## Industrial Signals

The event-watch reader requires an admitted source channel, record URL, native observation date or timestamp, and one matching successful acquisition attempt per event. The JSON preserves industrial event details, typed acquisition attempts, source provider bindings, and follow-through gaps. Run the historical audit from the repository root.

```sh
python -m monitoring.results.industrial_audit
python -m monitoring.results.project industrial-signals 20261127T153805Z
```

The audit accepts `--revision <commit>` to examine a candidate history separately. Its disposition concerns publication eligibility at the selected revision. Publishing a normalized run is a separate operation.

## Cyber Incident Watch

The two stream views read the daily publisher's exact manifest, Git blobs, originating pointer and predecessor chain. Each native fact remains an unassessed observation, including attributed reports. The v2 daily transport has a run-scoped `checkedAt`. Record acquisition, observation, publication and run generation times have no corresponding field in daily v1 evidence. Native event dates, event timestamps and citation source dates retain their separate meanings and precision.

```sh
python -m monitoring.results.project global-cyber-incidents 20261127T153805Z
python -m monitoring.results.project canadian-surveillance 20261127T153805Z
python -m monitoring.results.cyber_weekly /path/to/native-weekly-review.json --repos /path/to/catalog-repos
```

The weekly command invokes the native weekly receipt checker, resolves assessments to their committed daily facts, and preserves assessed use and explicitly cited contradictions. It returns a review-date projection. Weekly publication requires a retained weekly result and a separately admitted publication identity. The December 7 candidate dispatcher ledger records `coverage_gap` and contains no weekly assessment artifact.

### Retained weekly gap

The [December 7 identity](../tests/weekly/identity.json) binds the exact
[native review](../tests/weekly/review.json), normalizer revision and
[qualified bytes](../tests/weekly/qualification.json). This December 9 manual
replay covers November 30 through December 6 in Toronto. There were no sealed
daily publications in that window. Coverage remains unknown in both streams.
Catalog reads alone establish no assessments.

```sh
python -m unittest monitoring.tests.test_cyber_results.CyberResults.test_retained_weekly_identity
python -m monitoring.tests.weekly.verify --repos /path/to/catalog-repos
```

The first command verifies the pinned bytes and [CUE binding](weekly_identity.cue)
offline. The second also replays the native checker, daily chain and both
catalogs against the pinned revisions in local Git repositories named
`misp-galaxy` and `attack-stix-data`. Omit `--repos` to read those revisions
from GitHub. Run with full Factory history.

The identity applies only to qualification of this gap. It is independent of
daily timestamps, dispatcher receipts and the normalized index. The existing
v1 and v2 transports exclude weekly tasks. A weekly assessment requires its
own admitted transport before the shared publisher can index it.
