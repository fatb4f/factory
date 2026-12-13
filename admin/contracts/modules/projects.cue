package modules

import (
	"list"
	"github.com/fatb4f/factory/contracts/state"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

#Capabilities: ["pyproject", "uv-lock", "lock-freshness"]

#Project: {
	id!:        state.#Slug
	root!:      stack.#MemberPath
	resolution: stack.#UvResolutionProfile & {mode: "independent"}
	desired!: {
		pyproject!:       state.#SHA256
		"uv-lock"!:       state.#SHA256
		"lock-freshness": "fresh"
	}
}
#Inventory: {
	projects!:    [#Project, ...#Project]
	_uniqueIDs:   true & list.UniqueItems([for p in projects {p.id}])
	_uniqueRoots: true & list.UniqueItems([for p in projects {p.root}])
}

// Independent package owners, even though a child is physically nested.
// TOML comes from Python Stack and locks from uv. These are reviewed pins.
fixture: #Inventory & {
	projects: [{
		id:   "nested"
		root: "admin/fixtures/nested"
		desired: {
			pyproject: "sha256:1fb84bf6c57495b4bafe711770d95d3bd6a99c36292bd27a634fefd2d6f8eb5e"
			"uv-lock": "sha256:ceba1a61a48cdc68c7e7f9b5d9fa00977b5cb6dcd901271868da161403cf65b0"
		}
	}, {
		id:   "worker"
		root: "admin/fixtures/nested/worker"
		desired: {
			pyproject: "sha256:00d432ce9a196b1afea52bed75e05326afc9ae94e5831519dbd1066af54686b0"
			"uv-lock": "sha256:e7d3b5ddaf942fe7fb7bcfa7dc4c0653c4d5f4a00eccfec5b87975910f6ddb9d"
		}
	}]
}
