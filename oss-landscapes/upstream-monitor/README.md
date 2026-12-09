# Native OSS monitoring history

Use `python3 scripts/landscape_baselines.py` in a full checkout to verify the
committed history and obtain the comparison run for each registered scope.
The latest native run can contain coverage gaps.

## December 9 defensive projection correction

The manual [source sample](runs/20261209T182254Z/evidence.json) covered 13
registered scopes and 43 distinct origins. Nine scopes have a first bounded
baseline. The remaining four require source or specialist assessment work
described in the [retained report](runs/20261209T182254Z/report.md).

The original weekly projection counted five release-channel checks as five
releases. Replaying the unchanged evidence with the corrected consumer gives
**three source-reported release labels and two versionless channel checks**.
MITRE reported `v20.1`, OSCAL reported `v1.2.3`, and ASVS reported the rolling
label `latest`. MISP and OASIS returned no published release label. The
default-branch revision identifies a checked source. The ASVS release label
alone does not identify a numbered standard edition.

The source evidence SHA-256 is
`010ba6fc653e8bc2b6465e1e850f08b188075b1641cde17e47bb430d0ce6790c`.
The sealed daily Cyber chain had zero publications in the November 30 through
December 7 comparison week (05:00 UTC boundaries). Both stream aggregates
therefore have no observed publications for this window. [Consumer correction](https://github.com/fatb4f/factory/pull/405)

Reproduce the correction from the pinned native authority in a disposable
full clone containing the consumer revision and point the command at the
original evidence in a separate checkout.

```sh
git checkout --detach 6703a21374a9ab44c55ada16ab77c5a4bd87593a
git restore --source=7fa8817 --worktree monitoring/defensive
uv run --no-project --python 3.15.3 \
  --with-requirements projects/cyber-incidents/upstream-monitor/requirements-weekly.txt \
  python projects/cyber-incidents/upstream-monitor/weekly.py "$EVIDENCE_PATH"
```

## Repeating the bounded acquisition

From the repository root, use CUE 0.18.0, Python 3.15.3 and the GitHub CLI.
The collector checks the CUE schedule against its registration folders,
queries each distinct public GitHub origin once per channel sample, and
records reachability and gaps for other hosts. It emits source metadata to
stdout. Review those samples under the weekly procedure before assigning a
scope disposition. Specialized training and PORTAL require additional evidence.

```sh
python3 scripts/landscape_source_sample.py > /tmp/oss-source-sample.json
```

The [offline presentation trial](https://github.com/fatb4f/factory/pull/362)
at `d7428f6` independently read this seal and produced 156 presentation
rows across the nine baselines and four gaps. Its material comparison and
Spaces presentation are downstream of native publication. The shared
selector verifies the original manifest-creation tree, later pointer
transitions and any explicit publication revision.
