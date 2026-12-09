package cyberwatch

import (
	"list"
	"struct"
	"time"
	core "github.com/fatb4f/factory/contracts/workers/upstream-monitor:upstreammonitor"
)

#ID:     string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#URL:    string & =~"^https://[^[:space:]<>]+$"
#RunID:  string & =~"^[0-9]{8}T[0-9]{6}Z$"
#Stream: "global-major-cyber" | "canadian-surveillance"
#Text:   core.#NonEmptyString
#Channel: {url: #URL, role: "primary" | "reporting" | "community"}
#Channels: [#ID]: [#ID]: #Channel

profile: {
	id:          "cyber-incidents"
	task:        "projects.cyber-incidents.upstream-monitor"
	root:        "projects/cyber-incidents"
	publication: "projects/cyber-incidents/upstream-monitor"
	streams: [#Stream]: string
	streams: {
		"global-major-cyber":    "Major incidents, reported exploitation and material downstream outcomes"
		"canadian-surveillance": "Canadian privacy, surveillance, online rights, oversight and public procurement"
	}
	reportTemplate: "projects/cyber-incidents/.agents/report-template.md"
}

#Citation: {
	source:      #ID
	channel:     #ID
	url:         #URL
	record:      #Text
	revision:    #Text
	selector:    #Text
	sourceDate?: string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
}

#Fact: {
	statement:  #Text
	// Only a primary passage explicitly documenting behavior is eligible.
	evidenceKind?: "documented-behavior" | "policy" | "procurement" | "other"
	eventAt?:   time.Time
	eventDate?: string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
	basis:      "primary" | "attributed"
	citations: [#Citation, ...#Citation]
}

#Disposition: "material" | "baseline" | "lead"

#Item: {
	stream:       #Stream
	title:        #Text
	delta:        #Text
	disposition:  #Disposition
	status:       #Text
	jurisdiction: #Text
	next:         #Text
	unknowns: [...#Text]
	facts: [#Fact, ...#Fact]
}

#RunEvidence: {
	schema:             "factory.cyber-incidents.upstream-watch/v1"
	profile_id:         profile.id
	run_id:             #RunID
	checkedAt:          time.Time & =~"Z$"
	authority_revision: core.#CommitSHA
	previous_run:       null | #RunID
	// New publishers are qualified by source and channel for this run.
	additionalSources: #Channels
	let catalog = sources & additionalSources
	items: [#ID]: #Item
	coverageGaps: [...{source: #ID, channel: #ID, reason: #Text, next: #Text}]
	for _, item in items {
		for fact in item.facts {
			for ref in fact.citations {
				_resolved: true & list.Contains([for c, _ in catalog[ref.source] {c}], ref.channel)
			}
			if fact.basis == "primary" {
				_primary: true & list.Contains([for ref in fact.citations {catalog[ref.source][ref.channel].role}], "primary")
			}
		}
		if item.disposition != "lead" {
			_evidenced: true & list.Contains([for fact in item.facts {fact.basis}], "primary")
		}
	}
	for gap in coverageGaps {
		_gapResolved: true & list.Contains([for c, _ in catalog[gap.source] {c}], gap.channel)
	}
	if len(coverageGaps) == 0 {items: struct.MinFields(1)}
}

#Manifest: core.#RunBundleManifestV3 & {
	profile_id:     profile.id
	run_id:         #RunID
	terminal_state: "terminal_success" | "coverage_gap"
	// Structural vetting qualifies the bundle shape. External events remain observations.
	qualification_state: "observation_only"
	artifacts: [
		{kind: "report", filename: "report.md", mediaType: "text/markdown"},
		{kind: "summary", filename: "summary.md", mediaType: "text/markdown"},
		{kind: "evidence", filename: "evidence.json", mediaType: "application/json"},
	]
}
#Pointer: core.#LatestRunPointer & {
	profile_id:    profile.id
	run_id:        #RunID
	bundle_path:   "\(profile.publication)/runs/\(run_id)"
	manifest_path: "\(bundle_path)/manifest.json"
}

// Weekly review is a separate consumer. Sealed daily v1 evidence stays unchanged.
weeklyTask: "projects.cyber-incidents.ttp-review"
weeklySources: {
	misp: {repo: "MISP/misp-galaxy", path: "clusters/mitre-attack-pattern.json"}
	stix: {repo: "mitre-attack/attack-stix-data", path: "enterprise-attack/enterprise-attack.json"}
}
#CatalogRead: {
	status: "read" | "gap"
	if status == "gap" {reason: #Text}
	if status == "read" {
		revision: core.#CommitSHA
		sha256: string & =~"^[0-9a-f]{64}$"
		records: int & >0
	}
}
#Assessment: {
	stream: #Stream
	run: #RunID
	item: #ID
	fact: int & >=0
	use: "documented" | "reported" | "disputed"
	basis: "observed-behavior" | "attributed-report"
	if use == "documented" {basis: "observed-behavior"}
	tactic: #Text
	technique: #Text
	behavior: #Text
	confidence: "low" | "medium" | "high"
	rationale: #Text
	contradictions: [...#Citation]
	if use == "disputed" {contradictions: [#Citation, ...#Citation]}
	attackID?: string & =~"^T[0-9]{4}([.][0-9]{3})?$"
	context: [...{
		standard: "NIST CSF" | "NIST SP 800-53" | "OASIS STIX" | "OASIS TAXII"
		id: #Text
		version: #Text
		url: #URL
		if standard == "OASIS STIX" || standard == "OASIS TAXII" {version: "2.1"}
	}]
}
#WeeklyReview: {
	task: weeklyTask
	monday: string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
	sources: {misp: #CatalogRead, stix: #CatalogRead}
	gaps: [...#Text]
	runs: [...#RunID]
	assessments: [...#Assessment]
	for a in assessments {
		_selected: true & list.Contains(runs, a.run)
	}
	if sources.misp.status == "gap" || sources.stix.status == "gap" || len(runs) == 0 {
		gaps: [#Text, ...#Text]
	}
}
