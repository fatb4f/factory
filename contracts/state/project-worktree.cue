package state

import "list"

// This profile owns development checkout mechanics, not project placement,
// package membership, release admission, or private data access.
#ProjectWorktreePath: string & =~"^[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*(/[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*)*$"

#ProjectWorktreeProfile: close({
	apiVersion: "factory.project-worktree/v1"
	project:    #Slug
	baseline:   "cached-origin-main-or-explicit-ancestor"
	publish:    "create-only-first-push"
	checkout: close({
		default: "sparse"
		sparseDirs: [#ProjectWorktreePath & project, ...#ProjectWorktreePath] & list.UniqueItems()
		requiredFiles: [#ProjectWorktreePath, ...#ProjectWorktreePath] & list.UniqueItems()
	})
	environment: close({
		manager:        "uv"
		location:       ".venv"
		requirements:   #ProjectWorktreePath
		qualification?: #WorktreeQualification
	}) | close({
		manager:          "uv"
		location:         ".venv"
		projectDirectory: #ProjectWorktreePath
		pyproject:        "\(projectDirectory)/pyproject.toml"
		lockfile:         "\(projectDirectory)/uv.lock"
	})
})

// Opt-in qualification for independently resolved requirements. A compiled
// closure is not a uv project lock or a workspace membership declaration.
#WorktreeQualification: {
	python:  =~"^[0-9]+[.][0-9]+$"
	closure: #ProjectWorktreePath
	requiredFiles: [#ProjectWorktreePath, ...#ProjectWorktreePath] & list.UniqueItems()
	suites: [#Slug]: #ProjectWorktreePath
	imports: [string, ...string] & list.UniqueItems()
	pydanticMajor: int & >=1
	tools: [#Slug]: string & !=""
}

#WorktreeEnvironmentPlan: {
	apiVersion:    "factory.worktree-environment/v1"
	project:       #Slug
	manager:       "uv"
	location:      ".venv"
	requirements:  #ProjectWorktreePath
	qualification: #WorktreeQualification
}

// The wire shape is projected. Lifecycle implications are checked in CUE.
#WorktreeReceiptFields: {
	apiVersion: "factory.worktree-receipt/v1"
	project:    #Slug
	action:     "provision" | "qualify" | "validate"
	offline:    bool
	revision?:  =~"^([a-f0-9]{40}|[a-f0-9]{64})$"
	inputs?: [string]: =~"^[a-f0-9]{64}$"
	tools: [string]:   string
	python?:      string
	interpreter?: #ProjectWorktreePath
	packages?: [string]: string
	provisioning:  "pending" | "failed" | "ready"
	qualification: "blocked" | "failed" | "passed"
	execution:     "blocked" | "not-requested" | "passed" | "failed"
	suites: [string]: int
	failure?: string & !=""
}
#WorktreeReceipt: R={
	#WorktreeReceiptFields
	if R.qualification == "passed" {
		provisioning: "ready"
		revision!:    string
		inputs!: {plan!: string, manifest!: string, closure!: string, adapter!: string, worktree!: string}
		interpreter!: string
		python!:      string
		packages!: [string]: string
		if R.action == "validate" {
			execution: "passed" | "failed"
			_nonempty: len(R.suites) & >0
		}
		if R.action != "validate" {execution: "not-requested", suites: [string]: _|_}
	}
	if R.qualification != "passed" {execution: "blocked", suites: {} & {[string]: _|_}}
	if R.execution == "failed" {
		_failed: len([for _, code in R.suites if code != 0 {code}]) & >0
	}
	if R.execution == "failed" || R.execution == "blocked" {failure!: string}
	if R.execution == "passed" || R.execution == "not-requested" {failure?: _|_, suites: [string]: 0}
}
