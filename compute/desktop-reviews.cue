package compute

// A plugin prompt, GitHub triggers and repository rules have different
// consumers. Only the local /review model is projected into Codex TOML.
#DesktopReviews: {
	localModel: {
		storage: "selected-machine"
		key:     "review_model"
		file!:   string
	}
	delivery: {
		storage: "undocumented"
		surface: "Git > Review delivery"
		action:  "verify-in-app"
	}
	plugin: {
		scope:   "review"
		storage: "undocumented"
		surface: "Code Review > Review instructions"
		action:  "verify-in-app"
		preview: #MarkdownPreview & {file: "review-plugin.md"}
	}
	repository: {
		scope:   "review"
		storage: "checkout"
		path!:   string
		preview: #MarkdownPreview & {file: "review-rules.md"}
	}
	automatic: {
		storage:  "hosted-integration"
		surface:  "Codex code review settings"
		controls: ["repository-enablement", "personal-preferences", "review-trigger"]
		action:   "verify-in-app"
	}
}

desktopSettings: reviews: {
	plugin: preview: value: "Prioritize regressions. For each finding, identify the affected line, triggering input, actual result and expected result."
	repository: preview: value: """
		## Code Review Rules

		- Flag projections that change the effective admission decision or overwrite client settings.
		- Flag private bindings in tracked artifacts and tests that treat synthetic fixtures as host evidence.
		"""
}
