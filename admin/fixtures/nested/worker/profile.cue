package worker

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-admin-sample-worker"
		version:        "0.1.0"
		requiresPython: ">=3.12"
		build:          null
		dependencies:   []
		extras:         {}
		groups:         {}
		scripts:        {}
		entryPoints:    {}
	}
	resolution: mode: "independent"
}
