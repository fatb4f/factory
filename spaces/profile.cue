package chatgptspaces

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

let retained = {
	kind:      "exception"
	rationale: "Preserve the reviewed direct pins during the packaging migration."
	evidence:  "f49f3ac:scripts/requirements-chatgpt-spaces.txt"
}

profile: stack.#Pyproject & {
	source: {
		name:           "factory-spaces"
		version:        "0.1.0"
		requiresPython: ">=3.12,<3.13"
		build:          null
		dependencies: [
			{name: "pydantic", version: "2.14.4", selection: retained},
			{name: "datamodel-code-generator", version: "0.35.0", selection: retained},
			{name: "black", version: "26.10.1", selection: retained},
			{name: "isort", version: "6.1.0", selection: retained},
			{name: "xonsh", version: "0.25.0", selection: retained},
		]
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
