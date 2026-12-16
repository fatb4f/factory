package modules

import (
	unit "github.com/fatb4f/factory/contracts:unit"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

// The operating envelope and its implementation layout form one policy.
// Keys are filenames relative to moduleDirectory. CI checks actual membership,
// per-file exports and the entry point against this closed declaration.
#Architecture: {
	apiVersion:      "factory.admin.architecture/v1"
	scope:           "shared-offline-tooling"
	entrypoint:      unit.#RepositoryPath & "admin/contracts/main.cue"
	moduleDirectory: unit.#RepositoryPath & "admin/contracts/modules"
	modules: {
		"platform.cue":     ["#Platform", "#Admission", "adminTracker"]
		"lifecycle.cue":    ["#Daily", "#Delivery"]
		"architecture.cue": ["#Architecture"]
		"ci.cue":           ["#CI"]
		"evidence.cue":     ["#Millis", "#Measurement", "#Observation", "#Sample", "#Assessment"]
		"filing.cue":       ["#Record", "#Filing"]
		"governance.cue":   ["#Governance", "tracker"]
		"monotonic.cue":    ["#EvidencePolicy", "#Entry", "#History", "#Transition"]
		"projects.cue":     ["#Capabilities", "#Project", "#Inventory", "fixture"]
		"projection.cue":   ["#Projection"]
		"telemetry.cue":    ["#AdminMetricAttributes", "#AdminMetrics", "#AdminMetricProjection", "#AdminInferenceMetadata", "telemetry"]
		"upkeep.cue":       ["#Maintenance"]
	}
	pipeline:   stack.pythonStack.pipeline
	projection: #Projection
	ownership: {
		semantics:         stack.pythonStack.contracts.role
		types:             stack.pythonStack.generation.role
		runtime:           stack.pythonStack.runtime.role
		profiles:          [#Platform.python.owner, for p in fixture.projects {"\(p.root)/profile.cue"}]
		manifestProjector: "python-stack/project_to_toml.py"
		lockOwner:         "uv"
		resolution:        "independent"
	}
	reconciliation: {
		desired:           "contract.inventory"
		observation:       "#Sample"
		comparison:        "#Assessment"
		feedback:          "contract.maintenance.on"
		history:           "#Transition"
		proof:             #EvidencePolicy
		historyVisibility: "private"
		onPolicyChange:    #Maintenance.onPolicyChange
	}
	validation: {
		workflow:    ".github/workflows/admin-validation.yml"
		script:      "admin/scripts/ci.sh"
		tests:       "admin/tests"
		permissions: #CI.permissions
		output:      #CI.output
	}
}
