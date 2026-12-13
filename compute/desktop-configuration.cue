package compute

#DesktopConfiguration: {
	user: {
		storage: "selected-machine"
		path:    "$CODEX_HOME/config.toml"
		preview: {
			file:   "codex-user.toml"
			format: "toml"
			value: {
				approval_policy!: "on-request"
				review_model!:    string & =~"^[a-zA-Z0-9][a-zA-Z0-9._-]*$"
			}
		}
	}
	project: {
		storage: "trusted-checkout"
		path:    "<project>/.codex/config.toml"
		preview: {
			file:   "codex-project.toml"
			format: "toml"
			value: project_doc_max_bytes!: int & >0
		}
	}
	localEnvironment: {
		storage: "checkout"
		folder:  "<project>/.codex/"
		surface: "Local environments"
		action:  "inspect-generated-file"
	}
}

// Synthetic values exercise native TOML. They imply no account entitlement.
desktopSettings: configuration: {
	user: preview: value: {
		approval_policy: "on-request"
		review_model:    "gpt-6.2-sol"
	}
	project: preview: value: project_doc_max_bytes: 32768
}

#DesktopWorktrees: {
	checkout: {
		storage:     "repository-host"
		defaultRoot: "$CODEX_HOME/worktrees"
	}
	preferences: {
		storage:  "undocumented"
		surface:  "Worktrees"
		action:   "verify-in-app"
		controls: ["root", "automatic-cleanup", "retention-limit"]
	}
}
