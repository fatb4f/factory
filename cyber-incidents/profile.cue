package cyberincidents

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

let retained = {
	kind:      "exception"
	rationale: "Preserve the reviewed direct pins during the packaging migration."
	evidence:  "f49f3ac:projects/cyber-incidents/upstream-monitor/requirements-weekly.txt"
}

profile: stack.#Pyproject & {
	source: {
		name:           "factory-cyber-incidents"
		version:        "0.1.0"
		requiresPython: ">=3.12,<3.13"
		build:          null
		dependencies: [
			{name: "pydantic", version: "2.14.0", selection: retained},
		]
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
