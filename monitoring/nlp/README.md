# Custom NLP Signal & Engineering Monitoring Stack (`monitoring/nlp/`)

Local-first, CUE-validated four-stage pipeline turning government/policy, financial/business, and engineering/industrial streams into structured intelligence (`monitoring/results/nlp-pipeline/`) and gated `poc-candidate` hypotheses (`projects/engineering-pocs/candidates/`).

## 15-Leaf Activation Audit (`sources.cue`)

Rather than automating all 15 catalog leaves at once, `sources.cue` binds every leaf in `monitoring.cue` via CUE (`#CatalogBoundActivation`) to an explicit activation wave:

| Wave | Leaves | Purpose |
| --- | --- | --- |
| **Wave 1 (Active NLP Core — 6 leaves)** | `industrial-signals`, `industrial-constraints`, `engineering-signals`, `canada-clean-energy`, `canada-climate-readiness`, `financial-signals` | Highest-signal government funding, industrial bottlenecks, engineering mechanisms, clean energy, climate readiness, and capital-allocation tracking. (`financial-signals` stays `research-only` in `registry.cue` and emits a material coverage gap until its initial issuer universe is admitted.) |
| **Wave 2 (Local Maker & OSS — 2 leaves)** | `montreal-maker-resources`, `oss-landscapes` | Downstream local bench/repurposing execution context (FOULAB, LESPACEMAKER, Benny Fab, Repair Café Montréal) and 13-scope OSS compatibility monitoring. |
| **Deferred (Dedicated Authorities — 7 leaves)** | `security-standards`, `global-cyber-incidents`, `canadian-surveillance`, `ctrl-upstreams`, `epistemic-plant`, `biochemical-wearables`, `uqam-catalog` | Keep their existing dedicated defensive watch and research contracts without bloating the Wave 1 refactor. |

## Four-Stage Architecture

1. **Contract-Driven Ingestion (`ingest.py` ← `sources.cue` / `profile.cue`)**
   - Ingests fixture bundles, retained `world/*/runs/<run-id>/` manifests, RSS/Atom feeds, and proactive grant CSVs.
   - Normalizes raw items with provenance (`sourceURL`, `publishedAt`, `capturedAt`, `sourceDomainID`, `rawSHA256`, `admissionRole`) and explicit `#IngestionAttempt` + `#CoverageGapReport` records.
2. **Custom NLP Extraction & Triage (`dedup.py` → `classify.py` → `extract.py`)**
   - **Deduplication & Clustering:** Collapses exact hashes, canonicalized URLs, and syndicated press releases (EN/FR accent folding, dateline stripping, weighted title/body/bigram/numeric-anchor Jaccard clustering) while preserving primary-record precedence over `discovery-only` wires.
   - **Domain Classification & Tagging:** Routes canonical clusters to monitoring leaves and priority themes (`ai`, `climate-readiness`, `clean-energy`, `electronics-repurposing`, `r-and-d`, `grid-power`, `advanced-packaging`, `critical-minerals`).
   - **Structured Extraction:** Extracts `entities`, `funding_or_capital_signal` (`priorityWeightOnly: true`), `engineering_mechanism` (non-discovery sources only), `reality_constraints`, `choke_points`, and verbatim character-offset `evidence_spans`.
3. **Fail-Closed CUE Validation (`validate.py` & `monitoring/results/`)**
   - Validates ingestion batches and extraction bundles against `contracts/architecture/nlp-monitoring.cue` and verifies every `evidence_span` verbatim against exact source offsets.
   - Projects deterministic run-addressed JSON, Markdown, and SHA-256 `index.json` under `monitoring/results/nlp-pipeline/`.
4. **Gated Handoff (`handoff.py` → `projects/engineering-pocs/`)**
   - Validates handoff bundles against `contracts/projects/engineering-pocs/handoff.cue`.
   - Enforces that funding raises priority weight only and never substitutes for an admitted engineering mechanism plus explicit industrial problem evidence.
   - Outputs enter strictly as `poc-candidate` hypotheses (`pocState: "proposed"`), annotated with material coverage gaps. Promotion to `prototype-ready` remains gated on `#PrototypeReadyPromotionGate` (proposition, bounded test, expected learning, falsifiers, reviewer decision, and zero rationale-invalidating gaps — reusable as future Quebec student-grant / SR&ED evidence if a pilot is selected).

## Quickstart

```bash
# 1. Validate CUE contracts and uv packaging profile
cue vet -c ./monitoring/nlp
python3 python-stack/project_to_toml.py check monitoring/nlp

# 2. Run the end-to-end vertical slice (stdout preview)
python3 -m monitoring.nlp.pipeline --fixture monitoring/nlp/fixtures/vertical_slice_quebec_grid_power.json

# 3. Run directly against committed November 27 world manifests
python3 -m monitoring.nlp.pipeline --world-run 20261127T153805Z

# 4. Run full deterministic and adversarial tests
python3 -m unittest -v monitoring.tests.test_nlp_pipeline
```
