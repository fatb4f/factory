# Gazette 2021-39 annex source corpus

Use the pinned converter and dependencies in the regulatory integration suite.
Run from the repository root with private paths outside every checkout.

```sh
python scripts/generate_ivac_regulatory_types.py --check
python scripts/ivac_annex_corpus.py /tmp/annex-source.json
python scripts/ivac_annex_review_desk.py "$INPUT_SNAPSHOT" "$NEW_PRIVATE_SNAPSHOT"
python scripts/test_ivac_annex_corpus.py
```

The authority is `contracts/personal/ivac/annex_corpus.cue`. The adapter
verifies the acquisition, replays the existing schedule index and compares
the entire projection before CUE validation and citation checks.
Use `verified(record)` for source verification. Pydantic alone checks shape.
Use `model_dump(mode="json", exclude_unset=True)` to preserve absent fields.

The snapshot contains the generated `AnnexCorpus` payload in `annexCorpus`.
The two additional sections provide navigation in review-desk/1 readers.
Existing evidence and case dates stay unchanged. No hosted import is performed.
The input must contain the evidence profile and all 48 unit IDs. Use the original
export to regenerate. The adapter rejects a second enrichment.

Both annexes cover a continuous span of the pinned UTF-8 text. Offsets count
Unicode code points, end exclusive. Passage boundaries follow whitespace
and source pieces. A criterion can span passages and a passage can contain
several criteria. Preserve the original PDF for column and matrix verification.
Annexe I retains the existing shared section 13 and section 25 navigation.
Percentage strings retain decimal precision. Some percentages describe
thresholds or measurements. The severity scanner includes running text and
four suspicious layout matches. Three decimal severity mentions retain their
full citations and are flagged for review without an integer severity value. Reference and exception
keywords are discovery aids with possible false positives and omissions.

Annexe II shares two tables across VI/VII and VIII/IX. Its 319 scored rows
are counted once, excluding running headers. Each rating retains the complete
source row, including wrapped lines. Context and unscored redirects remain
in the surrounding passages. Explicit title references support navigation.
A score is never converted to a percentage by this adapter.

This is the original enactment. Later amendments, applicable versions,
criterion boundaries, alternative scope, exceptions and class-to-percentage
pairing require review before promotion to the regulatory compendium.
