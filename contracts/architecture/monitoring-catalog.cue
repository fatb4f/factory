package architecture

import (
	"list"
	"time"
	unit "github.com/fatb4f/factory/contracts:unit"
)

#CatalogID:       string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#CatalogText:     string & !=""
#CatalogEvidence: string & =~"^https://github\\.com/fatb4f/factory/(blob|tree|commit|issues|pull)/[^[:space:]]+$"

// These definitions are implicitly closed by CUE. Unsupported fields are
// rejected; conditional evidence fields are admitted only in their state.
// Coverage describes an acquisition, not the number of search hits.
// Complete requires an exhausted, bounded-in-scope enumeration.
#InventoryCoverage: {
	status:              "complete" | "partial" | "blocked" | "not-observed"
	method:              "exhaustive" | "bounded-search" | "none"
	paginationExhausted: bool
	unresolved:          int & >=0
	if status == "complete" {
		method:              "exhaustive"
		paginationExhausted: true
		unresolved:          0
	}
	if status != "complete" {
		reason: #CatalogText
	}
	if status == "not-observed" {
		method:              "none"
		paginationExhausted: false
	}
}

// A registry boolean never establishes that a hosted task ran.
#ExecutionObservation: {
	status: "not-observed" | "observed"
	if status == "not-observed" {
		reason: #CatalogText
	}
	if status == "observed" {
		observedAt: time.Time
		evidence: [#CatalogEvidence, ...#CatalogEvidence]
	}
}

#MonitoringLeaf: {
	id:     #CatalogID & !~"^(factory|monitoring)$"
	title:  #CatalogText
	parent: "monitoring"
	kind:   "leaf"
	authorities: [unit.#RepositoryPath, ...unit.#RepositoryPath]
	procedures: [...unit.#RepositoryPath]
	content: [unit.#RepositoryPath, ...unit.#RepositoryPath]
	tracking: [...#CatalogEvidence]
	registration: "registered" | "research-only" | "planned"
	taskRefs: [...unit.#TaskID]
	execution: #ExecutionObservation
	if registration == "registered" {
		taskRefs: [unit.#TaskID, ...unit.#TaskID]
	}
	if registration != "registered" {
		taskRefs: []
	}
	_uniqueTasks: true & list.UniqueItems(taskRefs)
}

// These records concern public logical catalog leaves, not private native
// Project/Page identities. They cannot authorize or execute native operations.
// These are declared review records. An adapter must independently verify
// evidence and operation receipts; CUE validation cannot authenticate them.
#ConsolidationDisposition: {
	id:      #CatalogID
	source:  #CatalogID
	target?: #CatalogID
	action:  "retain" | "consolidate" | "redirect" | "archive" | "delete"
	state:   "proposed" | "applied"
	basis:   "source-inspection" | "verified-supersession" | "retained-history"
	evidence: [#CatalogEvidence, ...#CatalogEvidence]
	coverage: #InventoryCoverage
	if action == "archive" || action == "delete" {
		basis: "verified-supersession"
		coverage: status: "complete"
		target: #CatalogID & !=source
		preservation: close({
			status: "verified"
			evidence: [#CatalogEvidence, ...#CatalogEvidence]
		})
		authorization: #CatalogEvidence
	}
	if action == "consolidate" || action == "redirect" {
		target: #CatalogID & !=source
	}
	if state == "applied" {
		receipt: #CatalogEvidence
	}
}

#MonitoringCatalog: {
	apiVersion: "factory.monitoring-catalog/v1"
	root: close({id: "factory", title: "Factory"})
	branch: close({id: "monitoring", title: "Monitoring", parent: "factory"})
	// Derived by the constrained instance from registry.cue, never copied by hand.
	registeredTasks: [unit.#TaskID]: unit.#Task
	// Keep the requested research leaf as the stable first navigation entry.
	leaves: [#MonitoringLeaf & {id: "oss-landscapes"}, ...#MonitoringLeaf]
	excludedTasks: [...close({task: unit.#TaskID, reason: #CatalogText})]
	coverage: close({
		repositoryTasks:  #InventoryCoverage
		externalSurfaces: #InventoryCoverage
	})
	dispositions: [...#ConsolidationDisposition]

	let leafIDs = [for leaf in leaves {leaf.id}]
	let mappedTasks = [for leaf in leaves for task in leaf.taskRefs {task}]
	let excludedIDs = [for item in excludedTasks {item.task}]
	let taskIDs = [for id, _ in registeredTasks {id}]
	_uniqueLeaves:     true & list.UniqueItems(leafIDs)
	_uniqueExclusions: true & list.UniqueItems(excludedIDs)
	_uniqueDispositions: true & list.UniqueItems([for item in dispositions {item.id}])
	_taskReferences: [for task in mappedTasks {
		exists: true & list.Contains(taskIDs, task)
	}]
	_registryIdentity: [for key, task in registeredTasks {valid: task & {id: key}}]
	_taskBindings: [for leaf in leaves for task in leaf.taskRefs {
		if registeredTasks[task].authority != _|_ {
			authorityLinked: true & list.Contains(leaf.authorities, registeredTasks[task].authority)
		}
		procedureLinked: true & list.Contains(leaf.procedures, registeredTasks[task].agent)
	}]
	_exclusions: [for task in excludedIDs {
		exists:    true & list.Contains(taskIDs, task)
		notMapped: false & list.Contains(mappedTasks, task)
	}]
	_taskCoverage: [for task in taskIDs {
		covered: true & (list.Contains(mappedTasks, task) || list.Contains(excludedIDs, task))
	}]
	_dispositionReferences: [for item in dispositions {
		sourceExists: true & list.Contains(leafIDs, item.source)
		if item.target != _|_ {
			targetExists: true & list.Contains(leafIDs, item.target)
		}
	}]
	for item in dispositions {
		if item.action == "archive" || item.action == "delete" {
			coverage: repositoryTasks: status: "complete"
		}
	}
}
