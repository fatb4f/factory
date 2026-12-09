package results

import (
	"time"
	"list"
	catalog "github.com/fatb4f/factory:factory"
	daily "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_cyber_incidents:cyberwatch"
)

// The daily watch seals checkedAt for the whole run. The citation's sourceDate
// and the fact's optional event date/time keep their native meaning and precision.
#CyberDaily: W={
	target:            "global-cyber-incidents" | "canadian-surveillance"
	artifact:          #RunFields.artifact
	evidenceURI:       #URL
	historicalSources: daily.#Channels
	manifest:          daily.#Manifest
	evidence: daily.#RunEvidence & {
		run_id:             W.manifest.run_id
		authority_revision: W.manifest.authority_revision
	}
	let d = W.evidence
	let sourceCatalog = W.historicalSources & d.additionalSources
	_task: catalog.tasks[daily.profile.task] & {
		agent:     "projects/cyber-incidents/.agents/AGENTS.md"
		authority: "contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"
	}
	_stream: {
		"global-cyber-incidents": "global-major-cyber"
		"canadian-surveillance":  "canadian-surveillance"
	}[target]
	_runTime: time.FormatString("20060102T150405Z", d.checkedAt) & d.run_id
	if d.previous_run != null {_ordered: true & (d.previous_run < d.run_id)}
	if len(d.coverageGaps) > 0 {manifest: terminal_state: "coverage_gap"}
	if len(d.coverageGaps) == 0 {manifest: terminal_state: "terminal_success"}
	let selected = [for key, item in d.items if item.stream == _stream {key}]
	run: #RegisteredRun & {
		schemaVersion:   "factory.monitoring-run/v2"
		taskID:          W._task.id
		targetID:        W.target
		runID:           d.run_id
		checkedAt:       d.checkedAt
		artifact:        W.artifact
		upstreamOutcome: W.manifest.terminal_state
		publication:     "admitted"
		// The native gap has run scope; both views retain it explicitly.
		gaps: [for gap in d.coverageGaps {"run: \(gap.source)/\(gap.channel) — \(gap.reason) — \(gap.next)"}]
		if len(d.coverageGaps) == 0 {coverage: "complete"}
		if len(d.coverageGaps) > 0 {coverage: "partial"}
		results: [for key in selected for i, observed in d.items[key].facts {
			let native = d.items[key]
			let citation = observed.citations[0]
			let qualified = [for ref in observed.citations {sourceCatalog[ref.source][ref.channel]}]
			_registered: [for ref in observed.citations {true & list.Contains([for source, group in sourceCatalog for channel, _ in group {"\(source)/\(channel)"}], "\(ref.source)/\(ref.channel)")}]
			let check = (#UTCOrder & {input: d.checkedAt}).value
			_dates: [for ref in observed.citations if ref.sourceDate != _|_ {
				true & ((#EarliestObservationOrder & {input: ref.sourceDate}).value <= check)
			}]
			if observed.eventAt != _|_ {
				_occurred: true & ((#UTCOrder & {input: observed.eventAt}).value <= check)
			}
			if observed.eventDate != _|_ {
				let earliest = (#EarliestObservationOrder & {input: observed.eventDate}).value
				_day: true & (earliest <= check)
				if observed.eventAt != _|_ {
					let instant = (#UTCOrder & {input: observed.eventAt}).value
					let latest = (#UTCOrder & {input: "\(observed.eventDate)T23:59:59.999999999-12:00"}).value
					_agrees: true & (instant >= earliest && instant <= latest)
				}
			}
			schemaVersion: "factory.monitoring-result/v2"
			itemID:        "\(key)/facts/\(i)"
			kind:          "observation"
			assessment:    "unassessed"
			title:         native.title
			summary:       observed.statement
			cyber: {
				item:         key
				jurisdiction: native.jurisdiction
				status:       native.status
				disposition:  native.disposition
				delta:        native.delta
				unknowns:     native.unknowns
				next:         native.next
				fact:         observed
				channels:     qualified
			}
			source: {
				publisher: citation.source
				channel:   citation.channel
				recordID:  citation.record
				revision:  citation.revision
				uri:       citation.url
			}
			evidence: [{uri: W.evidenceURI, locator: "/items/\(key)/facts/\(i)", role: "basis"},
				for ref in observed.citations {uri: ref.url, locator: ref.selector, role: "basis"},
			]
		}]
	}
}

#CyberPointer:  daily.#Pointer
#CyberManifest: daily.#Manifest
#CyberEvidence: daily.#RunEvidence

// The native weekly checker resolves catalog receipts and fact references first.
// This downstream view preserves its assessed use and separately cited contradictions.
// Weekly inputs carry a Monday date, with no immutable publication run ID or instant.
#CyberWeeklyReview: W={
	review: daily.#WeeklyReview
	findings: [...{
		assessment:        daily.#Assessment
		evidence:          daily.#Fact
		jurisdiction:      #Text
		sealedEvidenceURI: #URL
		catalogReferences: [string]: [...[string, string]]
	}]
	_count: true & (len(findings) == len(review.assessments))
	_pairs: [for i, f in findings {f.assessment & review.assessments[i]}]
	qualification: {
		taskID:     daily.weeklyTask
		reviewDate: W.review.monday
		sources:    W.review.sources
		runs:       W.review.runs
		gaps:       W.review.gaps
		records: [for i, f in W.findings {
			assessedUse:                W.review.assessments[i].use
			basis:                      f.evidence.basis
			native:                     f.assessment
			citations:                  f.evidence.citations
			counterevidence:            f.assessment.contradictions
			qualifiedCatalogReferences: f.catalogReferences
			jurisdiction:               f.jurisdiction
			sealedEvidenceURI:          f.sealedEvidenceURI
		}]
	}
}
