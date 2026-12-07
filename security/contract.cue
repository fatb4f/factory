package security

import operations "github.com/fatb4f/factory/operations:operations"

// Organizational instance only. Project parent references in project-layout.cue
// determine membership; domain semantics remain with each project's authority.
group: operations.#OrganizationalGroup & {
	id:            "security"
	kind:          "organizational-group"
	title:         "Security"
	logicalParent: "factory"
	depth:         1
	groupFolder:   "security"
	admission: {
		basis: "explicit-user-request"
		evidence: ["https://github.com/fatb4f/factory/issues/332"]
	}
	current: {
		entrypoints: "realized"
		roots: ["security"]
		contracts: ["security/contract.cue", "operations/contract.cue"]
		procedures: ["security/AGENTS.md"]
		reason: "Security groups project homes and Factory navigation without owning a project identity, native Space, registry unit or domain authority."
	}
}
