package ivacworkbench

import (
	"list"
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
)

// A task groups observations, never independent events. Comparisons represent
// questions about two attributed periods, not assertions of deterioration.
// A caller can supply the verified corpus and index directly, without a UI.
#ActivityAssessment: {
	index: #LongitudinalLattice
	input: #ActivityAssessmentTransport
	let a = input
	let d = index.input
	let refs = publishedActivityReferences
	if a.version != "" && d.version != "" && index.corpus.textDigest != "" {
		_pin: true & (a.baseline == d.baseline)
		_ids: [for group in [a.tasks, a.observations, a.comparisons, refs.sources, refs.examples] for k, _ in group {k & ivac.#ID}]
		_references: [for _, ex in refs.examples {
			source: true & (refs.sources[ex.sourceID] != _|_)
			unique: true & list.UniqueItems(ex.units)
			if ex.scope == "annex-I" {
				present: true & (len(ex.units) > 0)
				units: [for u in ex.units {true & (index.catalog.I[u] != _|_)}]
			}
			if ex.ratings != _|_ {
				scope:    ex.scope & "annex-II"
				digest:   ex.ratings.textDigest & index.corpus.textDigest
				distinct: true & list.UniqueItems(ex.ratings.offsets)
				ratings: [for rid in ex.ratings.offsets {true & (index.catalog.II[rid] != _|_)}]
			}
			if ex.scope != "annex-I" {empty: true & (len(ex.units) == 0)}
		}]
		_coverage: [for k, _ in d.activities {true & (a.observations[k] != _|_)}] & [_, ...]
		_tasks: [for k, t in a.tasks {
			present: [for _, o in a.observations if o.taskID == k {true}] & [_, ...]
			unique: true & list.UniqueItems(t.exampleIDs)
			if t.related != _|_ {
				let observed = [for oid, o in a.observations if o.taskID == k {d.activities[oid].findingID}]
				related: [for id, role in t.related {
					exists: true & (d.findings[id] != _|_)
					basis:  d.findings[id].basis & !="schedule" & !="research"
					if role == "contrary" {
						distinctFromObservation: true & !list.Contains(observed, id)
					}
				}]
			}
			examples: [for id in t.exampleIDs {true & (refs.examples[id] != _|_)}]
		}]
		_observations: [for k, o in a.observations {
			origin: true & (d.activities[k] != _|_)
			task:   true & (a.tasks[o.taskID] != _|_)
			if o.frequency != _|_ {bounded: true & (o.frequency.count <= o.frequency.opportunities)}
			let help = [for s in o.supports if s.status == "received" {s}]
			if o.performance == "with-support" || o.performance == "by-another" {received: true & (len(help) > 0)}
			if o.performance == "independent" {unaided: true & (len(help) == 0)}
			percentiles: [for m in o.measures if m.unit == "percentile" {m.value & <=100}]
		}]
		// Different questions may compare the same observations. A new ID alone
		// does not make an identical comparison distinct.
		_uniqueComparisons: true & list.UniqueItems([for _, pair in a.comparisons {pair}])
		_comparisons: [for _, pair in a.comparisons {
			earlierPresent: true & (a.observations[pair.earlier] != _|_)
			laterPresent:   true & (a.observations[pair.later] != _|_)
			distinct:       true & (pair.earlier != pair.later)
			separate:       true & (d.activities[pair.earlier].findingID != d.activities[pair.later].findingID)
			task:           a.observations[pair.earlier].taskID & a.observations[pair.later].taskID
		}]
		paths: {
			index.paths
			byExample: {}
			byTask: {}
			for t, task in a.tasks {
				byTask: (t): {
					title:   task.title
					prompts: task.prompts
					gaps:    task.gaps
					examples: {for ex in task.exampleIDs {(ex): refs.examples[ex].sourceID}}
				}
				if task.related != _|_ {
					for fid, role in task.related {
						byTask: (t): related: (fid):         role
						byFinding: (fid): relatedTasks: (t): role
					}
				}
				for ex in task.exampleIDs {byExample: (ex): (t): true}
			}
			for id, o in a.observations {
				let fid = d.activities[id].findingID
				byTask: (o.taskID): observations: (id): fid
				byFinding: (fid): tasks: (o.taskID):    true
			}
			for cid, pair in a.comparisons {
				byTask: (a.observations[pair.earlier].taskID): comparisons: (cid): pair
			}
		}
		records: {for id, o in a.observations {
			let source = d.activities[id]
			(id): {
				activity:   source
				finding:    d.findings[source.findingID]
				assessment: o
			}
		}}
		let navigation = paths
		let joined = records
		projection: {
			version:      a.version
			baseline:     a.baseline
			adjudication: a.adjudication
			paths:        navigation
			records:      joined
			references:   refs
		}
	}
}

activityAssessment: #ActivityAssessment
