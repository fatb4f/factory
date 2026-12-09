# Shared defensive observations

The Monday OSS procedure reads its candidate and both daily Cyber streams
through [watch.py](watch.py). It delegates schedule acquisition to the
[registration adapter](../../scripts/landscape_registration.py) and seal
verification to the same [daily bundle reader](../../projects/cyber-incidents/upstream-monitor/ttp.py)
as the independent Monday TTP review. Both use the [Cyber publisher](../../projects/cyber-incidents/upstream-monitor/publish.py).
The [contract](contract.cue) constrains the shared metadata rows. Domain
admission, publication, baselines and notification stay with the owning tasks.

Run from a pinned Factory checkout with CUE 0.16.1. The default
[weekly command](../security-standards/README.md) requires only Pydantic.
For the full stack use Python 3.12 and the adapter's pinned requirements.

```sh
uv run --no-project --python 3.12 --with-requirements monitoring/defensive/requirements.txt \
  xonsh --no-rc -D SHELL_TYPE=none monitoring/defensive/weekly.xsh /path/to/oss-evidence.json
```

The Xonsh entrypoint emits only observation counts by category to the local
OpenTelemetry API. It installs no exporter. Additional inputs are opt-in.

- `--taxii` reads the fixed public MITRE TAXII 2.1 collection directory once.
  No credentials, redirects, object retrieval, discovery of other hosts or writes.
  An unreadable, oversized or paginated index fails the requested projection.
- Repeat `--reference ACQUISITION CAPTURE_ID PAYLOAD` for reviewed public
  reference files. Supply a gap-free Cyber `#Acquisition` JSON record, capture
  key and exact local bytes. Verify public release and licensing before use.
  A matching digest verifies bytes only. The adapter accepts unmarked STIX 2.1
  reports and published all-community MISP event metadata without attributes.
  It projects MISP to STIX with PyMISP and misp-stix and keeps a digest of the
  report ID. No object dereferencing, indicator export or identity resolution.
- `--snapshot-dir DIRECTORY` writes one new Parquet snapshot outside Git. Use an
  existing directory. Reusing a run ID fails. Preserve the accompanying report
  for coverage gaps, authority and source lineage. A snapshot contains observed
  rows only. A missing row says nothing about activity or successful acquisition.

Compare explicit local snapshots with the same environment.

```sh
uv run --no-project --python 3.12 --with-requirements monitoring/defensive/requirements.txt \
  python -m monitoring.defensive.observations /path/to/first.parquet /path/to/second.parquet
```

Ibis groups observations by Toronto week, scope and type, counting distinct
source/channel revisions. It counts identical report IDs across MISP and
STIX. An identifier match establishes neither independent corroboration nor
applicability to an incident. Cyber citation revisions are hashed in storage.
Public release and report versions retain their source labels.

## Offline checks

```sh
uv run --no-project --python 3.12 --with-requirements monitoring/defensive/requirements.txt \
  python -m monitoring.defensive.test_interop
weaver registry check -r monitoring/defensive/telemetry
```

The telemetry registry was checked with Weaver 0.29.0. The interoperability
suite uses synthetic references, a simulated TAXII transport and temporary
snapshots. It never requests a hosted run.

The release count requires a source-reported version. A checked releases channel
without a version contributes a `release-channel-check` row. Its optional
revision identifies the source head observed during acquisition.
