package governance

import (
	"list"
	"time"
	state "github.com/fatb4f/factory/contracts/state"
	unit "github.com/fatb4f/factory/contracts:unit"
)

// New checkpoints use the normal form in .agents/dispatcher/executions.
// An outcome is opaque here. Historical cutover seeds are never rewritten.
#CompletedLedger: {
	task_id!:     unit.#TaskID
	last_run_at!: time.Time
	outcome!:     string & =~"[^[:space:]]"
	run_id?:      string & =~"[^[:space:]]"
}

// Advisory comparison of an explicit set of candidates. It never supplies a
// scheduler checkpoint, changes the due set, or deduplicates domain events.
#Day: string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
#Candidate: {
	head!: state.#WorkspaceGitRevision
	ledgers!: [unit.#TaskID]: #Day
	sources!: [...{
		target!:   unit.#Name
		record!:   string & =~"^https://"
		revision!: string & !=""
	}]
}
#PublicationReview: {
	main!: state.#WorkspaceGitRevision
	current!: [unit.#TaskID]: #Day
	candidates!: [#Candidate, ...#Candidate]
	_unique: true & list.UniqueItems([for c in candidates {c.head}])
	// Multiple dates for one task require chronological integration. Equal
	// dates require checking for a retry. Never let an older PR rewind main.
	stale: [for c in candidates for task, day in c.ledgers
		if current[task] != _|_ if day <= current[task] {
			head: c.head, taskID: task, proposed: day, retained: current[task]
		}]
	overlaps: [for i, a in candidates for j, b in candidates if i < j {
		heads: [a.head, b.head]
		tasks: [for task, day in a.ledgers if b.ledgers[task] != _|_ {
			taskID: task, days: [day, b.ledgers[task]]
			sameDay: day == b.ledgers[task]
		}]
		repeatedSources: [for s in a.sources if list.Contains(b.sources, s) {s}]
	}]
}
