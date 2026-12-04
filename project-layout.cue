package factory

import (
	"strings"
	operations "github.com/fatb4f/factory/operations:operations"
)

let currentUnits = units
let currentTasks = tasks
let admissionEvidence = "https://github.com/fatb4f/factory/issues/318"

projectLayout: operations.#ProjectLayout & {
	apiVersion: "factory.project-layout/v1"
	root: {id: "factory", title: "Factory"}
	registryUnits:       currentUnits
	registryTasks:       currentTasks
	nativeBindingPolicy: "one-canonical-space-per-admitted-project"
	nativeBindings:      "private-input-only"
	projects: {
		spaces: {
			id:            "spaces"
			title:         "ChatGPT Spaces integration"
			logicalParent: "factory"
			depth:         1
			rootFolder:    "spaces"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: ["projects.chatgpt-spaces"]
			current: {
				entrypoints: "realized"
				roots: ["spaces"]
				contracts: ["spaces/contract.cue"]
				procedures: ["spaces/AGENTS.md", "spaces/.agents/AGENTS.md"]
				reason: "The canonical top-level home contains the existing contract, adapter, generated types and task dispatcher; registry identity and plan-only qualification remain unchanged."
			}
		}
		"python-stack": {
			id:            "python-stack"
			title:         "Python stack"
			logicalParent: "factory"
			depth:         1
			rootFolder:    "python-stack"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["python-stack"]
				contracts: ["python-stack/contract.cue"]
				procedures: ["python-stack/AGENTS.md"]
				reason: "The shared compatibility profile has its own top-level home; domain semantics and runtime dependency pins retain their narrower owners."
			}
		}
		monitoring: {
			id:            "monitoring"
			title:         "Monitoring"
			logicalParent: monitoringCatalog.branch.parent
			depth:         1
			rootFolder:    "monitoring"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["monitoring"]
				contracts: ["monitoring/contract.cue", "contracts/architecture/monitoring-catalog.cue"]
				procedures: ["monitoring/AGENTS.md"]
				reason: "The colocated entrypoint delegates to the narrower architecture catalog; domain authority was not relocated."
			}
		}
		"oss-landscapes": {
			id:            "oss-landscapes"
			title:         "OSS Landscapes"
			logicalParent: monitoringCatalog.leaves[0].parent
			depth:         2
			rootFolder:    "oss-landscapes"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["oss-landscapes"]
				contracts: ["oss-landscapes/contract.cue", "oss-landscapes/contracts/landscape.cue"]
				procedures: ["oss-landscapes/AGENTS.md"]
				reason: "The colocated entrypoint delegates to the existing landscape contract; selected monitor profiles keep their authority."
			}
		}
		operations: {
			id:            "operations"
			title:         "Factory operations"
			logicalParent: "factory"
			depth:         1
			rootFolder:    "operations"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["operations"]
				contracts: ["operations/contract.cue", "operations/private-bindings.cue"]
				procedures: ["operations/AGENTS.md"]
				reason: "Cross-Factory layout and reconciliation only; schedules and task-native outcomes remain with the registry and task owners."
			}
		}
	}
	candidates: [for id, u in currentUnits if id != "projects.chatgpt-spaces" {
		unitId:      id
		currentRoot: strings.TrimSuffix(u.agents, "/.agents")
		status:      "candidate"
		reason:      "Registered unit awaiting explicit project admission; its name does not establish a native ChatGPT Project or Space binding."
	}]
	coverage: {
		repositoryUnits: {status: "complete", method: "exhaustive", paginationExhausted: true, unresolved: 0, total: len(currentUnits)}
		chatgptProjects: {status: "not-observed", method: "none", paginationExhausted: false, unresolved: 0, total: null, reason: "Native Project census is not part of the public repository projection."}
		chatgptSpaces: {status: "not-observed", method: "none", paginationExhausted: false, unresolved: 0, total: null, reason: "Private Space observations and binding receipts remain outside Git."}
	}
}
