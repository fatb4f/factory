# Monitoring NLP pipeline procedure

Read root `AGENTS.md`, `monitoring/AGENTS.md`, `contracts/architecture/nlp-monitoring.cue`,
`contracts/projects/engineering-pocs/handoff.cue`, and `projects/engineering-pocs/.agents/AGENTS.md` first.

## Authority boundaries

- Normative stage schemas live in `contracts/architecture/nlp-monitoring.cue` (ingestion, extraction, coverage gaps) and `contracts/projects/engineering-pocs/handoff.cue` (gated `poc-candidate` entry and `prototype-ready` promotion gate).
- `monitoring/nlp/sources.cue` binds all 15 catalog leaves in `monitoring.cue` to explicit activation waves (`wave-1`, `wave-2`, `deferred`) and declares all admitted ingestion sources.
- Funding/capital signals are locked to `priorityWeightOnly: true` and never substitute for an admitted engineering mechanism and explicit industrial problem evidence.
- Pipeline outputs enter `projects/engineering-pocs/candidates/` strictly as `poc-candidate` hypotheses in state `proposed`, annotated with material coverage gaps. Promotion to `prototype-ready` requires a separate explicit `#PrototypeReadyPromotionGate` review.

## Local validation and reproduction

From the repository root, with CUE 0.16.1+, uv, and Python 3.12+:

```bash
cue vet -c ./monitoring/nlp
python3 python-stack/project_to_toml.py check monitoring/nlp
(
  cd monitoring/nlp
  export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
  uv lock --check --offline --no-python-downloads
  uv sync --locked --offline --no-python-downloads
)
python3 -m monitoring.nlp.pipeline --fixture monitoring/nlp/fixtures/vertical_slice_quebec_grid_power.json
python3 -m monitoring.nlp.pipeline --world-run 20261127T153805Z
python3 -m unittest -v monitoring.tests.test_nlp_pipeline
```

To publish a deterministic run into `monitoring/results/nlp-pipeline/` and `projects/engineering-pocs/candidates/`, pass `--publish`.
