package governanceproject

import stack "github.com/fatb4f/factory/python-stack:pythonstack"

profile: stack.#IndependentPyproject & {
	source: {
		name:           "factory-github-governance"
		version:        "0.1.0"
		description:    "Report GitHub governance evidence at a pull request head"
		requiresPython: ">=3.12"
		build: {
			backend: "uv_build"
			requires: [{name: "uv_build", version: "0.13.13", selection: {
				kind: "exception", rationale: "Match Factory's qualified uv builder.", evidence: ".github/workflows/contract-validation.yml"
			}}]
		}
		dependencies: [{name: "cyclopts", version: "5.7.5", selection: {kind: "latest-qualified"}}]
		groups: dev: [{name: "datamodel-code-generator", version: "0.35.0", selection: {
			kind: "exception", rationale: "Preserve the Factory handoff type projection.", evidence: "scripts/requirements-ivac-regulatory.lock"
		}}]
		extras: {}
		scripts: "factory-github-governance": "factory_github_governance.cli:main"
		entryPoints: {}
	}
	resolution: {mode: "independent", environment: ".venv", lockfile: "uv.lock"}
}
