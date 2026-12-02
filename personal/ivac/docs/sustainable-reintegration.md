# Sustainable reintegration in the review matrix

The report-first matrix admits an optional `reintegration` object on an
`additional-hypothesis` row. It is a cross-domain review dimension, not a
new statutory unit, clinical finding, rating, or basis for entitlement. A
historical report entry cannot carry it.

Use the education, occupation and social gaps to distinguish capacity to
start from the reliability, duration, conditions and assistance needed to
continue. Mark other gaps where relevant, including adaptive function,
emotional regulation, autonomy, reported alternatives, physical recovery
and substance use. Missing information does not mean no capacity or no
impairment. Causation, permanence and legal applicability stay unresolved.

Use separate links for the claimant's account, treating evidence, internal
opinion and formal decision. A claimant's perception of limited options
is evidence of the reported perception, not a finding about available
options. Use contrary links for improvement and conditional or preserved
capacity. Cite records in source order and retain the original dates,
anchors and source origins at those records. Multiple statements from
one report do not independently corroborate each other.

`scripts/ivac_sequela_matrix.py` validates complete inputs with
`#ReportReviewMatrix` before using the generated transport and the existing
analytics IR projection. The caller must verify the underlying private
records and resolve the allowed roles for the case, snapshot and viewer.
The projected row retains link facets, stance and roles. It must not be
combined with existing statutory units for scoring. Keep historical
snapshots unchanged and add any case supplement only in the private
snapshot, outside Git.
