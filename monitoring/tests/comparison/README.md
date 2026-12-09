# Monitoring comparison, 9 December 2026

[Decision #389](https://github.com/fatb4f/factory/issues/389) at [9be8370](https://github.com/fatb4f/factory/tree/9be8370b9f1db2ef2f55b61dbeb2b643868d1300). Retain the local stack. Require an independently authorized BigQuery replay before declaring portability. No production bindings, dependency changes or scheduled runs are part of the experiment.

## Reproduction

The commands below exercise the current lock. The retained measurements use
the original environment recorded below.

From a full Linux checkout with CUE 0.18.0 and Python 3.15.3, use the existing defensive environment. The historical checkout supplies the inputs. Run the test from a revision containing this directory.

```sh
uv sync --locked --project monitoring/defensive --python 3.15.3
. monitoring/defensive/.venv/bin/activate
export PYTHONPATH=.:scripts PYTHONDONTWRITEBYTECODE=1 TZ=UTC
python monitoring/tests/comparison/replay.py
python scripts/test_landscape_baselines.py
python monitoring/tests/check_landscapes.py
python -m unittest monitoring.defensive.test_interop
bash scripts/validate-ibis-introspection.sh
```

## Evidence trail

| Step | Authority and code | Finding |
| --- | --- | --- |
| Intake | [landscapeSchedule](../../../landscape-schedule.cue), [registry](../../../registry.cue), [#Schedule and #Result](../../../contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue) | Observed registration and Monday task for docs-as-code. [Sampler main](../../../scripts/landscape_source_sample.py) groups identical URLs. Each scope retains registration and observations. |
| Admission | [evidence](../../../oss-landscapes/upstream-monitor/runs/20261209T182254Z/evidence.json), [verify, publications and advance](../../../scripts/landscape_baselines.py), [comparison](../../../contracts/state/comparison.cue) | Actual committed Git blobs, history and historical CUE checked. Nine complete scopes of 13, four gaps. Docs-as-code has 9/9 required source-channel pairs across 3 sources. Coverage here measures the bounded sample only. |
| Intent | [#AnalyticalRequest and #RelationalPlan](../../../contracts/state/analytics-ir.cue), [lower_relational_plan and project_analytics_model](../../../runtime/ibis_adapter.py), [introspection](../../../contracts/state/introspection.cue) | [Replay](replay.py) constructs and CUE-checks a test plan downstream of verification. Input identities bind row digests, run, evidence digest, authority revision and replica count. No deployed generic OSS plan inferred. [Fixture validation](../../../scripts/validate-ibis-introspection.sh) passed. |
| Materialization | [storage](../../../contracts/state/storage.cue), [Observation, validated, snapshot and compare](../../defensive/observations.py), [interop](../../defensive/test_interop.py) | Existing defensive path uses Pydantic, Parquet and direct Ibis/DuckDB aggregates. Five tests passed. The comparison separately uses explicit Python rows, Arrow buffers, DuckDB tables, lazy expressions and Arrow result materialization. No zero-copy claim. |
| Delivery | [#ProjectionResult](../../../contracts/state/workbook.cue), [Workbook](../../../runtime/workbook.py), [filter_projection and render_table](../../../runtime/marimo_adapter.py) | Test-built projection vetted before and after JSON parameter replay. Empty, singleton and reordered selections preserved IDs, values, snapshot, subject and provenance against the independent row oracle (3/3). Render sorts IDs. No interactive session or equivalent hosted publication established. |
| Boundaries | [#RunFields](../../results/contract.cue), [generate](../../results/generate_types.py), [models](../../results/models.py), [publish](../../results/storage.py) | Normalized transport uses CUE JSON Schema to TypedDict after admission. It does not generate the OSS research snapshot or the defensive Pydantic model. Native seals, normalized indexes, dispatcher ledgers and presentation remain separate. |

## Measurements

[Raw repetitions and identities](measurements.jsonl). Linux x86-64 AMD EPYC 9V74, Python 3.12.16, Ibis 11.0.0, DuckDB 1.5.6 single thread, PyArrow 26.0.0. One fresh process per size, one warm-up then five timed calls to to_pyarrow including compilation, execution and transfer. Excludes setup, acquisition and sealing. Peak process RSS includes all setup and test fixtures. Min–max describes within-run spread. No latency SLA or cross-host inference.

| Rows | Arrow input bytes incl. dimension | Median ms | Range ms | Peak KiB | Rows per source / non-null versions |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 9 | 755 | 3.609 | 3.005–3.651 | 196108 | 3 / 1 |
| 9000 | 608271 | 3.563 | 3.290–4.490 | 205184 | 3000 / 1000 |
| 225000 | 15203271 | 9.338 | 8.987–10.092 | 292008 | 75000 / 25000 |

Larger sizes repeat the retained scope 1000 and 25000 times with distinct replica keys. No new observations. Grain moves from replica/source/channel to registered source after a many-to-one URL inner join. All 15 timed outputs matched three ordered rows, ordinal/samples/versions signed int64, ascending ordinal 0–2, exact integer equality, nulls excluded only from version count. Arrow/Parquet preserved decimal(18,4), null and empty lists, nested structs and Toronto microseconds with schema metadata. DuckDB retained instants but returned UTC, losing the original zone label. Keep zone separately when significant.

[BigQuery](https://ibis-project.org/backends/bigquery) had no authorized project or connection. Zero remote runs, parity denominator zero, billed bytes and cost unknown. Logical Arrow bytes are not scan bytes. Repeat the same plan and inputs with approved project, region, job cap and readback, recording job statistics and each output type and digest. Reject any lost multiplicity, mismatched null count, changed instant or ordering. No floating-point measure or document extraction here, so tolerance and extraction fidelity are inapplicable.

## Failure and recovery evidence

- [Landscape cases](../../tests/check_landscapes.py) passed 23 positive and 68 adversarial checks. [Three history tests](../../../scripts/test_landscape_baselines.py) covered bad lineage, rollback, orphans and restored tampering. In the replay Arrow rejected one incompatible schema out of one. Ibis rejected one invented join field and the expression compiler rejected one AI-labelled unsafe metric. CUE structure alone accepted both plans. Require field and metric review even for executable expressions.
- Two fixture scopes requesting the same three URLs produced three sampler calls per invocation, six over a retry. This proves within-run reuse only. The history fixture kept the successful pointer through a gap. The [weekly procedure](../../../oss-landscapes/.agents/AGENTS.md) makes first baselines, material changes and gaps reportable. A four-step policy simulation suppressed only unchanged and retained all four outcomes. No hosted delivery measured.
- Injected timeout fixture recovered 1/1 permitted exact cache by local query. Missing, byte-stale and denied inputs produced 3/3 explicit gaps. This evaluates a policy, without exercising a remote service or deployed failover.

## Compatibility and decision

Primary documentation inspected 2026-12-09. Versions below identify evaluated material. Loss assessments are design judgments, with no external converter conformance claim.

| Capability | Functional evidence or risk | Fit | Decision |
| --- | --- | --- | --- |
| [Python stack](../../../python-stack/contract.cue), Ibis, DuckDB, Arrow | Measured local semantics above. Inspection and execution remain separate. | native | Retain owners. Reference acquisition, IR, storage and presentation by path in evaluations. No new shared role or global lock needed. |
| [dlt](https://dlthub.com/docs/general-usage/incremental/cursor), [fsspec](https://filesystem-spec.readthedocs.io/) | Cursor overlap and filesystem access could help distributed acquisition. No direct use found in reviewed Monitoring, OSS or sampler paths. Neither proves completeness, retry idempotence or atomic publication. | adapter | Defer pending remote need. Quarantine inferred drift before admission. |
| [ODCS 3.2.0](https://github.com/bitol-io/open-data-contract-standard/releases/tag/v3.2.0), [ODPS 1.0.0](https://github.com/bitol-io/open-data-product-standard) | Released schema/product descriptions can expose fields, ownership and ports. CUE constraints, sealed chain and admission decisions need links back. | bridge | Evaluate one-way descriptions only. |
| [Apache Ossie](https://github.com/apache/ossie/blob/main/docs/index.md), [OORS 0.8](https://bitol.io/oors/) | Unreleased 0.3.0.dev0 semantic work and pre-1.0 check results respectively. Metrics and outcomes may travel. Ordered operations, digest-bound scope and gap lineage need explicit preservation. | bridge | Monitor until versioned round trips exist. |
| [Docling](https://docling-project.github.io/docling-graph/fundamentals/graph-management/provenance/) | Page and layout grounding only matters for document extraction. | adapter | Defer for JSON. |
| [DuckDB-Wasm](https://duckdb.org/docs/stable/clients/wasm/overview), [Mosaic](https://idl.uw.edu/mosaic/), [Perspective](https://github.com/perspective-dev/perspective) | Browser queries, linked views and streaming grids each add a data transfer boundary. | bridge | Defer. No browser trial. Require pre-transfer authorization, a memory budget and server fallback. No demonstrated BI service or table infrastructure need. |

Local research is demonstrated. Embedded memory suitability, production reliability, remote pricing and AI-generated semantic correctness remain unknown.

[Taxonomy #152](https://github.com/fatb4f/factory/issues/152) and upstream references in [ctrl](../../../contracts/workers/upstream-monitor/profiles_ctrl/contract.cue) do not enroll a scope. Reconciled data-stack, OSS data analytics, Ibis, Arrow, DuckDB and dlt against the [13 registrations](../../oss-landscapes/schedule.json). No equivalent folder, request, source set, schedule entry or receipt. Enrollment pending because #389 excludes registration changes. Reuse the existing weekly task if separately admitted. No data-stack activation, baseline or latest run verified. The December 9 manual baseline covers other scopes.
