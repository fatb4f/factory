package ossmonitor

import (
	"list"
	"strings"
	"struct"
	"time"
	unit "github.com/fatb4f/factory/contracts:unit"
	core "github.com/fatb4f/factory/contracts/workers/upstream-monitor:upstreammonitor"
	research "github.com/fatb4f/factory/oss-landscapes/contracts:landscapes"
)

#ID:     unit.#Name & !~"^g-p-" & !~"^(con|prn|aux|nul|com[1-9]|lpt[1-9])$" & strings.MaxRunes(96)
#Title:  string & =~"^[A-Za-z0-9][A-Za-z0-9 .+/#(),&_-]*$" & strings.MaxRunes(140)
#Source: string & =~"^https://[a-zA-Z0-9.-]+(/[A-Za-z0-9_-][A-Za-z0-9._-]*)+$"
#Registration: {
	id:    #ID
	title: #Title
	requests: [#ID, ...#ID] & list.UniqueItems()
	sources: [#Source, ...#Source] & list.UniqueItems()
}

profile: {
	id:             "oss-landscapes"
	task:           "projects.oss-landscapes.upstream-monitor"
	authority:      "contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue"
	agent:          "oss-landscapes/.agents/AGENTS.md"
	reportTemplate: "oss-landscapes/.agents/report-template.md"
	publication:    "oss-landscapes/upstream-monitor"
	root:           "monitoring/oss-landscapes"
	channels: ["releases", "pending", "advisories"]
}

// One dispatcher invocation fans out over all distinct registered scopes.
#Schedule: {
	task: unit.#Task & {
		id:        profile.task
		unit:      "projects.oss-landscapes"
		name:      "upstream-monitor"
		authority: profile.authority
		agent:     profile.agent
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	landscapes: struct.MinFields(1) & {[key=#ID]: #Registration & {id: key}}
	_uniqueRequests: true & list.UniqueItems([for _, r in landscapes for request in r.requests {request}])
	_uniqueTitles: true & list.UniqueItems([for _, r in landscapes {strings.ToLower(strings.TrimSpace(r.title))}])
}

#RegisteredSnapshot: research.#Landscape & {
	id:         #ID
	observedAt: time.Time
	scope: [core.#NonEmptyString, ...core.#NonEmptyString]
	projects: [research.#Project, ...research.#Project]
	monitoring: {status: "registered", reference: "\(profile.root)/\(id)/registration.json"}
}

// Manual receipts and successful weekly results share the same scope checks.
#ReviewData: Review={
	#Sources: [...#Source]
	snapshot: #RegisteredSnapshot
	if snapshot.id == research.#PortalID {
		research.#PortalReview
		let repositories = [Review.portal.projects.wireguard.linuxRepository, for p in snapshot.projects {p.repository}]
		_registered: [for repo in repositories {
			found: true & list.Contains(#Sources, repo)
		}]
		_assessed: [for src in #Sources {
			found: true & list.Contains(repositories, src)
		}]
	}
	if snapshot.id == research.#TrainingID {
		research.#TrainingReview
		_assessed: [for src in #Sources {
			found: true & list.Contains([for p in snapshot.projects {p.repository}], src)
		}]
	}
}

// Bind each successful research snapshot to its actual coverage reference.
// Missing evidence stays explicit and cannot manufacture an unchanged result.
#Result: Result={
	registration: #Registration
	let scope = registration
	status: "baseline" | "changed" | "unchanged" | "coverage_gap"
	if status == "coverage_gap" {
		reason: core.#NonEmptyString
	}
	if status != "coverage_gap" {
		#ReviewData
		snapshot: {id: scope.id, name: scope.title}
		#Sources: scope.sources
		if scope.id == research.#PortalID && status != "changed" {
			_noDeltas: [for _, p in Result.portal.projects {count: 0 & len(p.changes)}]
		}
		if status == "changed" || status == "unchanged" {
			baselineRun: string & =~"^[0-9]{8}T[0-9]{6}Z$"
		}
		observations: [core.#SourceObservation, ...core.#SourceObservation]
		_channels: [for o in observations {
			known:    true & list.Contains(scope.sources, o.source)
			valid:    true & list.Contains(profile.channels, o.channel)
			resolved: "resolved" & o.status
		}]
		_coverage: [for source in scope.sources for channel in profile.channels {
			count: 1 & len([for o in observations if o.source == source && o.channel == channel {o}])
		}]
	}
}

// The selected revision supplies the schedule. Run data cannot omit a scope.
#RunEvidence: {
	schedule:           #Schedule
	run_id:             string & =~"^[0-9]{8}T[0-9]{6}Z$"
	authority_revision: core.#CommitSHA
	results: close({for key, entry in schedule.landscapes {
		(key): #Result & {registration: entry}
	}})
	terminal_state: core.#TerminalState
	let gaps = [for _, result in results if result.status == "coverage_gap" {result}]
	if len(gaps) > 0 {terminal_state: "coverage_gap"}
	if len(gaps) == 0 {terminal_state: "terminal_success"}
}
