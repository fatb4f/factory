# Offline reconciliation telemetry

[The CUE fragment](contracts/modules/telemetry.cue) derives capabilities from the admin contract
and dispositions from the maintenance rules constrained by
`state.#CapabilityDisposition`. The counter
`factory.admin.reconciliation.comparisons` counts each observed pair once per
input row. Three capabilities and four dispositions bound each report to 12
series. Empty input produces no points. A missing observation retains the
`missing-evidence` disposition.

`#AdminMetricProjection` computes the expected points from the supplied labels.
The Python adapter can count without starting CUE or an OpenTelemetry SDK.
The tests compare both implementations and reject a fabricated all-agree
report. Neither implementation proves that the supplied observations are
authentic. Use independent evidence and replay to establish the verdict.

## Local checks

Run from the repository root with CUE 0.18.0 and Python 3.12 or later.
The export creates a new directory and refuses to overwrite an existing one.

```sh
cue vet -c ./admin/contracts ./admin/contracts/modules
python3 -B -m unittest discover -s admin/tests -p test_telemetry.py -v
out="$(mktemp -d)"
python3 -B admin/scripts/telemetry.py export "$out/model"
```

For the optional independent registry check, supply the local Linux x86-64
[Weaver release archive](https://github.com/open-telemetry/weaver/releases/tag/v0.29.0).
The checker verifies its SHA-256 against the
[shared pin](../contracts/state/reconciliation-telemetry/profile.cue) before
running its binary. It regenerates a clean temporary registry, sets an explicit
empty Weaver configuration and runs `weaver registry check --future` against
the local model. The model has no registry dependencies. Neither command
downloads the archive or contacts a collector.

```sh
cue export ./admin/contracts -e contract.observability.inputs.weaver
python3 -B admin/scripts/telemetry.py check /path/to/weaver-x86_64-unknown-linux-gnu.tar.xz
```

The check covers the custom registry only. It does not exercise live OTLP
traffic, SDK export or GenAI integration. The optional
`#AdminInferenceMetadata` definition describes a narrow subset of
[GenAI v0.1.0](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0)
with [core v1.45.0](https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.45.0).
It permits an observed chat operation, an allowlisted provider and optional
token counts. Routine reconciliation emits no inference record. The closed
shapes exclude prompts, answers, identifiers, file paths and evidence digests.
