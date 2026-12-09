package fixture

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-packaging-fixture"
		version:        "0.1.0"
		description:    "Synthetic Factory packaging qualification"
		requiresPython: stack.#ValidationPython
		build: {
			backend:  "flit_core.buildapi"
			requires: [{name: "flit-core", version: "4.2.0", selection: kind: "latest-qualified"}]
		}
		dependencies: [{name: "idna", version: "3.21", selection: kind: "latest-qualified"}]
		extras:       {}
		groups: test:                         [{name: "idna", version: "3.21", selection: kind: "latest-qualified"}]
		scripts: "factory-packaging-fixture": "factory_packaging_fixture:main"
		entryPoints: {}
	}
	resolution: mode: "independent"
}
