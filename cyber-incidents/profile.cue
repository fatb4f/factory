package cyberincidents

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#Pyproject & {
	source: {
		name:           "factory-cyber-incidents"
		version:        "0.1.0"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies: [
			{name: "pydantic", version: "2.14.4", selection: kind: "latest-qualified"},
		]
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
