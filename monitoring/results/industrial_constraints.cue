package results

import (
	"list"
	"strings"
	catalog "github.com/fatb4f/factory:factory"
	native "github.com/fatb4f/factory/contracts/world/industrial-constraints:industrialconstraints"
)

#ConstraintsManifest: native.#EventWatchRunManifest & {publication: {decision: "admit"}}

// The domain qualifies the seal, selects the phase and admits the event set.
// Monitoring selects the one referenced primary document that identifies the
// event's source record. A record ID can be opaque.
#ConstraintsWatch: W={
	target!:      "industrial-constraints"
	bundle!:      native.#EventWatchSeal
	artifact!:    #RunFields.artifact
	evidenceURI!: #URL
	let m = W.bundle.manifest
	let records = W.bundle.evidence
	let task = catalog.tasks["world.industrial-constraints.monitor"] & {
		unit:      native.contract.id
		authority: m.contractPath
		agent:     "world/industrial-constraints/.agents/AGENTS.md"
	}
	_gapFields: [for g in m.publication.coverageGaps {id: g.id & #Text, description: g.description & #Text}]
	_uniqueGaps: true & list.UniqueItems([for g in m.publication.coverageGaps {g.id}])
	_documents: {for i, r in records if r.kind == "document" {(r.id): {doc: r, index: i}}}
	_timing: [for record in records {
		let p = record.provenance
		let acquisition = (#UTCOrder & {input: p.acquiredAt}).value
		_byGeneration: true & (acquisition <= (#UTCOrder & {input: m.generatedAt}).value)
		if p.observedAt != _|_ {
			_byAcquisition: true & ((#EarliestObservationOrder & {input: p.observedAt}).value <= acquisition)
		}
	}]
	_sources: {for record in records if record.kind == "document" {
		let p = record.provenance
		let available = native.sources[p.source].channels
		let channel = available[p.channel]
		(p.source): (p.channel): (p.recordID): (p.revision): {
			uri:       record.uri & #URL
			publisher: p.publisher & #Text
			_declaredChannel: true & list.Contains([for k, _ in available {k}], p.channel)
			_namedPublisher:  true & (p.publisher != _|_)
			_hasURI:          true & (record.uri != _|_)
			_channel:         channel.id & p.channel
			_expectsDocument: true & list.Contains(channel.expectedRecords, "document")
			if p.recordID =~ "^https?://" {uri: p.recordID}
		}
	}}
	run: #RegisteredRun & {
		schemaVersion:   "factory.monitoring-run/v1"
		taskID:          task.id
		targetID:        W.target
		runID:           m.runID
		generatedAt:     m.generatedAt
		artifact:        W.artifact
		upstreamOutcome: m.publication.decision
		publication:     "admitted"
		if len(m.publication.coverageGaps) == 0 {coverage: "complete"}
		if len(m.publication.coverageGaps) > 0 {coverage: "partial"}
		gaps: [for g in m.publication.coverageGaps {
			let refs = [for ref in g.affects {"\(ref.kind)/\(ref.id)"}]
			if len(refs) == 0 {"\(g.id) — \(g.description)"}
			if len(refs) > 0 {"\(g.id) — \(g.description) [affects \(strings.Join(refs, ", "))]"}
		}]
		results: [for i, event in records if event.kind == "event-observation" {
			let p = event.provenance
			let docs = [for ref in event.evidence {W._documents[ref.id]}]
			_basisRoles: [for ref in docs {
				let provenance = ref.doc.provenance
				native.sources[provenance.source].channels[provenance.channel].authorityRole & ("primary-record" | "measurement" | "asserted-event")
			}]
			let primary = [for d in docs if d.doc.provenance.source == p.source && d.doc.provenance.channel == p.channel && d.doc.provenance.recordID == p.recordID {d}]
			_onePrimary: true & (len(primary) == 1)
			let primaryDoc = primary[0].doc
			_agrees:    primaryDoc.provenance & p
			_publisher: primaryDoc.provenance.publisher & p.publisher
			let qualifiedChannel = native.sources[p.source].channels[p.channel]
			_role:         qualifiedChannel.authorityRole & ("asserted-event" | "primary-record")
			schemaVersion: "factory.monitoring-result/v1"
			itemID:        event.id
			kind:          "observation"
			assessment:    "unassessed"
			title:         event.headline
			summary:       event.headline
			observedAt:    p.observedAt
			source: {
				family:     p.source
				publisher:  p.publisher
				channel:    p.channel
				recordID:   p.recordID
				uri:        primaryDoc.uri & #URL
				revision:   p.revision
				acquiredAt: p.acquiredAt
			}
			evidence: list.Concat([[{uri: W.evidenceURI, locator: "/\(i)", role: "basis"}],
				[for doc in docs {uri: W.evidenceURI, locator: "/\(doc.index)", role: "basis"}]])
		}]
	}
}
