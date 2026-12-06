package ivacworkbench

import (
	"time"
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
)

// The endpoints of a desk link are an anchored record and a schedule item.
// An optional parent connects an activity/support observation to its basis.
#DeskLink: {
	id:        ivac.#ID
	recordID:  ivac.#ID
	anchorID:  ivac.#ID
	parentID?: ivac.#ID & !=id
	schedule:  "I" | "II"
	unitID:    ivac.#ID
	topic:     "diagnosis" | "timeline" | "research" | "injury" | "impairment" | "activity" | "support" | "assessment" | "hypothesis"
	duration?: "temporary" | "permanent" | "unresolved"
	predicate: "corroborates" | "contradicts" | "associated-with" | "precedes" | "impairs" | "requires-support-for" | "documents" | "overlaps"
	basis:     ivac.#AssertionBasis
	date:      #DateObservation
	if date.state == "recorded" {_date: time.Parse("2006-01-02", date.value)}
	if topic == "impairment" {duration: "temporary" | "permanent" | "unresolved"}
	target?: close({classID: ivac.#ID, alternativeID: ivac.#ID, criterionID: ivac.#ID})
	if schedule == "II" {target?: _|_}
	if predicate == "corroborates" {
		schedule: "I"
		target: {classID: ivac.#ID, alternativeID: ivac.#ID, criterionID: ivac.#ID}
		topic: "diagnosis" | "impairment" | "activity" | "support" | "assessment"
		basis: "clinician-assessment"
	}
}

// This is a scoped input. It cannot grant disclosure or select applicable law.
// Schedule II has its own cited injury ratings, never Schedule I class selectors.
#DeskReview: {
	version:            "ivac.desk/v1"
	workbench:          #RegulatoryWorkbench
	snapshotID:         ivac.#ID
	sourceVersion:      ivac.#ID
	governingProvision: ivac.#RegulatoryCitation
	asOf:               ivac.#RegulatoryDate
	injuries: [key=string]: close({
		id:            key & ivac.#ID
		label:         string & !=""
		citation:      ivac.#RegulatoryCitation
		rating:        string & !=""
		applicability: "unresolved" | "selected"
		rationale:     string & !=""
		selectedBy?:   ivac.#ActorRef
		if applicability == "selected" {selectedBy: ivac.#ActorRef}
	})
	links: [...#DeskLink]
	if snapshotID != "" {
		_asOf: time.Parse("2006-01-02", asOf)
		_snapshot: [for k, s in workbench.snapshots if k == snapshotID {s}] & [_]
		_version: [for k, v in workbench.corpusVersions if k == sourceVersion {v & {compendium: ivac.#RegulatoryCompendium}}] & [_]
		_links: [for i, l in links {
			_unique: [for j, m in links if m.id == l.id {j}] & [i]
			_record: [for k, r in workbench.records if k == l.recordID {
				r & {snapshotID: _snapshot[0].id}
				_anchor: [for a in r.anchorIDs if a == l.anchorID {a}] & [_, ...]
			}] & [_]
			if l.schedule == "I" {
				_unit: [for k, u in _version[0].compendium.units if k == l.unitID {u}] & [_]
				if l.target != _|_ {
					_criterion: [for k, c in _unit[0].classes if k == l.target.classID
						for a in c.qualification.alternatives if a.id == l.target.alternativeID
						for x in a.criteria if x.id == l.target.criterionID {x}] & [_]
				}
			}
			if l.schedule == "II" {_injury: [for k, u in injuries if k == l.unitID {u}] & [_]}
			if l.parentID != _|_ {
				_parent: [for j, m in links if j < i && m.id == l.parentID {m}] & [_]
			}
		}]
		_injuries: [for _, injury in injuries if injury.applicability == "selected" {
			_selector: [for k, a in workbench.actors if k == injury.selectedBy.id {a & {kind: "legal-representative"}}] & [_]
		}]
		_qualifications: [for _, q in workbench.qualifications {
			q & {applicability: asOf: _asOfDate, compendium: _version[0].compendium}
			if workbench.usage == "synthetic-test" {q & {usage: "synthetic-test"}}
			if workbench.usage == "private-assessment" {q & {usage: "case-assessment"}}
		}]
		_asOfDate: asOf
	}
}

// Projection policy is distinct from the professional qualification input.
deskPolicy: {
	version:             "ivac.desk/v1"
	candidateStatus:     "qualified-candidate"
	requiredDisposition: "supported"
	support:             "corroborates"
	veto:                "contradicts"
	admittedMoneyRules: []
	syntheticMoney: {version: "fixture-only/v1", divisor: 100, places: 2, rounding: "half-up"}
	adjudication: "not-determined"
}
#DeskEdgeRow: close({
	workbenchID:   ivac.#ID
	snapshotID:    ivac.#ID
	sourceVersion: ivac.#ID
	linkID:        ivac.#ID
	anchorID:      ivac.#ID
	position:      int & >=0
})
deskTransport: {edge: #DeskEdgeRow}

// No live monetary policy is admitted. This closed fixture tests the separate
// arithmetic path without allowing case data to supply a formula or award.
#DeskCalculation: close({
	version:       "fixture-only/v1"
	asOf:          ivac.#RegulatoryDate
	sourceVersion: ivac.#ID
	selections: [#DeskSelection, ...#DeskSelection]
	monetaryBase?: number & >0
})

#DeskSelection: close({
	unitID:        ivac.#ID
	classID:       ivac.#ID
	baseline?:     number & >=0 & <=100
	selectedRate?: number & >=0 & <=100
	overlap:       "clear" | "excluded" | "unresolved"
})

// The Gazette directory is a source locator only. It cannot supply selected
// injury ratings or a case-specific effective date.
#DeskDirectory: {
	sourceVersion: ivac.#ID
	applicability: "unresolved"
	titles: [ivac.#RegulatoryCitation, ...ivac.#RegulatoryCitation]
	if sourceVersion != "" {
		sourceVersion: "gazette-2021-39"
		_count:        len(titles) & 12
		_versions: [for c in titles {c & {sourceVersion: "gazette-2021-39"}}]
	}
}
