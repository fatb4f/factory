package term

import operations "github.com/fatb4f/factory/operations:operations"

// docs/workstreams/index.cue records the implementation location as unresolved.
// This entrypoint preserves that uncertainty while providing a canonical home.
qualification: operations.#QualificationHome & {
	projectId: "term"
	scope: requiredEvidence: [
		"A source-backed project brief distinguishing this scope from similarly named terminal tools or workstreams.",
	]
	authority: requiredEvidence: [
		"A verified owning repository, implementation path and narrow contract, or an explicit new-contract admission decision.",
	]
	implementation: requiredEvidence: [
		"A pinned source revision and applicable qualification results that resolve the location gap in the workstream index.",
	]
}
