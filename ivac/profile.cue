package ivac

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

let retained = {
	kind:      "exception"
	rationale: "Preserve the reviewed direct pins during the packaging migration."
	evidence:  "f49f3ac:scripts/requirements-ivac-regulatory.txt"
}

profile: stack.#FactoryMember & {
	source: {
		name:           "factory-ivac"
		version:        "0.1.0"
		requiresPython: ">=3.12"
		build:          null
		dependencies: [
			{name: "defusedxml", version: "0.7.1", selection: retained},
			{name: "datamodel-code-generator", version: "0.35.0", selection: retained},
			{name: "pydantic", version: "2.14.0", selection: retained},
			{name: "ibis-framework", version: "11.0.0", extras: ["duckdb"], selection: retained},
			{name: "duckdb", version: "1.5.6", selection: retained},
			{name: "pyarrow", version: "26.0.0", selection: retained},
			{name: "hypothesis", version: "6.151.9", selection: retained},
		]
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: member: "ivac"
}
