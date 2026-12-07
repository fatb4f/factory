# Monday TTP review

Run `projects.cyber-incidents.ttp-review` once for the previous complete Monday
through Sunday in America/Toronto. Read the selected Cyber profile including
`#WeeklyReview` and `weeklySources`. This is an evidence review of both streams.
Do not run daily acquisition, rewrite a sealed run, or alter its pointer.

1. From the repository root run `python3 projects/cyber-incidents/upstream-monitor/ttp.py collect YYYY-MM-DD`
   with the Monday ending the interval. The adapter verifies daily bundles and
   retrieves public MISP Galaxy and MITRE ATT&CK STIX 2.1 reference data. If
   network access is unavailable, supply local copies from the same repositories
   via `--repos DIR`. Preserve missing sources and missing publications as gaps.
   These catalogs share lineage. Never count a duplicate mapping as corroboration.
2. Review every in-window item and its exact primary passages. Record tactic,
   technique and a short description of the documented behavior only where
   supported. Link each assessment to its run, stream, item and zero-based fact
   index. Distinguish reported, disputed and documented use. A bill, power,
   procurement, catalog entry or similarity alone cannot show use or identify
   an actor. Leave unsupported items unmapped. Record contradictions, confidence
   rationale and open questions. Avoid personal data and procedural attack detail.
3. Resolve optional ATT&CK IDs against collected records. Add versioned NIST
   CSF or SP 800-53 references for defensive context where relevant. Use OASIS
   STIX 2.1 for object identity and TAXII 2.1 only for documented transport.
   Reference changes alone belong in standards monitoring. Never infer a local
   deployment, a control failure or attribution from these mappings.
4. Add assessments to the collected JSON and run `python3 projects/cyber-incidents/upstream-monitor/ttp.py check FILE`.
   Return a concise section per stream with dated citations, revisions, changes,
   counterevidence and gaps. Compare with the previous weekly task result.
   Report the first supported findings, changed assessments and new material gaps.
   Suppress repeat notices. Preserve the validated review as the task result.
   Use `reviewed`, `unchanged`, or `coverage_gap` with the Monday date for the
   dispatcher ledger. If verification fails, report a gap and withhold findings.
   The dispatcher owns the ledger. This task has no daily publication authority.
