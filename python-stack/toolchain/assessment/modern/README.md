# Full modernization assessment · 2026-12-05

**Promotion decision — hold.** Factory main at `1682dfdcfb002b390dd56ce5a0559ed25560af0c` can install the same hashed common environment on CPython 3.12.13 and 3.15.2. Five of seven full-candidate checks failed. The three historical consumer suites passed on the existing baseline. Its four isolation receipts remain available in the [original matrix](../matrix.json).

## Measurements

All four rows used uv 0.13.13, x86-64 GNU/Linux and pdftotext 24.02.0. Each ran seven checks. Time sums elapsed check durations, including preparation. Memory is the largest child high-water mark reported by wait4. Different early failures and cache state affect both measurements. See the [per-check durations, peak RSS and evidence digests](matrix.json).

| Profile | CPython | CUE | Passed checks | Time (s) | Peak (KiB) |
| --- | --- | --- | --- | ---: | ---: |
| Dependencies | 3.12.13 | 0.16.1 | Prepare, contracts, native binding, Ibis introspection (4/7) | 106.48 | 273,780 |
| Python + dependencies | 3.15.2 | 0.16.1 | Prepare, Ibis introspection (2/7) | 34.17 | 311,380 |
| CUE + dependencies | 3.12.13 | 0.18.0 | Prepare, native binding, Ibis introspection (3/7) | 25.49 | 272,992 |
| Full | 3.15.2 | 0.18.0 | Prepare, Ibis introspection (2/7) | 26.17 | 305,084 |

## Dependencies and retained constraints

The [CPython 3.15 graph](graph.json) and [3.12 graph](graph-3.12.json) list direct roots, consuming projects, active transitive requirements, upstream stable observations and historical versions per consumer. The [common lock](common.lock) covers all 59 selected packages, with 56 at their latest stable version at the cutoff. Three names had multiple versions across the baseline environments. All 59 have one version in the candidate. The [historical locks](replay/) preserve IVAC and Spaces and include a reconstruction of Observatory's CI requirements at the same cutoff.

| Dependency | Historical → candidate | Result |
| --- | --- | --- |
| DuckDB, Ibis, PyArrow | 1.5.6 → 2.0.1, 11 (IVAC) / 12 (Observatory) → 12, 26.0.0 → 26.0.1 | Binary installation succeeds on both interpreters. Creating a DuckDB table from Arrow through Ibis produces invalid SQL under both. |
| datamodel-code-generator, Pydantic | 0.35.0 → 0.108.0, 2.14.0 / 2.14.4 → 2.14.4 | The new generator runs on 3.15. The committed consumer projections fail reproducibility checks. |
| Hypothesis | 6.151.9 → 6.170.29 | Resolves in the common environment. IVAC integration still fails. |
| isort | 6.1.0 → 8.0.1 | Generator 0.108.0 requires isort <9. Forcing upstream 9.0.2 selected generator 0.0.6 in a separate solver trial. |
| OpenTelemetry SDK and API | Proposed → 1.0.0 | Latest stable 1.46.1 requires the 0.67b1 semantic conventions distribution. Strict stable-only transitive resolution backtracks. A scoped prerelease exception requires owner review. |

Consumer constraints and replay exceptions are recorded in [CUE](../../exceptions.cue). Historical pins are justified for reproducing the comparison. An owner must qualify their replacement before changing active inputs. [Native and CI observations](platform.json) include five actions' historical and candidate transitive npm locks by immutable revision, artifact digest and dependency count. The Ubuntu runner release supplies its complete SBOM, whose downloaded ZIP matched the recorded SHA-256. The live runner's installed Debian package graph is collected per hosted job. Systemd, s6, s6-rc, Collector, Weaver and the Java rendering stack have release observations only. An installed Compute-native dependency closure requires the admitted target and its deployment profile under #326.

## Migration trials

- **Native binding.** In a disposable checkout, updated the target from CPython 3.12 to 3.15, took the three declared stubs from typeshed revision `c6c88177512a73cd223ab79a531aac83f8dfa76f`, recorded their content hashes, and regenerated API facts and the native Python projection. All nine native-binding tests passed on 3.15.2. Updating only the facts failed. The complete trial diff hashed to `f82a380baea2141b8d19d0dda4484e827d0b55276491beb8c648185594b1d780`. [Typeshed source](https://github.com/python/typeshed/tree/c6c88177512a73cd223ab79a531aac83f8dfa76f)
- **Generated artifacts.** Regenerating IVAC and Spaces changed six files, including JSON Schema references, projected model names, class deduplication and comments. Spaces then passed 13/13 tests. Three of seven IVAC legal-unit tests errored after regeneration. The standalone Arrow → Ibis → DuckDB check reproduces the missing identifier in `DROP VIEW IF EXISTS`. Consumer owners must review the API and schema changes plus the query failure. [Executable regression](../../check_analytics.py)
- **CUE diagnostics.** Both versions accepted the valid upstream-monitor fixture and rejected removal of `items.retail.offers.CA`. The rejection location changed from `items.retail.offers.CA` to `offerRefs` in v0.18.0. The fixture's diagnostic assertion fails on the new version. This classifies one mutation. The remaining fixtures still need the owning suite's review.
- **Poppler.** Testing with 26.11.0 changed the Gazette extraction checksum. The four comparable receipts above used 24.02.0. The observed upstream 26.12.0 requires its own fixture comparison.

## Reproduce or review

From the repository root, use a fresh private directory and the frozen archive identities. Bootstrap uv from the hashed Linux wheel using a disposable environment. The archive downloader requires a bootstrap CUE executable on PATH.

```sh
tools=python-stack/toolchain
run=$(mktemp -d)
python3 -m venv "$run/bootstrap"
"$run/bootstrap/bin/pip" install --require-hashes --no-deps -r "$tools/assessment/modern/bootstrap-uv.txt"
export PATH="$run/bootstrap/bin:$PATH"
cp "$tools/assessment/discovery.json" "$run/discovery.json"
python3 "$tools/prepare.py" "$run/discovery.json" "$run/archives"
for cell in dependencies modernPython modernCue full; do
    python3 "$tools/modernize.py" "$cell" 1682dfdcfb002b390dd56ce5a0559ed25560af0c \
        "$run/discovery.json" "$run/archives" "$run/$cell" || echo "$cell requires review"
done
"$run/full/env/bin/python" "$tools/dependency_graph.py" "$run/full" "$tools/assessment/modern/replay" \
    "$run/discovery.json" "$run/graph.json" --observatory-lock "$tools/assessment/modern/replay/observatory.lock"
```

For replay, install the retained common lock with `uv pip sync --require-hashes --only-binary :all:` against its declared interpreter. A new discovery snapshot starts a new qualification attempt.

The hosted workflow captures candidate failures as evidence. A green evidence job means that its artifacts were collected. To project a selection, reviewers verify the Actions job and attempt, resolved action SHAs, image and installed package inventory. Assemble the four cell directories, the full job's inventory and package file, digest-bound previous selection and manifest, and the five owners' independent acceptance records. Run `modern_project.py <matrix-directory> <trusted-review.json>`. The adapter checks the full candidate outcomes, input and log digests, runner and consumer acceptance, and emits a projection with the previous manifest digest for rollback. Authority to approve or activate belongs to the consumer.
