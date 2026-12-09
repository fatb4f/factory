package industrialconstraints

import (
	"list"
	"time"
)

// The event-watch sealer verifies the authored native decision and evidence.
// A digest identifies exact stored bytes, including whitespace and final LF.
#EventWatchSeal: B={
	manifest!: #EventWatchRunManifest & {
		publication!: #EventWatchPublicationAdmission & {decision!: "admit"}
	}
	evidence!: [...#EventWatchEvidenceRecord]

	let m = B.manifest
	_phase:   m.phase & contract.execution.phase
	_runTime: time.Parse("20060102T150405Z", m.runID) & m.generatedAt
	_records: {for r in B.evidence {(r.kind): (r.id): r}}
	let events = [for r in B.evidence if r.kind == "event-observation" {r}]
	_uniqueRecords: true & list.UniqueItems([for r in B.evidence {[r.kind, r.id]}])
	_uniqueAdmissions:  true & list.UniqueItems(m.publication.events)
	_allEventsAdmitted: true & (len(events) == len(m.publication.events))
	_admitted: [for ref in m.publication.events {_records[ref.kind][ref.id].id & ref.id}]
	_documents: [for event in events {
		_uniqueRefs: true & list.UniqueItems(event.evidence)
		_refs: [for ref in event.evidence {
			kind:   ref.kind & "document"
			record: B._records["document"][ref.id]
		}]
	}]
	_gaps: [for gap in m.publication.coverageGaps {
		_affects: [for ref in gap.affects {B._records[ref.kind][ref.id].id & ref.id}]
	}]
}
