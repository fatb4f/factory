package ivacworkbench

import (
	"list"
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
)

// The six evidence roles and the administrative record answer different questions.
// A source may be cited repeatedly. originID identifies copies of the same original.
#ReviewSourceRole: "lapvic-law" | "primary-assessment" | "supporting-archive" |
	"cnesst-apipp" | "scientific-literature" | "daily-support-literature" | "ivac-decision-record"

#ReviewSource: close({
	role:                #ReviewSourceRole
	kind:                string & !=""
	title:               string & !=""
	locator:             string & !=""
	date?:               string & !=""
	sha256?:             string & =~"^[0-9a-f]{64}$"
	originID?:           ivac.#ID
	availability?:       "available" | "index-only" | "unavailable"
	availabilityReason?: string & !=""
})

#ReviewObservation: close({
	sourceID:  ivac.#ID
	anchor:    string & !=""
	statement: string & !=""
	basis:     ivac.#AssertionBasis | "published-group-evidence" | "legal-text"
	// Optional links preserve the source inventory identity without promoting its statements.
	snapshotRecordIDs?: [...ivac.#ID]
	limits?:      string & !=""
	attribution?: string & !=""
	sourceDate?:  string & !=""
	// Period described by the source, separately from its authorship date.
	period: string & !=""
})

#ReviewClaimKind: "developmental-history" | "functional-impact" | "support-need" |
	"decision-reason" | "clinical-hypothesis" | "comparator" | "legal-criterion"

#ReviewClaim: close({
	kind:      #ReviewClaimKind
	statement: string & !=""
	supportIDs: [ivac.#ID, ...ivac.#ID]
	contraryIDs: [...ivac.#ID]
	gaps: [...(string & !="")]
})

// Endpoints are claims, and citations point separately to attributed observations.
#ReviewCausalEdge: close({
	from:            ivac.#ID
	to:              ivac.#ID
	polarity:        "increases" | "decreases" | "unknown"
	status:          "candidate"
	reviewQuestion?: string & !=""
	observableTest?: string & !=""
	observationIDs: [ivac.#ID, ...ivac.#ID]
	contraryIDs: [...ivac.#ID]
	alternatives: [string & !="", ...(string & !="")]
	gaps: [string & !="", ...(string & !="")]
})

#ReviewFeedbackLoop: close({
	edgeIDs: [ivac.#ID, ivac.#ID, ...ivac.#ID]
	challenge: string & !=""
})

// This structural transport supports native code generation. CUE additionally
// checks references, evidence roles and directed closure on complete instances.
#ReviewProfileTransport: close({
	apiVersion: "ivac.review-evidence-profile/v1"
	snapshot: close({
		label:            string & !=""
		sha256:           string & =~"^[0-9a-f]{64}$"
		repositoryCommit: string & =~"^[0-9a-f]{40}$"
	})
	sources: [string]:      #ReviewSource
	observations: [string]: #ReviewObservation
	claims: [string]:       #ReviewClaim
	edges: [string]:        #ReviewCausalEdge
	loops: [string]:        #ReviewFeedbackLoop
	gaps: [...(string & !="")]
	adjudication: "not-determined"
})

reviewEvidenceProfileTransport: #ReviewProfileTransport

