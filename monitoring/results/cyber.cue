package results

import (
	"time"
	catalog "github.com/fatb4f/factory:factory"
	daily "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_cyber_incidents:cyberwatch"
)

// The daily watch seals checkedAt for the whole run. The citation's sourceDate
// and the fact's optional event date/time keep their native meaning and precision.
#CyberDaily: W={
	target:      "global-cyber-incidents" | "canadian-surveillance"
	artifact:    #RunFields.artifact
	evidenceURI: #URL
	manifest:    daily.#Manifest
	evidence: daily.#RunEvidence & {
		run_id:             W.manifest.run_id
		authority_revision: W.manifest.authority_revision
	}
	let d = W.evidence
	_task: catalog.tasks[daily.profile.task] & {
		agent:     "projects/cyber-incidents/.agents/AGENTS.md"
		authority: "contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"
	}
	_stream: {
		"global-cyber-incidents": "global-major-cyber"
		"canadian-surveillance":  "canadian-surveillance"
	}[target]
	_runTime: time.Parse("20060102T150405Z", d.run_id) & d.checkedAt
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
