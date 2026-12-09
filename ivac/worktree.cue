package ivac

import state "github.com/fatb4f/factory/contracts/state"

worktreeProfile: state.#ProjectWorktreeProfile & {
	project: "ivac"
	checkout: {
		sparseDirs: ["ivac", "python-stack", "cue.mod", "contracts", "personal/ivac", "runtime", "scripts", "state", ".github/ISSUES", "docs/development"]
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
			"ivac/profile.cue",
			"python-stack/project_to_toml.py",
			"python-stack/packaging.cue",
			"python-stack/rollout.cue",
			"scripts/validate-ivac-regulatory.sh",
		]
	}
	environment: workspaceMember: "ivac"
}
