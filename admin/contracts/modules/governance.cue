package modules

import "github.com/fatb4f/factory/contracts/state"

// Fixed operational envelope. Joining a later observation cannot grant a right.
#Governance: {
	architecture: #Architecture
	resources: {
		report:   "generated-output"
		profile:  "owner-cue"
		manifest: "generated-toml"
		lock:     "uv-owned"
		history:  "private-receipts"
	}
	operations: {
		observe:   {reads: ["profile", "manifest", "lock"], writes: [], creates: [], requiresGates: ["confined", "offline"], requiresWitnesses: ["digests", "lockCheck"]}
		reconcile: {reads: ["history"], writes: [], creates: ["report"], requiresGates: ["complete", "fresh"], requiresWitnesses: ["comparison"]}
	}
	gates:     {confined: "no-symlinks", offline: "no-network", complete: "all-projects", fresh: "time-bounded"}
	witnesses: {digests: "sha256", lockCheck: "uv-lock-check", comparison: "capability-comparison"}
	outputs: report: "stdout"
	effects: {apply: false, enroll: false, publish: false, activate: false}
}

tracker: state.#GitHubEngineeringIssueProjection & {
	title: "Define the admin desired-state reconciliation contract"
	issue: {
		entity:       {kind: "contract", id: "admin"}
		work:         {class: "schema", slug: "desired-state-reconciliation"}
		state:        "in-progress"
		priority:     "p1"
		objective:    "Qualify a read-only control loop for independently resolved nested uv projects."
		authority:    [{path: #Architecture.entrypoint, role: "semantic"}]
		dependencies: [{key: "engineering:contract:workspace-reconciliation:schema:capability-comparison", relation: "consumes"}]
		acceptance: [
			{id: "architecture", statement: "The entry point, module inventory and typed projections agree with the checkout.", state: "pending"},
			{id: "confinement", statement: "Only explicitly inventoried project roots are observed.", state: "pending"},
			{id: "evidence", statement: "Independent measurements and immutable history reproduce each verdict.", state: "pending"},
			{id: "telemetry", statement: "Offline controls reject accidental metric dimensions and fabricated agreement.", state: "pending"},
		]
	}
}
