package compute

import operations "github.com/fatb4f/factory/operations:operations"

// Retain the qualification boundary and evidence requirements from the inspected baseline.
qualification: operations.#QualificationHome & {
	projectId: "compute"
	scope: requiredEvidence: [
		"A reviewed statement of the bounded outcomes and exclusions for this project.",
		"Evidence establishing whether shared Python tooling or infrastructure monitoring belongs to this project.",
	]
	authority: requiredEvidence: [
		"The current owning repository and narrow contract, or an explicit decision that a new domain contract is required.",
	]
	implementation: requiredEvidence: [
		"Verified implementation paths, revisions and qualification results, or an explicit record that no implementation exists.",
	]
}

// Active entrypoint in this revision. Change this binding and the reviewed
// disposition together in the candidate submitted for integration.
domain: candidateAuthority

#BoundedAuthority: {
	projectId!:  "compute"
	kind!:       "bounded-harness"
	entrypoint!: "compute/contract.cue"
	domainWork!: "offline-contracts-and-instruction-projection"
}

// Only the offline portion of the proposed harness is admitted.
candidateAuthority: #BoundedAuthority & {
	projectId:  "compute"
	kind:       "bounded-harness"
	entrypoint: "compute/contract.cue"
	domainWork: "offline-contracts-and-instruction-projection"
}

#Source: {
	path!: string
	blob!: string & =~"^[0-9a-f]{40}$"
}

#AdmissionDecision: {
	issueKey!:        "engineering:project:compute:qualification:domain-admission"
	repository!:      "fatb4f/factory"
	baseline!:        string & =~"^[0-9a-f]{40}$"
	disposition!:     "proposed" | "scope-accepted-authority-pending" | "accepted" | "deferred" | "rejected"
	activeAuthority!: (operations.#QualificationHome & {projectId: "compute"}) | #BoundedAuthority
	if disposition == "accepted" {
		activeAuthority!: #BoundedAuthority
	}
	if disposition != "accepted" {
		activeAuthority!: operations.#QualificationHome
	}
	reviewReason!: string & !=""
	scope!: {
		owner!:      string & !=""
		outcome!:    string & !=""
		exclusions!: string & !=""
		neighbors!: {
			pythonStack!: string & !=""
			monitoring!:  string & !=""
			hardware!:    string & !=""
			operations!:  string & !=""
			engineering!: string & !=""
			dispatcher!:  string & !=""
			spaces!:      string & !=""
		}
		next!: string & !=""
	}
	findings!: {
		implementation!:    "absent-from-inspected-compute-tree"
		runtime!:           "unverified"
		clientConsumption!: "unverified"
	}
	sources!: {
		pythonInstructions!: #Source & {path!: "python-stack/AGENTS.md"}
		layoutChecks!:       #Source & {path!: "operations/tests/check_layout.py"}
		compute!:            #Source & {path!: "compute/contract.cue"}
		instructions!:       #Source & {path!: "compute/AGENTS.md"}
		operations!:         #Source & {path!: "operations/contract.cue"}
		layout!:             #Source & {path!: "project-layout.cue"}
		pythonStack!:        #Source & {path!: "python-stack/contract.cue"}
		monitoring!:         #Source & {path!: "monitoring/contract.cue"}
		pythonPackaging!:    #Source & {path!: "python-stack/packaging.cue"}
		packagingTopology!:  #Source & {path!: "python-stack/packaging-topology.md"}
		monitoringWorktree!: #Source & {path!: "monitoring/worktree.cue"}
		montrealProfile!:    #Source & {path!: "monitoring/montreal-maker-resources/profile.cue"}
		spaces!:             #Source & {path!: "spaces/contract.cue"}
		generator!:          #Source & {path!: "spaces/generate_types.py"}
		shell!:              #Source & {path!: "scripts/spaces.xsh"}
		nativeBinding!:      #Source & {path!: "runtime/native_binding.py"}
		worktree!:           #Source & {path!: "scripts/create-task-worktree.sh"}
		access!:             #Source & {path!: "docs/development/pixel-chromebook/README.md"}
	}
}

admission: #AdmissionDecision & {
	activeAuthority: domain
}

// A public qualification fixture. Read the effective boundary from this
// package even when evaluating a candidate change to the admission decision.
#DesktopSettings: {
	schema: "factory.compute.desktop-settings/v1"
	mode:   "preview-only"
	compute: {
		disposition: admission.disposition
		domainWork:  domain.domainWork
	}
	instructions:  #DesktopInstructions
	configuration: #DesktopConfiguration
	worktrees:     #DesktopWorktrees
	reviews: #DesktopReviews & {
		localModel: file: configuration.user.preview.file
		repository: path: instructions.repository.path
	}
}

// Fragments supply the example values. No native identifiers or receipts.
desktopSettings: #DesktopSettings