#ReviewEvidenceProfile: {
	#ReviewProfileTransport
	snapshot:     _
	sources:      _
	observations: _
	claims:       _
	edges:        _
	loops:        _
	if snapshot.label != "" {
		let primaryKinds = ["final-psychological-report", "gp-final-report", "neuropsychological-report"]
		let requiredRoles = ["lapvic-law", "primary-assessment", "supporting-archive",
			"cnesst-apipp", "scientific-literature", "daily-support-literature", "ivac-decision-record"]
		let sourceKeys = [for id, _ in sources {id}]
		let observationKeys = [for id, _ in observations {id}]
		let claimKeys = [for id, _ in claims {id}]
		let edgeKeys = [for id, _ in edges {id}]
		let loopKeys = [for id, _ in loops {id}]
		_nonemptyKeys: [for keys in [sourceKeys, observationKeys, claimKeys, edgeKeys, loopKeys]
			for key in keys {key & ivac.#ID}]
		_roles: [for role in requiredRoles {
			_present: [for _, o in observations if sources[o.sourceID].role == role {o}] & [_, ...]
		}]
		_primary: [for k in primaryKinds {
			_present: [for _, o in observations
				let s = sources[o.sourceID]
				if s.role == "primary-assessment" && s.kind == k {o}] & [_, ...]
		}]
		_decisionRecords: [for k in ["internal-opinion", "formal-decision"] {
			_cited: [for _, c in claims if c.kind == "decision-reason"
				for id in c.supportIDs let s = sources[observations[id].sourceID]
				if s.role == "ivac-decision-record" && s.kind == k {id}] & [_, ...]
		}]
		_sources: [for id, s in sources {
			if s.availability != _|_ {
				if s.availability == "unavailable" {
					_reasonPresent: true & list.Contains([for field, _ in s {field}], "availabilityReason")
					_withoutObservation: [for _, o in observations if o.sourceID == id {o}] & []
				}
			}
			if s.role == "primary-assessment" {
				s & {kind: "final-psychological-report" | "gp-final-report" | "neuropsychological-report"}
			}
			if s.role == "ivac-decision-record" {
				s & {kind: "initial-filing" | "initial-acceptance" | "internal-opinion" | "formal-decision" | "review"}
			}
		}]
		_observations: [for _, o in observations {
			let src = sources[o.sourceID]
			_resolved: true & list.Contains(sourceKeys, o.sourceID)
			if src.role == "lapvic-law" || src.role == "cnesst-apipp" {o & {basis: "legal-text"}}
			if src.role == "scientific-literature" || src.role == "daily-support-literature" {
				o & {basis: "published-group-evidence"}
			}
			if src.role == "primary-assessment" || src.role == "supporting-archive" || src.role == "ivac-decision-record" {
				o & {basis: ivac.#AssertionBasis}
			}
		}]
		_claims: [for _, c in claims {
			_references: [for ids in [c.supportIDs, c.contraryIDs] for id in ids {
				true & list.Contains(observationKeys, id)
			}]
			if c.kind == "support-need" || c.kind == "functional-impact" || c.kind == "developmental-history" {
				_caseSource: [for id in c.supportIDs
					let s = sources[observations[id].sourceID]
					if s.role == "primary-assessment" || s.role == "supporting-archive" || s.role == "ivac-decision-record" {id}] & [_, ...]
			}
			if c.kind == "decision-reason" {
				_decision: [for id in c.supportIDs
					let s = sources[observations[id].sourceID]
					if s.role == "ivac-decision-record" && (s.kind == "internal-opinion" || s.kind == "formal-decision" || s.kind == "initial-acceptance" || s.kind == "review") {id}] & [_, ...]
			}
			if c.kind == "legal-criterion" {
				_law: [for id in c.supportIDs let s = sources[observations[id].sourceID]
					if s.role == "lapvic-law" && list.Contains(["act", "regulation", "gazette"], s.kind) {id}] & [_, ...]
			}
			if c.kind == "comparator" {
				_apipp: [for id in c.supportIDs if sources[observations[id].sourceID].role == "cnesst-apipp" {id}] & [_, ...]
			}
		}]
		_edges: [for _, e in edges {
			e & {to: !=e.from}
			_endpoints: [for id in [e.from, e.to] {
				_exists:   true & list.Contains(claimKeys, id)
				_caseKind: claims[id].kind & ("developmental-history" | "functional-impact" | "support-need" | "clinical-hypothesis")
			}]
			_references: [for ids in [e.observationIDs, e.contraryIDs] for id in ids {
				true & list.Contains(observationKeys, id)
			}]
			_caseEvidence: [for id in e.observationIDs let s = sources[observations[id].sourceID]
				if s.role == "primary-assessment" || s.role == "supporting-archive" {id}] & [_, ...]
		}]
		_loops: [for _, cycle in loops {
			_unique: true & list.UniqueItems(cycle.edgeIDs)
			let last = len(cycle.edgeIDs) - 1
			_steps: [for i, id in cycle.edgeIDs {
				_exists: true & list.Contains(edgeKeys, id)
				let endpoint = edges[id].to
				if i < last {_next: endpoint & edges[cycle.edgeIDs[i+1]].from}
				if i == last {_next: endpoint & edges[cycle.edgeIDs[0]].from}
			}]
		}]
		_hasLoop: [for key, _ in loops {key}] & [_, ...]
	}
}
