package compute

import operations "github.com/fatb4f/factory/operations:operations"

// This owns organizational qualification only. No Compute domain implementation
// or semantic authority has been admitted by this entrypoint.
qualification: operations.#QualificationHome & {
	projectId: "compute"
	scope: requiredEvidence: [
		"A reviewed statement of the bounded outcomes and exclusions for this project.",
		"Evidence establishing whether shared Python tooling or infrastructure monitoring belongs to this project.",
	]
	authority: requiredEvidence: [
		"The current owning repository and narrow contract, or an explicit decision that a new domain contract is required.",
	]
	implementation: requiredEvidence: [
		"Verified implementation paths, revisions and qualification results, or an explicit record that no implementation exists.",
	]
}
