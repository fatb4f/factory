package monitoringnlp

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-monitoring-nlp"
		version:        "0.1.0"
		description:    "Local-first CUE-validated NLP signal and engineering monitoring pipeline"
		requiresPython: ">=3.12"
		build:          null
		dependencies: []
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: mode: "independent"
}
