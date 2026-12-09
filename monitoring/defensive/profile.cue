package defensive

import (
	"list"
	cyberhome "github.com/fatb4f/factory/cyber-incidents:cyberincidents"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

let retained = {
	kind:      "exception"
	rationale: "Preserve the reviewed direct pins during the packaging migration."
	evidence:  "f49f3ac:monitoring/defensive/requirements.txt"
}

profile: stack.#Pyproject & {
	source: {
		name:           "factory-monitoring-defensive"
		version:        "0.1.0"
		requiresPython: ">=3.12,<3.13"
		build:          null
		dependencies: list.Concat([cyberhome.profile.source.dependencies, [
			{name: "stix2", version: "3.0.2", selection: retained},
			{name: "taxii2-client", version: "2.3.0", selection: retained},
			{name: "pymisp", version: "3.0.0", selection: retained},
			{name: "misp-stix", version: "2026.11.27", selection: retained},
			{name: "pyarrow", version: "26.0.0", selection: retained},
			{name: "ibis-framework", version: "11.0.0", extras: ["duckdb"], selection: retained},
			{name: "duckdb", version: "1.5.6", selection: retained},
			{name: "opentelemetry-api", version: "1.46.1", selection: retained},
			{name: "xonsh", version: "0.25.0", selection: retained},
		]])
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: {mode: "independent"}
}
