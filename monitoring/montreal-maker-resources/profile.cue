package montrealmakerresources

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-montreal-maker-resources"
		version:        "0.1.0"
		description:    "Local validation for the Factory Montréal maker resources monitor"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies:   []
		extras:         {}
		groups:         {}
		scripts:        {}
		entryPoints:    {}
	}
	resolution: mode: "independent"
}
