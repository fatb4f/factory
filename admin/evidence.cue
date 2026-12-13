package admin

import (
	"list"
	"time"
	"github.com/fatb4f/factory/contracts/state"
)

#Millis: int & >=0 & <253402300800000

// The observer takes an independent byte snapshot of each file. Missing files
// are null. A process failure is not proof of a stale lock.
#Observation: {
	id!:        state.#Slug
	root!:      string
	manifest!:  null | state.#SHA256
	lock!:      null | state.#SHA256
	freshness!: null | "fresh" | "stale"
	if manifest == null || lock == null {freshness: null}
	observedAt!: #Millis
	witness!:    state.#SHA256
}
#Sample: S={
	revision!:     state.#WorkspaceGitRevision
	policyDigest!: state.#SHA256
	tooling!:      {cue!: contract.ci.tools.cue, uv!: contract.ci.tools.uv, python!: =~"^3\\.(1[2-9]|[2-9][0-9]+)\\.[0-9]+$"}
	evaluatedAt!:  #Millis
	observations!: [#Observation, ...#Observation]
	_allProjects:  true & (len(observations) == len(contract.inventory.projects))
	_bound: [for i, o in observations {
		let p = contract.inventory.projects[i]
		sameID:   true & (o.id == p.id)
		sameRoot: true & (o.root == p.root)
		let age = S.evaluatedAt - o.observedAt
		timely: true & (age >= 0 && age < contract.maintenance.maxAgeSeconds*1000)
	}]
	_distinct: true & list.UniqueItems([for o in observations {o.witness}])
}

#Assessment: {
	input!: #Sample
	rows: [for i, p in contract.inventory.projects for c in contract.capabilities {
		let o = input.observations[i]
		let value = {pyproject: o.manifest, "uv-lock": o.lock, "lock-freshness": o.freshness}[c]
		let target = p.desired[c]
		state.#CapabilityComparison & {
			scope:            "observed-behavior"
			capability:       c
			owner:            p.id
			baselineRevision: input.revision
			desired:          target
			evidence:         [{kind: "behavior-receipt", observer: "admin-offline", ref: o.witness, observedAt: time.Unix(div(o.observedAt, 1000), mod(o.observedAt, 1000)*1000000)}]
			if value == null {
				disposition: "missing-evidence"
				reason:      "independent measurement unavailable"
			}
			if value != null {
				observed: value
				if target == value {disposition: "agreement"}
				if target != value {disposition: "confirmed-drift"}
			}
		}
	}]
	counts: {
		total:   len(rows)
		drift:   len([for r in rows if r.disposition == "confirmed-drift" {r}])
		unknown: len([for r in rows if r.disposition == "missing-evidence" {r}])
		matched: len([for r in rows if r.disposition == "agreement" {r}])
	}
	if counts.unknown > 0 {status: "incomplete"}
	if counts.unknown == 0 && counts.drift > 0 {status: "drift"}
	if counts.matched == counts.total {status: "agreement"}
	actions: [for r in rows {contract.maintenance.on[r.disposition]}]
}
