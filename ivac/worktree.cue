package ivac

import (
	"strings"
	state "github.com/fatb4f/factory/contracts/state"
)

worktreeProfile: state.#ProjectWorktreeProfile & {
	project: "ivac"
	checkout: {
		sparseDirs: ["ivac", "cue.mod", "contracts", "personal/ivac", "runtime", "scripts", "state", ".github/ISSUES", "docs/development"]
		requiredFiles: [
			"AGENTS.md",
			"ivac/AGENTS.md",
			"ivac/contract.cue",
			"cue.mod/module.cue",
			"contracts/personal/ivac/contract.cue",
			"contracts/state/tracker.cue",
			".github/ISSUES/AGENTS.md",
			"docs/development/codex-github-workflow.md",
			"personal/ivac/AGENTS.md",
			"personal/ivac/.agents/AGENTS.md",
			"runtime/ibis_adapter.py",
			"scripts/requirements-ivac-regulatory.txt",
			"scripts/validate-ivac-regulatory.sh",
		]
	}
	environment: {
		requirements: "scripts/requirements-ivac-regulatory.txt"
		qualification: {
			requiredFiles: [
				"ivac/worktree.cue",
				"contracts/state/project-worktree.cue",
				"scripts/worktree_environment.py",
				"scripts/validate-ivac-regulatory-integration.sh",
				"scripts/validation/regulatory.sh",
				"scripts/validation/integration.sh",
				"ivac/generated/environment.py",
				"ivac/generated/environment.schema.json",
				"scripts/generate_worktree_environment_types.py",
				"scripts/validation/ivac-contracts.sh",
			]
			suites: {
				regulatory:  "scripts/validation/regulatory.sh"
				contracts:   "scripts/validation/ivac-contracts.sh"
				integration: "scripts/validation/integration.sh"
			}
			python:  "3.12"
			closure: "scripts/requirements-ivac-regulatory.lock"
			imports: ["defusedxml", "datamodel_code_generator", "pydantic", "ibis", "duckdb", "pyarrow", "hypothesis", "pytest"]
			pydanticMajor: 2
			tools: {cue: "0.16.1", uv: "0.13.13", pdftotext: "24.02.0"}
		}
	}
}

environmentPlan: state.#WorktreeEnvironmentPlan & {
	project: worktreeProfile.project
	for k, v in worktreeProfile.environment {"\(k)": v}
}

#EnvironmentTransport: {
	plan:    state.#WorktreeEnvironmentPlan
	receipt: state.#WorktreeReceiptFields
}
#EnvironmentReceipt: R={
	state.#WorktreeReceipt
	project: worktreeProfile.project
	suites: close({for k, _ in environmentPlan.qualification.suites {"\(k)"?: int}})
	if R.qualification == "passed" {
		tools: close(environmentPlan.qualification.tools)
		packages!: {pydantic!: =~"^\(environmentPlan.qualification.pydanticMajor)[.]"}
		interpreter: "\(environmentPlan.location)/bin/python3"
		_version:    strings.HasPrefix(R.python, environmentPlan.qualification.python+".") & true
	}
}
