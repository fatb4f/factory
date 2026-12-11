package ivac

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

#Floor: stack.#DirectRequirement & {selection: kind: "stable-floor"}
profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-ivac"
		version:        "0.1.0"
		description:    "IVAC evidence review and regulatory corpus tooling"
		requiresPython: ">=3.12,<3.13"
		build:          null
		dependencies: [
			#Floor & {name: "defusedxml", version: "0.7.1"},
			#Floor & {name: "pydantic", version: "2.14.4"},
			#Floor & {name: "ibis-framework", extras: ["duckdb"], version: "12.0.0"},
			#Floor & {name: "duckdb", version: "2.0.1"},
			#Floor & {name: "pyarrow", version: "26.0.1"},
			{name: "sqlglot", version: "30.17.0", selection: {kind: "exception", rationale: "Preserve valid DuckDB cleanup SQL during Ibis table creation", evidence: "https://github.com/fatb4f/factory/pull/420"}},
		]
		groups: {
			generators: [{name: "datamodel-code-generator", version: "0.35.0", selection: {kind: "exception", rationale: "Retain the generator used for committed IVAC transports", evidence: "scripts/requirements-ivac-regulatory.txt"}}]
			dev:        [#Floor & {name: "pytest", version: "9.2.0"}, #Floor & {name: "hypothesis", version: "6.173.0"}]
		}
		scripts:     {}
		entryPoints: {}
		extras:      {}
	}
	resolution: mode: "independent"
}
