package compute

// Files are proposed snippets for review. The setting's destination never
// determines a filesystem write. The staging adapter accepts flat names only.
#MarkdownPreview: {
	format: "text"
	file:   string & =~"^[a-z][a-z0-9-]*[.]md$"
	value!: string & =~"[^[:space:]]"
}

#DesktopInstructions: {
	chatgpt: {
		scope:   "conversation"
		storage: "account"
		surface: "Personalization > Custom instructions > ChatGPT"
		preview: #MarkdownPreview & {file: "chatgpt-account.md"}
	}
	project: {
		scope:   "conversation"
		storage: "hosted-project"
		surface: "Project settings > Project instructions"
		preview: #MarkdownPreview & {file: "chatgpt-project.md"}
	}
	codex: {
		scope:   "execution"
		storage: "selected-machine"
		path:    "$CODEX_HOME/AGENTS.md"
		preview: #MarkdownPreview & {file: "codex-personal.md"}
	}
	repository: {
		scope:   "execution"
		storage: "checkout"
		path:    "<repository-or-subdirectory>/AGENTS.md"
		preview: #MarkdownPreview & {file: "codex-repository.md"}
	}
}

desktopSettings: instructions: {
	chatgpt: preview: value: "Distinguish proposed changes from verified outcomes. Identify missing evidence."
	project: preview: value: "For Factory work, name the owning CUE contract and the tracked issue. Keep private bindings outside Git."
	codex: preview: value:   "Before editing, check the selected machine, checkout and applicable repository instructions."
	repository: preview: value: """
		## Factory execution

		Work in the issue's isolated checkout. Validate the owning contract before exporting its projections.
		Report the tested revision, tool versions and any skipped checks.
		"""
}
