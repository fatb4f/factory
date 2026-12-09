package results

import (
	"list"
	"time"
	catalog "github.com/fatb4f/factory:factory"
	signals "github.com/fatb4f/factory/contracts/world/industrial-signals:industrialsignals"
)

// Fixed-width UTC strings compare chronologically even across offsets and fractional seconds.
#UTCOrder: {
	input: time.Time
	value: time.FormatString("2006-01-02T15:04:05.000000000Z", time.Parse(time.RFC3339Nano, input))
}

#OutcomeGap: {
	"source-unavailable":                    "source-unavailable"
	"source-inaccessible":                   "source-inaccessible"
	"source-machine-unreadable":             "machine-unreadable"
	"record-acquired-identity-unresolved":   "identity-unresolved"
	"record-acquired-evidence-insufficient": "other" | "relationship-unresolved"
	"expected-follow-through-unavailable":   "follow-through-missing"
}

// An event-watch manifest is the domain's admitted record. An applicable
// channel and its acquisition outcome still have to support each observation.
#IndustrialSignals: W={
	target:   "industrial-signals"
	artifact: #RunFields.artifact
	manifest: signals.#RunManifest
	_phase:   "event-watch" & signals.contract.execution.phase
	_task: catalog.tasks["world.industrial-signals.monitor"] & {
		authority: "contracts/world/industrial-signals/contract.cue"
		agent:     "world/industrial-signals/.agents/AGENTS.md"
	}
	let m = W.manifest
	_attempts: [for a in m.acquisition {
		let source = signals.industrialSources[a.source]
		channel: true & list.Contains([for key, _ in source.channels {key}], a.channel)
		mode: true & list.Contains(source.acquisition.modes, a.mode)
		beforeGeneration: true & ((#UTCOrder & {input: a.acquiredAt}).value <= (#UTCOrder & {input: m.generatedAt}).value)
		if a.outcome != "record-acquired" {
			let gaps = [for g in m.coverageGaps
				if g.source != _|_ && g.channel != _|_ && g.gapKind != _|_
				if g.source == a.source && g.channel == a.channel
				if (g.gapKind & #OutcomeGap[a.outcome]) != _|_
				if (a.gapKind & g.gapKind) != _|_ || a.gapKind == _|_
				if a.followThroughStage == _|_ || (a.followThroughStage & g.followThroughStage) != _|_ {g}]
			gapRecorded: true & (len(gaps) > 0)
		}
	}]
	_gaps: [for g in m.coverageGaps {
		id:          g.id & #Text
		description: g.description & #Text
		if g.source != _|_ && g.channel != _|_ {
			channel: true & list.Contains([for key, _ in signals.industrialSources[g.source].channels {key}], g.channel)
		}
	}]
	_gapsUnique: true & list.UniqueItems([for g in m.coverageGaps {g.id}])
	// A failure to acquire all selected channels cannot establish an empty successful watch.
	let successful = [for a in m.acquisition if a.outcome == "record-acquired" {a}]
	_attempted: true & (len(m.acquisition) > 0)
	if len(successful) == 0 {manifest: outcome: "source_gap"}
	if m.outcome == "no_material_events" {manifest: coverageGaps: []}
	if len(successful) < len(m.acquisition) {manifest: coverageGaps: [_, ...]}

	run: #RegisteredRun & {
		schemaVersion:   "factory.monitoring-run/v1"
		taskID:          W._task.id
		targetID:        W.target
		runID:           m.runID
		upstreamOutcome: m.outcome
		generatedAt:     m.generatedAt
		artifact:        W.artifact
		publication:     "admitted"
		industrial: {
			providers: {for a in m.acquisition {
				let src = signals.industrialSources[a.source]
				if src.acquisition.provider != _|_ {(a.source): src.acquisition.provider}
			}}
			acquisition:  m.acquisition
			coverageGaps: m.coverageGaps
		}
		gaps: [for g in m.coverageGaps {"\(g.id) — \(g.description)"}]
		if len(successful) == 0 {coverage: "blocked"}
		if len(successful) > 0 && len(m.coverageGaps) > 0 {coverage: "partial"}
		if len(successful) > 0 && len(m.coverageGaps) == 0 {coverage: "complete"}
		results: [for i, event in m.events {
			let p = event.provenance
			let ch = signals.industrialSources[p.source].channels[p.channel]
			_use: ch.admissionUse & "source-qualified-candidate"
			if ch.expectedDetails != _|_ {_detailAllowed: true & list.Contains(ch.expectedDetails, event.detail.kind)}

			// Day precision carries no timezone. Reject a day only when its earliest
			// civil instant (+14:00) is later than the actual record acquisition.
			_observation: {
				if len(p.observedAt) == 10 {input: "\(p.observedAt)T00:00:00+14:00"}
				if len(p.observedAt) != 10 {input: p.observedAt}
			} & #UTCOrder
			_inTime: true & (_observation.value <= (#UTCOrder & {input: p.acquiredAt}).value)
			let matching = [
				for a in successful
				if a.source == p.source && a.channel == p.channel
				if a.recordID != _|_ && a.revision != _|_ && a.observedSurface != _|_
				if a.recordID == p.recordID && a.revision == p.revision
				if a.observedSurface == p.observedSurface && a.acquiredAt == p.acquiredAt {a},
			]
			_attemptCount:    1 & len(matching)
			schemaVersion:    "factory.monitoring-result/v1"
			itemID:           event.id
			kind:             "observation"
			assessment:       "unassessed"
			title:            event.headline
			summary:          event.headline
			observedAt:       p.observedAt
			industrialDetail: event.detail
			source: {
				family:     p.source
				publisher:  p.publisher
				channel:    p.channel
				recordID:   p.recordID
				uri:        p.recordID & #URL
				revision:   p.revision
				acquiredAt: p.acquiredAt
			}
			evidence: [{uri: W.artifact.uri, locator: "/events/\(i)", role: "basis"}]
		}]
	}
}

// These diagnostic codes describe missing inputs independently. The publication
// path always vets the full domain manifest and mapping, even when no gap is listed.
#IndustrialSignalInputs: {
	manifest: signals.#RunManifest
	reasons: [
		if manifest.acquisition == _|_ {"missing-acquisition-attempts"},
		for e in manifest.events if e.provenance.recordID !~ "^https?://" {"missing-source-uri"},
		for e in manifest.events if e.provenance.observedAt == _|_ {"missing-observation-time"},
		for e in manifest.events
		if !list.Contains([for source, s in signals.industrialSources for channel, _ in s.channels {"\(source)/\(channel)"}], "\(e.provenance.source)/\(e.provenance.channel)") {"unregistered-source-channel"},
	]
}
