package mobile

import operations "github.com/fatb4f/factory/operations:operations"

// Organizational qualification is distinct from a domain or platform design.
qualification: operations.#QualificationHome & {
	projectId: "mobile"
	scope: requiredEvidence: [
		"A reviewed statement of this project's intended outcomes and exclusions.",
	]
	authority: requiredEvidence: [
		"The owning repository and narrow domain contract, established from source evidence rather than a matching device or platform name.",
	]
	implementation: requiredEvidence: [
		"Verified implementation and validation evidence, including a decision on whether existing device integration notes belong to this project.",
	]
}
