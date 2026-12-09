# Monitoring analytical qualification

[Issue #389](https://github.com/fatb4f/factory/issues/389) under [#388](https://github.com/fatb4f/factory/issues/388).
This offline fixture asks how many synthetic release observations have a revision
for the registered MISP source. The source registration is real. Every observation,
coverage flag and seal is synthetic. No release claim or operational baseline can
be derived from this experiment.

## Reproduce

Use CUE 0.16.1 and Python 3.12 on Linux from the repository root.
Dependencies are local to this experiment. The dlt probe uses a disposable
DuckDB database with telemetry disabled. The benchmark has no cloud client.

```sh
uv venv --python 3.12 /tmp/factory-389
uv pip install --python /tmp/factory-389/bin/python -r monitoring/analytics/requirements.txt
. /tmp/factory-389/bin/activate
cue vet -c=false ./monitoring/analytics
python -m unittest -v monitoring.analytics.test_qualify
python -m monitoring.analytics.qualify
bash scripts/validate-ibis-introspection.sh
bash scripts/validate-marimo-adapter.sh
python scripts/project_monitoring_catalog.py --check
python monitoring/tests/check_catalog.py
python monitoring/tests/check_landscapes.py
```

## Authority and evidence

Paths below refer to [Factory at 6703a21](https://github.com/fatb4f/factory/tree/6703a21374a9ab44c55ada16ab77c5a4bd87593a)
plus this fixture. The local [profile](contract.cue) references the shared
Python stack and existing contracts. It introduces no global dependency pins.

| Stage | Owning paths and symbols | Evidence and boundary |
| --- | --- | --- |
| Selection | [Registry](../../registry.cue), [scope](../oss-landscapes/misp/registration.json), [schedule](../oss-landscapes/schedule.json), [OSS profile](../../contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue) `#Schedule`, `#RunEvidence` | fsspec reads local registration bytes. The fixture checks the scheduled task and registration. The separate landscape tests exercise coverage. No upstream fetch. |
| Acquisition | [Observations](../defensive/observations.py) `Observation`, `validated`, `snapshot` and [defensive contract](../defensive/contract.cue) `#Observations` | Existing Pydantic and CUE checks precede the immutable write. [dlt probe](frozen_schema.py) separately checks merge retries and frozen-column rejection. It does not feed the weekly worker. |
| Storage and baseline | [Storage](../../contracts/state/storage.cue) `#StorageSnapshot`, [comparison](../../contracts/state/comparison.cue) `#BaselinePointer`, [worker](../../oss-landscapes/.agents/AGENTS.md) | Local Parquet is written, read, hashed and decoded into Arrow, then copied into temporary DuckDB tables. This fixture never creates a worker seal, reconciles a pointer or sends a notification. |
| Plan | [Analytics IR](../../contracts/state/analytics-ir.cue) `#RelationalPlan`, [introspection](../../contracts/state/introspection.cue), [Ibis adapter](../../runtime/ibis_adapter.py) `lower_relational_plan` | CUE binds both input hashes, join keys, grain, counts and ordering. The existing adapter constructs the expression and introspection graph. DuckDB executes it. Only SQL compilation was tested for BigQuery. |
| Presentation | [Workbook](../../contracts/state/workbook.cue) `#ProjectionResult`, [executor](../../runtime/workbook.py), [Marimo adapter](../../runtime/marimo_adapter.py), [runner](qualify.py) | The CUE column list generates a strict Pydantic row model at runtime. The workbook validates snapshot identity. CUE vets the result. JSON replay with the same row selection preserves metadata and table values. No browser, hosted notebook or publication was exercised. |

## Measured results

[Captured samples and versions](benchmark.json), 2026-12-09, Linux x86-64.
Each size ran three times in one process, including initial import overhead on
the first materialization. Materialization includes validation, Parquet writing
and reading the file bytes. Query time includes DuckDB execution and Arrow
result conversion after table creation and SQL compilation. These are separate
measurements. Peak process RSS was 289,492,992 bytes across the whole run.
With three repetitions the medians are descriptive. No latency threshold is inferred.

| Unique input rows | Rows with revision | Median materialization, ms | Median query, ms |
| ---: | ---: | ---: | ---: |
| 12 | 8 | 44.994 | 5.995 |
| 300 | 200 | 86.089 | 5.200 |
| 3,000 | 2,000 | 377.991 | 4.959 |

All nine runs preserved exact integer counts, one output row per registered
source and both input digests. Each run included one extra retry. One third of
revisions were null. A single group cannot establish multi-group ordering.
The [nine tests](test_qualify.py) include rejection of three invalid observation
shapes, a frozen dlt column change, unapproved joins and metrics, missing receipt
fields, partial coverage, failed seal flags and altered lineage. Exact Arrow
round trips cover decimal, nested nulls and the repeated Toronto daylight-saving
hour. One simulated timeout recovered from an authorized copy. Missing, denied
and altered copies failed closed. Authorization is a test input.

## Compatibility decisions and unresolved work

| Capability | Fit | Decision and evidence limit |
| --- | --- | --- |
| CUE, generated rows, Arrow, Parquet | Native | Retain. Round trips passed for the tested values. Byte identity is checked separately from semantic equality. |
| Ibis, DuckDB, Marimo | Adapter | Reuse existing code. The fixture counts non-null revisions. The existing defensive weekly comparison counts distinct revision identities and remains separate. |
| dlt and fsspec | Adapter | Evaluate per source. Local retry and drift checks passed. Incremental cursor migration and remote storage remain untested. |
| BigQuery | Adapter | Evaluate on an authorized dataset. Zero remote executions. Equivalence, query cost and scanned bytes are unknown. Compare exact schema, order, multiplicity, nulls and provenance before adoption. |
| ODCS 3.2.0 and ODPS 1.1.0 | Bridge | Evaluate derived schema and product descriptions only. Preserve admission, lineage and baseline semantics in CUE until round trips demonstrate fidelity. |
| OORS 0.8.1 and Apache Ossie 0.3.0.dev0 | Unknown | Monitor drafts. Observability results and semantic metadata need separate checks for evidence identity, unsupported operations and loss. |
| Docling, DuckDB-WASM, Mosaic and Perspective | Unknown | Defer. This workload has no document layout, browser transfer or streaming requirement. Extraction fidelity and browser memory limits remain unmeasured. |

Primary references inspected on 2026-12-09 include the [Bitol roadmap](https://bitol.io/roadmap/),
[Ossie draft](https://github.com/apache/ossie/blob/main/core-spec/spec.md),
[dlt contracts](https://dlthub.com/docs/general-usage/resource),
[Ibis tables](https://ibis-project.org/reference/expression-tables.html) and
[Arrow Parquet writer](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.write_table.html).

The [taxonomy issue](https://github.com/fatb4f/factory/issues/152) remains separate.
The data-stack scope has no matching registration in the pinned schedule.
Intake, a manual review receipt, hosted activation, a sealed upstream run and
live cross-backend comparison remain pending. This fixture adds no scope or
scheduler. The selected owner retains baseline, material-change, gap and quiet
delivery decisions. No production or remote execution is implied.
