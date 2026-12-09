package defensive

import (
	"list"
	cyberhome "github.com/fatb4f/factory/cyber-incidents:cyberincidents"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

profile: stack.#Pyproject & {
	source: {
		name:           "factory-monitoring-defensive"
		version:        "0.1.0"
		requiresPython: stack.#ValidationPython
		build:          null
		dependencies: list.Concat([cyberhome.profile.source.dependencies, [
			{name: "stix2", version: "3.0.2", selection: kind: "latest-qualified"},
			{name: "taxii2-client", version: "2.3.0", selection: kind: "latest-qualified"},
			{name: "pymisp", version: "3.0.0", selection: kind: "latest-qualified"},
			{name: "misp-stix", version: "2026.12.7", selection: kind: "latest-qualified"},
			{name: "pyarrow", version: "26.0.1", selection: kind: "latest-qualified"},
			{name: "ibis-framework", version: "12.0.0", extras: ["duckdb"], selection: kind: "latest-qualified"},
			{name: "sqlglot", version: "30.17.0", selection: {
				kind:      "exception"
				rationale: "With Ibis 12, SQLGlot 30.18, 30.19 and 30.39 can omit the view name in DuckDB create_table cleanup."
				evidence:  "https://github.com/fatb4f/factory/issues/419"
			}},
			{name: "duckdb", version: "2.0.1", selection: kind: "latest-qualified"},
			{name: "opentelemetry-api", version: "1.46.1", selection: kind: "latest-qualified"},
			{name: "xonsh", version: "0.25.0", selection: kind: "latest-qualified"},
		]])
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
