package results

import (
	"list"
	catalog "github.com/fatb4f/factory:factory"
	engineering "github.com/fatb4f/factory/contracts/world/engineering-signals:engineeringsignals"
	energy "github.com/fatb4f/factory/contracts/world/canada-clean-energy:cleanenergy"
	climate "github.com/fatb4f/factory/contracts/world/canada-climate-readiness:climatereadiness"
)

// These native manifests share a provenance vocabulary. Keep all input
// validation with the task package selected by the catalog.
#RegisteredRun: R={
	#Run
	_registered: true & list.Contains([for l in catalog.monitoringCatalog.leaves if list.Contains(l.taskRefs, R.taskID) {l.id}], R.targetID)
}

#Watch: W={
	target: "engineering-signals" | "canada-clean-energy" | "canada-climate-readiness"
	let selectedTask = "world.\(target).monitor"
	let contractPath = "contracts/world/\(target)/contract.cue"
	let procedure = "world/\(target)/.agents/AGENTS.md"
	_bound: catalog.tasks[selectedTask] & {authority: contractPath, agent: procedure}

	artifact: #RunFields.artifact
	_domain: {
		id: "world.\(W.target)"
		execution: phase: "event-watch"
		authority: runs:  "world/\(W.target)/runs"
	}
	if target == "engineering-signals" {
		_domain:  engineering.contract
		manifest: engineering.#RunManifest
	}
	if target == "canada-clean-energy" {
		_domain:  energy.contract
		manifest: energy.#RunManifest
	}
	if target == "canada-climate-readiness" {
		_domain:  climate.contract
		manifest: climate.#RunManifest
	}
	let m = W.manifest
	_gaps: [for g in m.coverageGaps {id: g.id & #Text, description: g.description & #Text}]
	run: #RegisteredRun & {
		schemaVersion:   "factory.monitoring-run/v1"
		taskID:          W._bound.id
		targetID:        W.target
		runID:           m.runID
		upstreamOutcome: m.outcome
		generatedAt:     m.generatedAt
		artifact:        W.artifact
		publication:     "admitted"
		gaps: [for g in m.coverageGaps {"\(g.id) — \(g.description)"}]
		if len(m.coverageGaps) == 0 {coverage: "complete"}
		if len(m.coverageGaps) > 0 {coverage: "partial"}
		results: [for i, event in m.events {
			schemaVersion: "factory.monitoring-result/v1"
			itemID:        event.id
			kind:          "observation"
			assessment:    "unassessed"
			title:         event.headline
			if event.claimedChange != _|_ {summary: event.claimedChange}
			if event.claimedChange == _|_ {summary: event.headline}
			let p = event.provenance
			observedAt: p.acquiredAt
			source: {
				publisher:  p.source
				channel:    p.channel
				recordID:   p.recordID
				uri:        p.recordID & #URL
				revision:   p.revision
				acquiredAt: p.acquiredAt
				if p.publishedAt != _|_ {publishedAt: p.publishedAt}
			}
			evidence: [{uri: W.artifact.uri, locator: "/events/\(i)", role: "basis"}]
		}]
	}
}
