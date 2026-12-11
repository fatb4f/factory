package toolchain

tools: [string]: #Tool
tools: {
	cue:     {owner: "python-stack", upstream: sources.cue.repository, policy: "latest-qualified-stable"}
	cpython: {owner: "python-stack", upstream: sources.cpython.repository, policy: "latest-qualified-stable"}
	poppler: {owner: "ivac", upstream: "https://poppler.freedesktop.org", policy: "compatibility-pin", constraint: "24.02.0", requalify: "Gazette extraction fixture equivalence"}
}
tools: "bash":                     {owner: "consuming-profile", upstream: "https://gnu.org/software/bash", policy: "consumer-constraint"}
tools: "casbin":                   {owner: "consuming-profile", upstream: "https://pypi.org/project/casbin/", policy: "consumer-constraint"}
tools: "collector":                {owner: "consuming-profile", upstream: "https://github.com/open-telemetry/opentelemetry-collector", policy: "consumer-constraint"}
tools: "coreutils":                {owner: "consuming-profile", upstream: "https://gnu.org/software/coreutils", policy: "consumer-constraint"}
tools: "datamodel-code-generator": {owner: "consuming-profile", upstream: "https://pypi.org/project/datamodel-code-generator/", policy: "consumer-constraint"}
tools: "duckdb":                   {owner: "consuming-profile", upstream: "https://pypi.org/project/duckdb/", policy: "consumer-constraint"}
tools: "git":                      {owner: "consuming-profile", upstream: "https://git-scm.com", policy: "consumer-constraint"}
tools: "hypothesis":               {owner: "consuming-profile", upstream: "https://pypi.org/project/hypothesis/", policy: "consumer-constraint"}
tools: "hypothesis-jsonschema":    {owner: "consuming-profile", upstream: "https://pypi.org/project/hypothesis-jsonschema/", policy: "consumer-constraint"}
tools: "ibis-framework":           {owner: "consuming-profile", upstream: "https://pypi.org/project/ibis-framework/", policy: "consumer-constraint"}
tools: "jq":                       {owner: "consuming-profile", upstream: "https://jqlang.org", policy: "consumer-constraint"}
tools: "opentelemetry-sdk":        {owner: "consuming-profile", upstream: "https://pypi.org/project/opentelemetry-sdk/", policy: "consumer-constraint"}
tools: "pyarrow":                  {owner: "consuming-profile", upstream: "https://pypi.org/project/pyarrow/", policy: "consumer-constraint"}
tools: "pydantic":                 {owner: "consuming-profile", upstream: "https://pypi.org/project/pydantic/", policy: "consumer-constraint"}
tools: "pytest":                   {owner: "consuming-profile", upstream: "https://pypi.org/project/pytest/", policy: "consumer-constraint"}
tools: "ruff":                     {owner: "consuming-profile", upstream: "https://pypi.org/project/ruff/", policy: "latest-qualified-stable"}
tools: "s6":                       {owner: "compute-proposal", upstream: "https://skarnet.org/software/s6", policy: "consumer-constraint"}
tools: "s6-rc":                    {owner: "compute-proposal", upstream: "https://skarnet.org/software/s6-rc", policy: "consumer-constraint"}
tools: "systemd":                  {owner: "compute-proposal", upstream: "https://systemd.io", policy: "consumer-constraint"}
tools: "ty":                       {owner: "consuming-profile", upstream: "https://pypi.org/project/ty/", policy: "latest-qualified-stable"}
tools: "uv":                       {owner: "consuming-profile", upstream: "https://pypi.org/project/uv/", policy: "latest-qualified-stable"}
tools: "weaver":                   {owner: "consuming-profile", upstream: "https://github.com/open-telemetry/weaver", policy: "consumer-constraint"}
tools: "xonsh":                    {owner: "consuming-profile", upstream: "https://pypi.org/project/xonsh/", policy: "latest-qualified-stable"}
profiles: [string]:                [...or([for k, _ in tools {k}])]
profiles: bootstrap:               ["cue", "git", "bash", "coreutils", "jq"]
profiles: development:             ["cpython", "uv", "xonsh", "ruff", "ty"]
profiles: validationRuntime:       ["cpython", "uv"]
profiles: projection:              ["cue", "pydantic", "datamodel-code-generator"]
profiles: qualification:           ["pytest", "hypothesis", "hypothesis-jsonschema"]
profiles: authorization:           ["casbin"]
profiles: compute:                 ["systemd", "s6", "s6-rc", "cpython"]
profiles: observability:           ["opentelemetry-sdk", "collector", "weaver"]
profiles: analytics:               ["pyarrow", "ibis-framework", "duckdb"]
profiles: ivac:                    ["poppler"]

// Compose roles by union so a shared tool appears only once.
compositions: [string]: [...or([for k, _ in profiles {k}])]
compositions: {
	validation:      ["bootstrap", "validationRuntime", "projection", "ivac"]
	proposedCompute: ["bootstrap", "compute", "authorization"]
}
memberships: {for name, roles in compositions {
	(name): {for role in roles {for tool in profiles[role] {(tool): true}}}
}}

developmentSources: {for name in profiles.development if name != "cpython" {
	(name): {source: tools[name].upstream, metadata: "https://pypi.org/pypi/\(name)/json"}
}}
#DevelopmentDiscovery: {
	observedAt: #Text
	packages: {for name, _ in developmentSources {
		(name): {
			observation: #Observation & {source: name, channel: "stable", status: "resolved", version: =~"^[0-9]+([.][0-9]+)*$"}
			sdist:       {source: =~"^https://files[.]pythonhosted[.]org/", digest: #Digest}
		}
	}}
}
