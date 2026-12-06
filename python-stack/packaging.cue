package pythonstack

import "list"

#DistributionName: =~"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$"

#DirectPin: {
	name:    #DistributionName
	version: =~"^[0-9][A-Za-z0-9.!+_-]*$"
	selection: {kind: "latest-qualified"} | {
		kind:      "exception"
		rationale: =~"\\S"
		evidence:  =~"\\S"
	}
	requirement: "\(name)==\(version)"
}

#PythonProjectProfile: {
	name:           #DistributionName
	version:        string
	requiresPython: string & !=""
	description?:   string
	build: {
		backend:  string
		requires: [...#DirectPin]
	}
	dependencies: [...#DirectPin]
	extras: [string]:      [...#DirectPin]
	groups: [string]:      [...#DirectPin]
	scripts: [string]:     string
	entryPoints: [string]: {[string]: string}
}

#MemberPath: =~"^[a-zA-Z0-9_-]+(/[a-zA-Z0-9_-]+)*$"

#UvResolutionProfile: {
	mode:        *"independent" | "workspace-member"
	environment: ".venv"
	lockfile:    "uv.lock"
	indexes?: [...{
		name: string
		url:  =~"^https://"
	}]
	if mode == "independent" {
		lockOwner: "project"
	}
	if mode == "workspace-member" {
		lockOwner: "workspace"
		member:    #MemberPath
		// The workspace owner supplies the explicit membership declaration.
		workspace: {
			members: [#MemberPath, ...#MemberPath] & list.UniqueItems
		}
		_declared: list.Contains(workspace.members, member) & true
	}
}

// The first adapter intentionally projects only independent profiles.
#IndependentPyproject: {
	source:     #PythonProjectProfile
	resolution: #UvResolutionProfile & {mode: "independent"}
	output: {
		project: {
			name:              source.name
			version:           source.version
			"requires-python": source.requiresPython
			dependencies:      [for pin in source.dependencies {pin.requirement}]
			if source.description != _|_ {description: source.description}
			if len(source.scripts) > 0 {scripts: source.scripts}
			if len(source.entryPoints) > 0 {"entry-points": source.entryPoints}
			if len(source.extras) > 0 {
				"optional-dependencies": {for name, pins in source.extras {
					"\(name)": [for pin in pins {pin.requirement}]
				}}
			}
		}
		"build-system": {
			"build-backend": source.build.backend
			requires:        [for pin in source.build.requires {pin.requirement}]
		}
		if len(source.groups) > 0 {
			"dependency-groups": {for name, pins in source.groups {
				"\(name)": [for pin in pins {pin.requirement}]
			}}
		}
		if resolution.indexes != _|_ {tool: uv: index: resolution.indexes}
	}
}
