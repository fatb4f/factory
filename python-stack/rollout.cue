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
		requiresPython: #ValidationPython
		build:          null
		dependencies:   [{name: "pytest", version: "9.2.0", selection: kind: "latest-qualified"}]
		extras:         {}
		groups:         {}
		scripts:        {}
		entryPoints:    {}
	}
	resolution: {mode: "workspace-root", workspace: factoryWorkspace}
}
