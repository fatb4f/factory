package observatory

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#Pyproject & {
	source: {
		name:           "factory-runtime-observatory"
		version:        "0.1.0"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies: [
			{name: "ibis-framework", version: "12.0.0", selection: kind: "latest-qualified"},
			{name: "rich", version: "15.0.0", selection: kind: "latest-qualified"},
		]
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
