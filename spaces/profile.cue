package chatgptspaces

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#Pyproject & {
	source: {
		name:           "factory-spaces"
		version:        "0.1.0"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies: [
			{name: "pydantic", version: "2.14.4", selection: kind: "latest-qualified"},
			{name: "datamodel-code-generator", extras: ["black", "isort"], version: "0.110.0", selection: kind: "latest-qualified"},
			{name: "black", version: "26.12.0", selection: kind: "latest-qualified"},
			{name: "isort", version: "8.0.1", selection: {
				kind:      "exception"
				rationale: "datamodel-code-generator 0.110.0 requires isort below 9 outside Emscripten."
				evidence:  "https://pypi.org/pypi/datamodel-code-generator/0.110.0/json"
			}},
			{name: "xonsh", version: "0.25.0", selection: kind: "latest-qualified"},
		]
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
