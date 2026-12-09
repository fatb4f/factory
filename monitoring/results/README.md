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

Writers on a local POSIX filesystem lock the target directory, verify indexed bytes, link immutable files without replacement, sync them, then replace and sync the index. Repeating an indexed run fails. After interruption, repeat the identical publication to finish an exact unindexed pair or single file. A conflicting orphan, damaged pointer or modified indexed file stops publication. Readers should ignore unindexed files. A normalized projection can be regenerated offline from its retained upstream bytes and the corresponding adapter revision.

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

## Cyber Incident Watch

The two stream views read the daily publisher's exact manifest, Git blobs, originating pointer and predecessor chain. Each native fact remains an unassessed observation, including attributed reports. The v2 daily transport has a run-scoped `checkedAt`. Record acquisition, observation, publication and run generation times have no corresponding field in daily v1 evidence. Native event dates, event timestamps and citation source dates retain their separate meanings and precision.

```sh
python -m monitoring.results.project global-cyber-incidents 20261127T153805Z
python -m monitoring.results.project canadian-surveillance 20261127T153805Z
python -m monitoring.results.cyber_weekly /path/to/native-weekly-review.json --repos /path/to/catalog-repos
```

The weekly command invokes the native weekly receipt checker, resolves assessments to their committed daily facts, and preserves assessed use and explicitly cited contradictions. It returns a review-date projection. Weekly publication requires a retained weekly result and a separately admitted publication identity. The December 7 candidate dispatcher ledger records `coverage_gap` and contains no weekly assessment artifact.
