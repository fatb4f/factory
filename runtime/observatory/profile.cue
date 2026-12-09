package observatory

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

let retained = {
	kind:      "exception"
	rationale: "Preserve the reviewed direct pins during the packaging migration."
	evidence:  "f49f3ac:.github/workflows/observatory-validation.yml"
}

profile: stack.#Pyproject & {
	source: {
		name:           "factory-runtime-observatory"
		version:        "0.1.0"
		requiresPython: ">=3.12,<3.13"
		build:          null
		dependencies: [
			{name: "ibis-framework", version: "12.0.0", selection: retained},
			{name: "rich", version: "15.0.0", selection: retained},
		]
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
