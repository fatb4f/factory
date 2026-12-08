package ivac

// Source candidates only. A text block may contain several criteria, or
// continue another block. Never infer row alignment from PDF reading order.
#AnnexMark: close({
	percentageText?:  string & =~"^[0-9]+([.][0-9]+)?$"
	severityNumber?:  int & >=0 & <=8
	layoutAmbiguous?: bool
	titleTargets?: [#ID, ...#ID]
	kind:     "severity" | "percentage" | "alternative" | "evaluation-rules" | "exception" | "reference" | "threshold"
	citation: #CitationTransport
})
#AnnexPassage: close({
	citation: #CitationTransport
	marks: [...#AnnexMark]
})
#InjuryRating: close({
	citation: #CitationTransport
	score:    int & >=1 & <=6
})
#AnnexBlock: close({
	id:    #ID
	annex: "I" | "II"
	owners: [...#ID]
	passages: [#AnnexPassage, ...#AnnexPassage]
	ratings: [...#InjuryRating]
})
#AnnexCorpus: close({
	format:        "ivac.annex-corpus/v1"
	sourceVersion: "gazette-2021-39"
	textDigest:    #ID
	semantics:     "pending-review"
	applicability: "unresolved"
	units: [#ScheduleLeaf, ...#ScheduleLeaf]
	blocks: [#AnnexBlock, ...#AnnexBlock]
})
annexTransport: #AnnexCorpus

// The adapter additionally replays source extraction for exact equality.
#PinnedAnnexCorpus: #AnnexCorpus & {
	units:      _
	blocks:     _
	textDigest: _
	if textDigest != "" {
		_units:  len(units) & 48
		_blocks: len(blocks) & 67
		_ratings: len([for b in blocks for r in b.ratings {r}]) & 319
		_check: [for b in blocks {
			if b.annex == "I" {_noScores: len(b.ratings) & 0}
		}]
	}
}
