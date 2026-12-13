package factory

import (
	"list"
	"github.com/fatb4f/factory/contracts/state"
)

// Validate private workspace bindings against the integrated operations layout.
// Only the private inventory is supplied to this evaluator. Group names and
// candidate registry units cannot satisfy the project reference.
#RegisteredWorkspaceBindingInventory: I=state.#WorkspaceBindingInventory & {
	let admittedProjectIDs = [for id, _ in projectLayout.projects {id}]
	_registered: [for binding in I.bindings {
		admitted: true & list.Contains(admittedProjectIDs, binding.projectID)
	}]
}
