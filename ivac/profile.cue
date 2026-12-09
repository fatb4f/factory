package ivac

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#FactoryMember & {
	source: {
		name:           "factory-ivac"
		version:        "0.1.0"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies: [
			{name: "defusedxml", version: "0.7.1", selection: kind: "latest-qualified"},
			{name: "datamodel-code-generator", extras: ["black", "isort"], version: "0.110.0", selection: kind: "latest-qualified"},
			{name: "pydantic", version: "2.14.4", selection: kind: "latest-qualified"},
			{name: "ibis-framework", version: "12.0.0", extras: ["duckdb"], selection: kind: "latest-qualified"},
			{name: "sqlglot", version: "30.17.0", selection: {
				kind:      "exception"
				rationale: "With Ibis 12, SQLGlot 30.18, 30.19 and 30.39 can omit the view name in DuckDB create_table cleanup."
				evidence:  "https://github.com/fatb4f/factory/issues/419"
			}},
			{name: "duckdb", version: "2.0.1", selection: kind: "latest-qualified"},
			{name: "pyarrow", version: "26.0.1", selection: kind: "latest-qualified"},
			{name: "hypothesis", version: "6.170.36", selection: kind: "latest-qualified"},
		]
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: member: "ivac"
}
