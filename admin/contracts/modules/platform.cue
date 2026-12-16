package modules

import (
	"list"
	"strings"
	unit "github.com/fatb4f/factory/contracts:unit"
	"github.com/fatb4f/factory/contracts/state"
	ops "github.com/fatb4f/factory/operations:operations"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

// This interface has separate permissions from the original offline observer.
#Platform: {
	name:     "Factory Next"
	purpose:  "AI-assisted data intelligence platform"
	scope:    "admin"
	commands: ["status", "validate", "worktrees", "github", "conversations", "upkeep"]
	python: {
		pipeline:     stack.pythonStack.pipeline
		owner:        "admin/profile.cue"
		resolution:   "independent"
		dependencies: "stdlib"
		projection:   "admin/factory_admin/generated.py"
		cli:          "admin/factory-admin"
		tests:        "unittest"
		change:       ["review-profile", "project-manifest", "lock", "validate"]
	}
	git: {
		profile: state.#ProjectWorktreeProfile & {
			project: "admin"
			checkout: {
				// The existing telemetry package imports Compute and Operations.
				sparseDirs:    ["admin", "cue.mod", "contracts/state", "python-stack", "operations", "compute", ".github/workflows", ".github/ISSUES"]
				requiredFiles: ["admin/contracts/main.cue", "admin/profile.cue", "admin/pyproject.toml", "admin/uv.lock", "admin/factory-admin"]
			}
			environment: projectDirectory: "admin"
		}
		main:        "persistent-detached"
		integration: "disposable-topic"
		test:        "disposable-detached"
		reconcile:   "fast-forward-only"
		prune:       ["owned", "clean-including-ignored", "integrated", "mirror-current"]
	}
	github: {
		repository: "fatb4f/factory"
		ownerID:    228975495
		codexLogin: "chatgpt-codex-connector[bot]"
		workflows:  [".github/workflows/repository-policy.yml", ".github/workflows/admin-validation.yml", ".github/workflows/contract-validation.yml"]
		identity:   state.trackerProtocol.semanticIdentity
		authority:  "inspect-and-plan"
		codex:      "advisory"
	}
	filing: {
		source:            "~/ChatGPT"
		frequency:         "daily"
		archiveAfterHours: 72
		output:            "admin/.agents/transcripts"
		publish:           false
		delete:            false
	}
	effects: {default: "inspect", explicitApply: ["worktrees", "conversations"], enroll: false, merge: false}
}

// An intake check for a future project. Operations still decides placement and
// actual admission. No project is activated by a valid instance.
#Admission: A={
	id!:             ops.#ProjectID & !="admin"
	root!:           ops.#ProjectPath
	_home:           true & (root == id || strings.HasSuffix(root, "/\(id)"))
	authority!:      "\(root)/contract.cue"
	instructions!:   "\(root)/AGENTS.md"
	evidence!:       ops.#PublicEvidence
	canonicalSpace!: "verified-privately"
	objective!:      string & =~"\\S"
	deliverables!:   [unit.#RepositoryPath, ...unit.#RepositoryPath] & list.UniqueItems
	_scoped:         [for path in deliverables {true & strings.HasPrefix(path, "\(A.root)/")}]
	let Integration = {target!: unit.#RepositoryPath & =~"[.]cue$", via!: string & =~"\\S"}
	integrations!: [Integration, ...Integration] & list.UniqueItems
	dependencies!: [...state.#IssueKey] & list.UniqueItems
	validation!:   [string & =~"\\S", ...string & =~"\\S"] & list.UniqueItems
	runtime!:      "cue" | "python"
	if runtime == "python" {
		profile!:  "\(root)/profile.cue"
		manifest!: "\(root)/pyproject.toml"
		lock!:     "\(root)/uv.lock"
	}
}

adminTracker: state.#GitHubEngineeringIssueProjection & {
	title: "Make Factory Next administration runnable as a locked uv project"
	issue: {
		entity:       {kind: "adapter", id: "admin"}
		work:         {class: "integration", slug: "factory-next"}
		state:        "in-progress"
		priority:     "p0"
		objective:    "Govern the repository with a small, independently locked admin CLI."
		authority:    [{path: #Architecture.entrypoint, role: "semantic"}]
		dependencies: [{key: tracker.issue.key, relation: "consumes"}]
		acceptance: [
			{id: "locked", statement: "Project and generated policy match their CUE owners.", state: "pending"},
			{id: "worktrees", statement: "Git fixtures preserve unintegrated changes.", state: "pending"},
			{id: "governance", statement: "Identity, workflow and admission controls reject invalid evidence.", state: "pending"},
			{id: "filing", statement: "Daily preservation is local, verified and repeatable.", state: "pending"},
		]
	}
}
