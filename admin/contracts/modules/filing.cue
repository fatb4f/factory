package modules

import (
	"list"
	"github.com/fatb4f/factory/contracts/state"
)

// Opaque, private record digests replace native IDs in the check. Never commit
// a real instance. A category is not a native project membership assertion.
#Record: {
	subject!:  state.#SHA256
	content!:  state.#SHA256
	category!: state.#Slug
	status!:   "kept" | "archived"
}
#Filing: {
	categories!: [state.#Slug, ...state.#Slug] & list.UniqueItems
	source!:     [#Record, ...#Record]
	filed!:      [#Record, ...#Record]
	_unique:     true & list.UniqueItems([for s in source {s.subject}])
	_sameSize:   true & (len(source) == len(filed))
	_matched: [for s in source {
		declared:  true & list.Contains(categories, s.category)
		preserved: true & list.Contains(filed, s)
	}]
}
