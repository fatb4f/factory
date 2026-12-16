package adminprofile

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

// Independent virtual project. No backend, shared resolution or installation.
profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-admin"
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
