package modules

// Exports literal tool versions and data. No arbitrary shell command dispatch.
#CI: {
	tools:  {cue: "0.18.0", uv: "0.13.13", python: ">=3.12"}
	stages: ["vet", "verify-projection", "measure", "replay", "negative-controls"]
	permissions: contents: "read"
	statuses:    {agreement: 0, drift: 1, incomplete: 2}
	output:      "aggregate-only"
	fixtureRoot: "admin/fixtures/nested"
}
