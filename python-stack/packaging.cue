package pythonstack

import "list"

import "strings"

#DistributionName: =~"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$"

// PEP 440 version identifiers, without surrounding whitespace, wildcards or operators.
// https://packaging.python.org/en/latest/specifications/version-specifiers/
#PinVersion: =~(
	#"(?i)^v?([0-9]+!)?[0-9]+(\.[0-9]+)*"# +
		#"([._-]?(alpha|a|beta|b|preview|pre|c|rc)[._-]?[0-9]*)?"# +
		#"(-[0-9]+|[._-]?(post|rev|r)[._-]?[0-9]*)?"# +
		#"([._-]?dev[._-]?[0-9]*)?(\+[a-z0-9]+([._-][a-z0-9]+)*)?$"#) & =~"^[A-Za-z0-9.!+_-]+$"

#DirectPin: {
	name:    #DistributionName
	version: #PinVersion
	selection: {kind: "latest-qualified"} | {
		kind:      "exception"
		rationale: =~"\\S"
		evidence:  =~"\\S"
	}
	requirement: "\(name)==\(version)"
}

#DirectRequirement: #DirectPin | {
	name:    #DistributionName
	version: #PinVersion
	selection: kind: "stable-floor"
	extras: *[] | [...#DistributionName]
	if len(extras) == 0 {requirement: "\(name)>=\(version)"}
	if len(extras) > 0 {requirement: "\(name)[\(strings.Join(extras, ","))]>=\(version)"}
}

#PythonProjectProfile: {
	name:           #DistributionName
	version:        string
	requiresPython: string & !=""
	description?:   string
	build: null | {
		backend:  string
		requires: [...#DirectPin]
	}
	dependencies: [...#DirectRequirement]
	extras: [string]:      [...#DirectPin]
	groups: [string]:      [...#DirectRequirement]
	scripts: [string]:     string
	entryPoints: [string]: {[string]: string}
	if build == null {
		_noScripts:     len(scripts) & 0
		_noEntryPoints: len(entryPoints) & 0
	}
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
		if source.build != null {
			"build-system": {
				"build-backend": source.build.backend
				requires:        [for pin in source.build.requires {pin.requirement}]
			}
		}
		if source.build == null {tool: uv: package: false}
		if len(source.groups) > 0 {
			"dependency-groups": {for name, pins in source.groups {
				"\(name)": [for pin in pins {pin.requirement}]
			}}
		}
		if resolution.indexes != _|_ {tool: uv: index: resolution.indexes}
	}
}
