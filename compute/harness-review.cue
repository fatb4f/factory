package compute

admission: {
	issueKey:     "engineering:project:compute:qualification:domain-admission"
	repository:   "fatb4f/factory"
	baseline:     "72f188b492d8fa0d55ff21b27b23b6adb92f5cf6"
	disposition:  "accepted"
	reviewReason: "Review at 222d4c15bce9137e36d44992d7c5ba50e19d1c0d confirms that Compute has contracts and tests only. A single offline profile can establish release identity and check instruction drift without host access or taking over shared packaging or monitoring. The pinned findings retain their original baseline."
	findings: {
		implementation:    "absent-from-inspected-compute-tree"
		runtime:           "unverified"
		clientConsumption: "unverified"
	}
	sources: {
		pythonInstructions: {path: "python-stack/AGENTS.md", blob: "2a1b57bdbc791f1314b8f111d84407f7226d45c3"}
		layoutChecks:       {path: "operations/tests/check_layout.py", blob: "a7074ac9e65a8ac8c33b9b54c57c91a77ef84e5a"}
		compute:            {path: "compute/contract.cue", blob: "54f72ba2ba483668334e028309c3804481dd71c9"}
		instructions:       {path: "compute/AGENTS.md", blob: "8c82fc360aa53f6545a3e8766b5bfec7f9f1593e"}
		operations:         {path: "operations/contract.cue", blob: "5908d66878039bbadf072ff045d78a941dfc13fa"}
		layout:             {path: "project-layout.cue", blob: "480f769bd9698f07a9574ff0b39ee812413e8dfa"}
		pythonStack:        {path: "python-stack/contract.cue", blob: "0f0e4ef89f901e679a75bc88d6d910cb9d69772a"}
		monitoring:         {path: "monitoring/contract.cue", blob: "c7effd09275286176753f0b31e605e7289994071"}
		pythonPackaging:    {path: "python-stack/packaging.cue", blob: "4cbdacedd6afdc4eea645b6a2db211574f54f576"}
		packagingTopology:  {path: "python-stack/packaging-topology.md", blob: "17f374b67ea964226a941e0ad998a1029e783310"}
		monitoringWorktree: {path: "monitoring/worktree.cue", blob: "8d358a950cc2f2aa537266406e7c82fe0bc25af4"}
		montrealProfile:    {path: "monitoring/montreal-maker-resources/profile.cue", blob: "f7bda18e063ed344ba74f290da58c1d9b57654e5"}
		spaces:             {path: "spaces/contract.cue", blob: "29e04ab36dc41c9a59024f2b658ded107999d47b"}
		generator:          {path: "spaces/generate_types.py", blob: "e0b102c146f6118f0ed94e32c297c48ccdbb7a28"}
		shell:              {path: "scripts/spaces.xsh", blob: "dc3e16196e82c2faf9e59962729ecbcee96981df"}
		nativeBinding:      {path: "runtime/native_binding.py", blob: "66cb2c2c736de0bfc7b108fa926d9a70c771263e"}
		worktree:           {path: "scripts/create-task-worktree.sh", blob: "f7a52ef38ed26c68d2dd1b79e2bb4e70945bfba5"}
		access:             {path: "docs/development/pixel-chromebook/README.md", blob: "b1a491666bc8cb7cec71e25522d09ac8a3787806"}
	}
	scope: {
		owner:      "Compute owns the offline model of one runtime profile, release identity, lifecycle requests, observations, receipts and harness-specific instruction projection."
		outcome:    "Model one user-owned runtime and project deterministic instructions. A future read-only observer is scoped to readiness, progress, restart and shutdown."
		exclusions: "Exclude installation, runtime execution, service activation, client pairing, workspace enrollment, infrastructure monitoring, host policy, private bindings and consumer workloads. Runtime effects require a separate reviewed decision under #340."
		neighbors: {
			pythonStack: "Shared compatibility and packaging contracts. Each project owns its pins and workload semantics. The synthetic uv fixture does not admit or qualify Compute."
			monitoring:  "Monitoring retains catalog and worktree profile ownership. The independent Montréal environment is not a Compute package or runtime."
			hardware:    "#342 qualifies the native baseline and hardware policy."
			operations:  "Operations owns project placement and reconciliation."
			engineering: "Root engineering owns repository and task-worktree procedure."
			dispatcher:  "The dispatcher owns task selection and scheduling."
			spaces:      "Spaces owns its current plan-only delivery boundary."
		}
		next: "After integration and closure of #326, a separate follow-up issue must define authority, prerequisites and acceptance criteria to qualify one manual profile and deterministic ChatGPT and Codex instruction views with source and output drift checks."
	}
}

