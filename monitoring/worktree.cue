package monitoring

import state "github.com/fatb4f/factory/contracts/state"

// First project-local consumer. Other monitoring adapters retain their own environments.
worktreeProfile: state.#ProjectWorktreeProfile & {
	project: "monitoring"
	checkout: {
		sparseDirs: ["monitoring", "cue.mod", "contracts/architecture", "contracts/state", "python-stack", ".github/ISSUES", "docs/development"]
		requiredFiles: [
			"AGENTS.md",
			"monitoring/AGENTS.md",
			"monitoring/contract.cue",
			"monitoring/worktree.cue",
			"monitoring/montreal-maker-resources/contract.cue",
			"monitoring/montreal-maker-resources/sources.cue",
			"monitoring/montreal-maker-resources/profile.cue",
			"monitoring/tests/check_montreal_maker_resources.py",
			"cue.mod/module.cue",
			"contracts/state/project-worktree.cue",
			"contracts/state/tracker.cue",
			"python-stack/packaging.cue",
			"python-stack/project_to_toml.py",
			".github/ISSUES/AGENTS.md",
			"docs/development/codex-github-workflow.md",
		]
	}
	environment: projectDirectory: "monitoring/montreal-maker-resources"
}
