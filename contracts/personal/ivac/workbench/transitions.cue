package ivacworkbench

import ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"

// One independently attributed acquisition statement, never a clinical finding.
// Null is an explicitly unknown time. No fallback between clocks.
#TransitionReport: {
	id:            ivac.#ObservationID
	episodeID:     ivac.#EpisodeID
	kind:          "prescription" | "dispensing" | "administration" | "exposure" | "symptom" | "onset" | "functional-impact"
	source:        "recall" | "dispensing-record" | "clinician-document" | "prescription-record"
	attributedTo:  null | ivac.#ID
	anchorID:      null | ivac.#ID
	missingSource: null | (string & !="")
	eventTime: null | (ivac.#TemporalPosition & {precision: !="unknown"})
	reportTime: null | (ivac.#TemporalPosition & {precision: !="unknown"})
	description:  string & !=""
	quantity:     null | (string & !="")
	instructions: null | (string & !="")
	conflicts: [...ivac.#ObservationID]
	explanations: [...(string & !="")]
}

#TransitionSupplement: {
	format:         "ivac.transition-supplement/v1"
	previousDigest: ivac.#RegulatoryDigest
	snapshot: #CaseSnapshot & {stage: "supplement"}
	semanticAdmission: "none"
	reviewGaps: [string & !="", ...(string & !="")]
	anchors: [string]: #EvidenceTextAnchor
	reports: [#TransitionReport, ...#TransitionReport]
	if format != "" {
		_anchors: [for k, a in anchors {
			a & {id: k}
			_used: [for r in reports if r.anchorID == k {r}] & [_, ...]
		}]
		_checks: [for i, r in reports {
			_unique: [for j, s in reports if s.id == r.id {j}] & [i]
			if r.source == "dispensing-record" {r & {kind: "dispensing"}}
			if r.source == "prescription-record" {r & {kind: "prescription"}}
			if r.kind != "prescription" {r & {instructions: null}}
			if r.anchorID == null {r & {missingSource: string}}
			if r.anchorID != null {
				r & {missingSource: null}
				_anchor: [for k, a in anchors if k == r.anchorID {a}] & [_, ...]
			}
			_conflicts: [for ref in r.conflicts {
				_other: [for s in reports if s.id == ref {s & {id: !=r.id}}] & [_, ...]
			}]
		}]
	}
}

#TransitionRow: close({
	snapshotID:        ivac.#ID
	snapshotDigest:    ivac.#RegulatoryDigest
	position:          int & >=0
	reportID:          ivac.#ObservationID
	episodeID:         ivac.#EpisodeID
	semanticAdmission: "none"
	reportJSON:        string & !=""
})
transitionSchemas: {report: #TransitionReport, row: #TransitionRow}
