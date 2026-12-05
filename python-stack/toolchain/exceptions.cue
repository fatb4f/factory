package toolchain

// Historical replay preserves exact consumer inputs until the owning suite qualifies its replacement.
let historical = {
	ivac: {
		pins:     ["defusedxml==0.7.1", "datamodel-code-generator==0.35.0", "pydantic==2.14.0", "ibis-framework[duckdb]==11.0.0", "duckdb==1.5.6", "pyarrow==26.0.0", "hypothesis==6.151.9"]
		evidence: ["scripts/requirements-ivac-regulatory.txt", "assessment/matrix.json#cells.baseline.checks.ivac", "assessment/modern/matrix.json#full.checks.ivac"]
	}
	spaces: {
		pins:     ["pydantic==2.14.4", "datamodel-code-generator==0.35.0", "black==26.10.1", "isort==6.1.0", "xonsh==0.25.0"]
		evidence: ["scripts/requirements-chatgpt-spaces.txt", "assessment/matrix.json#cells.baseline.checks.spaces", "assessment/modern/matrix.json#full.checks.spaces"]
	}
	validation: {
		pins:     ["CPython 3.12", "CUE v0.16.1", "ubuntu-24.04", "actions/checkout@v4", "actions/setup-python@v5", "cue-lang/setup-cue@v1.0.0"]
		evidence: [".github/workflows/contract-validation.yml", "assessment/matrix.json#cells.baseline"]
	}
	observatory: {
		pins:     ["Temurin 21", "actions/setup-java@v4", "Structurizr 2026.06.28", "ibis-framework==12.0.0", "rich==15.0.0"]
		evidence: [".github/workflows/observatory-validation.yml", "assessment/modern/platform.json"]
	}
	watch: {
		pins:     ["actions/upload-artifact@v4"]
		evidence: [".github/workflows/cyber-incident-watch.yml", "assessment/modern/platform.json"]
	}
}
replayPolicy: #VersionPolicy & {
	target:     "pinned"
	promotion:  defaultPolicy.promotion
	resolution: defaultPolicy.resolution
	exceptions: [
		for consumer, config in historical for pin in config.pins {
			dependency:     pin
			constraint:     pin
			owner:          consumer
			rationale:      "Replay the historical consumer inputs and compare candidate evidence before changing its active selection."
			evidence:       config.evidence
			reviewRequired: true
		},
		{dependency: "pdftotext", constraint: "24.02.0", owner: "ivac", rationale: "The Gazette extraction digest changed with Poppler 26.11.0.", evidence: ["assessment/modern/README.md", "scripts/validate-ivac-regulatory-integration.sh"], reviewRequired: true},
		{dependency: "typeshed", constraint: "e75a39fec6f375f5002d54c5607b44bedc025a4b", owner: "native-binding", rationale: "API facts and the generated binding share a source digest and interpreter target.", evidence: ["assessment/modern/README.md", "assessment/modern/matrix.json#full.checks.native"], reviewRequired: true},
	]
}
