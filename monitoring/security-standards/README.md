# Security standards

The [Monday OSS monitor](../oss-landscapes/schedule.json) reviews these five
scopes once each. Their registration files own source URLs and request history.
This leaf groups those inputs for defensive review.

| Scope | Version to check |
| --- | --- |
| [MITRE](mitre/) | ATT&CK dataset |
| [NIST](nist/) | OSCAL model |
| [OWASP](owasp/) | ASVS edition |
| [OASIS Open](oasis-open/) | STIX JSON schemas |
| [MISP](misp/) | Format specifications |

Read public release, pending and advisory records only. Record a published
version in the release observation when available, the exact source revision
in `head_commit` when known, and evidence locators. Keep missing versions
unknown. Never infer deployment, exposure, attribution or applicability from
a release. Do not query installations, gather personal records or run probes.

## Monday aggregate

From the pinned repository root, use Python 3.15.3, CUE 0.18.0 and the
[Cyber environment](../../cyber-incidents/profile.cue).

```sh
uv run --locked --project cyber-incidents --python 3.15.3 python projects/cyber-incidents/upstream-monitor/weekly.py /path/to/oss-evidence.json
uv run --locked --project cyber-incidents --python 3.15.3 python projects/cyber-incidents/upstream-monitor/test_weekly.py
```

The first command reads the current candidate for the entire OSS task and
checks it against `#LandscapeRun`, the checked-out commit and the exported
schedule. It writes JSON to stdout only. Keep the candidate bytes identical
through sealing so the SHA-256 identifies the input. Each release observation
carries its own version, revision and evidence. A null version means unknown.
Compare by scope and source against the indicated successful baseline.

The Cyber section covers publication times in the preceding completed
America/Toronto week, Monday inclusive to Monday exclusive, expressed in UTC. Both streams retain their daily
watch. Verification walks its latest pointer and predecessor chain, reusing
the publisher's CUE, time, blob and stream-view checks. A broken chain stops
the projection. Each run ID and evidence blob resolves to the original
citations, selectors and revision history in the immutable watch bundle.

Counts distinguish stable items from updates, primary from attributed facts,
and source-qualified citation revisions. They measure published deltas only.
A lead is unconfirmed. Gaps apply to the shared run. No publications cannot
establish that either stream was checked or that nothing happened. Keep the
two streams separate. Do not infer that a standard applies to a particular
incident, entity or person. Never include names, item text or individual
Cyber citations in the aggregate.

The [shared defensive adapter](../defensive/README.md) owns the normalized
observation model for these scopes and both Cyber streams. Its optional
reference inputs, local analytical snapshots and telemetry reuse this command.
Keep optional acquisition and storage disabled unless explicitly selected.
