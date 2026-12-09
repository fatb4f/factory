package pythonstack

// Workspace membership is explicit. Independent roots own their own locks.
factoryWorkspace: #Workspace & {
	members: ["ivac"]
	exclude: ["spaces", "cyber-incidents", "monitoring/defensive", "runtime/observatory",
		"monitoring/montreal-maker-resources", "python-stack/tests/packaging-fixture"]
}

#FactoryMember: #Pyproject & {
	resolution: {mode: "workspace-member", workspace: factoryWorkspace}
}

factoryRoot: #Pyproject & {
	source: {
		name:           "factory-validation"
		version:        "0.1.0"
		requiresPython: ">=3.12"
		build:          null
		dependencies: [{
			name: "pytest", version: "8.4.2"
			selection: {
				kind:      "exception"
				rationale: "Preserve the existing admission test runner across the two Python jobs."
				evidence:  "f49f3ac:.github/workflows/contract-validation.yml"
			}
		}]
		extras: {}
		groups: {}
		scripts: {}
		entryPoints: {}
	}
	resolution: {mode: "workspace-root", workspace: factoryWorkspace}
}
