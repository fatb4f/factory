# Longitudinal evidence index

The workbench contract in `contracts/personal/ivac/workbench/longitudinal.cue` is a read model for a private, immutable snapshot. It extends the annex corpus and accepts attributed observations from the timeline and review profile. A relationship is admitted by an explicit identifier. Text similarity is a retrieval hint only.

## Inputs and boundaries

1. Pin the original export by SHA-256. When replaying a corrected Gazette projection, retain a new export and its parent digest. Keep both outside Git. Verify the annex corpus against the Factory acquisition before joining.
2. Use one document wrapper per source or independently identified projection. Store raw bytes once by SHA-256 and key the pages, assessment sections or exact extracts beneath their document. Hash the actual element bytes too. Keep OCR, embedded text, attributed records and unreadable pages distinct. A record projection does not attest to original file availability. An extraction digest proves byte identity only. Use the existing source and timeline verifiers to establish page membership and citation offsets.
3. Record time, limits and source basis on each finding. Link activities by finding ID with observed performance, frequency, degree and support. Preserve unknowns. A scheduled contact links only to a schedule finding. Its attendance remains unknown. Document actual service separately.
4. Each question lists evidence, contrary findings, gaps and candidate targets. A target names an Annex I functional or aesthetic unit or an Annex II rating by its pinned start offset. Optional focus selects a specific block, passage start offset and zero-based marker within the same target. Each reference is scoped to the corpus version. Keep alternative readings explicit.
5. An ordered chain names individual transitions. CUE requires adjacent endpoints to match. The three transition types distinguish sequence, reported associations and hypotheses. Each includes a competing explanation and a test. Feedback can recur through different edges. No unrestricted transitive causal closure is permitted.

## Verification and use

Run the workbench type generator, its drift check and the longitudinal tests under the IVAC integration environment. From a caller with scripts on the Python path, pass the private transport, baseline bytes and a caller-bound dictionary of digest to bytes to `ivac_longitudinal.project`. The adapter requires a Pydantic round trip, a verified corpus, matching blob hashes and full CUE validation before export. Never resolve paths supplied by the input. An empty map represents no indexed members.

The catalog includes all units, ratings, source blocks, passages and markers. In the computed paths, follow byDocument through element, finding and question to the target and evidence role. Start at byAnnex to reverse that walk and resolve IDs through byFinding. The byMark map isolates explicitly targeted markers. The byBlock and referringBlocks maps preserve textual references independently of clinical links. A shared title or source block does not prove applicability to a person. Count unmatched catalog members and unlinked source elements separately. Do not count a copied document or a repeated task as independent evidence.

A missing edge is a review gap. No view establishes a diagnosis, medical causation, lasting impairment, eligibility, assessment percentage or award. Restrict all case projections and derived outputs to their authorized audience.