harnessReview: {
	[!="architecture"]: error("only architecture belongs in harnessReview")
	architecture: {
		baseline:             admission.baseline
		status:               "proposed"
		repositoryDelta:      "The historical baseline contains shared packaging and the independent Montréal environment. The reviewed tree adds Compute admission contracts and regression tests. Runtime implementation remains absent."
		offlineQualification: "Use generated Pydantic request types, deterministic pytest cases, and bounded Hypothesis strategies checked against CUE. Qualify hypothesis-jsonschema for structural generation."
		consumers: {
			managedEquivalence: "#337 consumes the prepared runtime and baseline receipt."
			topology:           "#338 identifies placement and runtime boundaries."
		}
		issueKey: "engineering:project:compute:architecture:harness-preimplementation-review"
		evidence: "Issue #340 review packet and the pinned SSH access workflow in docs/development/pixel-chromebook/README.md. These technology proposals are inputs, not the disposition tracked in #340."
		capabilities: [string]: #TechnologyReview
		capabilities: {
			hostSystemd: {
				decision:     "adopt"
				reason:       "Preserve native boot and login."
				owner:        "Host operator"
				prerequisite: "Native login"
				acceptance:   "PID 1 is systemd and the ordinary login succeeds after shutdown."
			}
			userUnit: {
				decision:     "adopt"
				reason:       "Use the systemd user manager for workload supervision and ordering."
				owner:        "Compute"
				prerequisite: "Reachable user manager"
				acceptance:   "Manual start yields one unprivileged invocation. A crashed worker restarts under systemd, stale samples fail readiness, stop empties the workload cgroup and a failed replacement restores the known-good release."
			}
			s6: {
				decision:     "reject"
				reason:       "The systemd user manager owns worker supervision and ordering."
				owner:        "Compute"
				prerequisite: "Reachable systemd user manager"
				acceptance:   "The reference profile contains only systemd supervision dependencies."
			}
			uv: {
				decision:     "adopt"
				reason:       "Prepare a versioned offline release."
				owner:        "Compute"
				prerequisite: "Pinned inputs and prefetched dependencies"
				acceptance:   "The installed release starts offline without the source worktree. With services stopped and Xonsh absent, the prepared interpreter and CLI load the same typed Python API and report the selected release without starting services."
			}
			uvRun: {
				decision:     "conditional"
				reason:       "Select uv run for the pilot's typed Python entry points."
				owner:        "Compute"
				prerequisite: "Prepared project-owned offline release"
				acceptance:   "From a native shell, uv run executes the pinned release offline. Missing declared inputs fail without downloading dependencies."
			}
			xonsh: {
				decision:     "defer"
				reason:       "The prepared Python API and CLI cover the initial operator tasks. Interactive Python use is optional."
				owner:        "Compute"
				prerequisite: "Identify a concrete operator task and a measurable benefit to test against the Python API or CLI."
				acceptance:   "Demonstrate the benefit on the same task and release. Removing the optional client leaves startup, operator access and native recovery intact."
			}
			policy: {
				decision:     "conditional"
				reason:       "Evaluate operational authorization before enabling effects."
				owner:        "Compute"
				prerequisite: "Accepted admission and offline model qualification"
				acceptance:   "CUE policy exports deterministic JSON for generated Pydantic types and an in-memory PyCasbin adapter. The policy bundle pins the enforcement model. Independent matrix outcomes agree and denials cause zero backend calls."
			}
			controlPath: {
				decision:     "adopt"
				reason:       "Qualify each transition before host execution."
				owner:        "Compute"
				prerequisite: "Accepted admission and generated request types"
				acceptance:   "Offline tests cover validation, verified identity, authorization, pure planning, precondition revalidation, recording backend, postcondition checks and typed receipts."
			}
			conch: {
				decision:     "defer"
				reason:       "Verify remote access to the same runtime."
				owner:        "Device operator"
				prerequisite: "Working local runtime and existing authenticated route"
				acceptance:   "Reconnect with local login open and observe the same invocation plus newer evidence."
			}
			loginActivation: {
				decision:     "defer"
				reason:       "Qualify manual recovery first."
				owner:        "Compute"
				prerequisite: "Manual shutdown and rollback pass"
				acceptance:   "A fresh user manager starts the selected release on login."
			}
			preLogin: {
				decision:     "defer"
				reason:       "Requires pre-login manager and filesystem availability."
				owner:        "Host operator"
				prerequisite: "Qualified login activation and approved host profile"
				acceptance:   "A cold boot produces fresh readiness before interactive login."
			}
			finalLogout: {
				decision:     "defer"
				reason:       "Session lifetime depends on host policy."
				owner:        "Host operator"
				prerequisite: "Approved session policy"
				acceptance:   "A final logout and subsequent login preserve the expected invocation."
			}
			replaceSystemd: {
				decision:     "reject"
				reason:       "Workload delegation only requires a user unit."
				owner:        "Compute"
				prerequisite: "Native host baseline"
				acceptance:   "The implementation preserves the native init and login path."
			}
		}
	}
}

#TechnologyReview: {
	decision:     "adopt" | "conditional" | "defer" | "reject"
	reason:       string & !=""
	owner:        string & !=""
	prerequisite: string & !=""
	acceptance:   string & !=""
}
