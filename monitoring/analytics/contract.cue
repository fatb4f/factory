package analytics

import (
	py "github.com/fatb4f/factory/python-stack:pythonstack"
	state "github.com/fatb4f/factory/contracts/state"
	defensive "github.com/fatb4f/factory/monitoring/defensive"
	oss "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_oss_landscapes:ossmonitor"
)

// Offline qualification only. No task registration or admission of upstream events.
profile: {
	stack:  py.#PythonStack
	task:   oss.profile.task
	schema: defensive.schemaVersion
	registration: oss.#Registration & {
		id:    "misp"
		title: "MISP standards"
		requests: ["security-standards-misp"]
		sources: ["https://github.com/MISP/misp-rfc"]
	}
	roles: {
		acquisition: ["dlt", "fsspec"]
		planning: [state.#AnalyticsIRSchema, "ibis"]
		local: "duckdb"
		remote: {backend: "bigquery", mode: "compile-only"}
		interchange: ["Arrow", "Parquet"]
		presentation: [state.#WorkbookSchema, "marimo"]
	}
	sizes: [12, 300, 3000]
	repetitions: 3
}

// Both inputs are hashed from retained bytes before lowering. The registration
// dimension constrains the join. No user expressions enter the plan.
input: #Receipt
#Receipt: {
	snapshot!:     state.#SHA256
	dimension!:    state.#SHA256
	coverage!:     "complete"
	sealed!:       true
	registration!: profile.registration
}
let ownerPath = "monitoring/analytics/contract.cue"
let grouping = {keys: ["scope", "source"], unit: "registered-source"}
let dimensionSource = state.#AnalyticalSourceRef & {
	id:             "registration"
	snapshotDigest: input.dimension
	provenance: ["monitoring/oss-landscapes/misp/registration.json"]
	admissibility: {state: "admitted", authority: ownerPath, basis: [input.dimension]}
}
plan: state.#RelationalPlan & {
	apiVersion: state.#AnalyticsIRSchema
	kind:       "RelationalPlan"
	id:         "fixture:release-counts"
	request: {
		apiVersion: state.#AnalyticsIRSchema
		kind:       "AnalyticalRequest"
		id:         "fixture:releases-by-source"
		source: {
			id:             "releases"
			snapshotDigest: input.snapshot
			semanticRef: {
				authority: {id: "monitoring.analytics.fixture", contract: ownerPath}
				subject: "fixture:misp"
				kind:    "profile"
			}
			provenance: [profile.task, profile.schema, input.snapshot]
			admissibility: {state: "admitted", authority: ownerPath, basis: [input.snapshot, input.dimension]}
		}
		grain: {keys: ["run", "scope", "source", "observedAt"], unit: "fixture-observation"}
		operations: [
			{kind: "join", joinType: "inner", right: dimensionSource, on: [
				{left: "source", right: "registered_source"},
				{left: "scope", right: "registered_scope"},
			]},
			{kind: "group", keys: grouping.keys},
			{kind: "aggregate", measures: [
				{id: "observations", op: "count"},
				{id: "revisions", op: "count", field: "revision"},
			]},
			{kind: "grain-change", output: grouping},
			{kind: "order", by: [{field: "scope", direction: "asc"}, {field: "source", direction: "asc"}]},
		]
	}
	steps:       request.operations
	outputGrain: grouping
	provenance: {authority: ownerPath, basis: [input.snapshot, input.dimension]}
}
#Result: state.#ProjectionResult & {presentation: "table", viewID: "fixture:release-counts"}

// Project a strict Pydantic result row from the exported column vocabulary.
profile: columns: [
	{name: "scope", type: "string"}, {name: "source", type: "string"},
	{name: "observations", type: "int64"}, {name: "revisions", type: "int64"},
]
