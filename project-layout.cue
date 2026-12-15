package factory

import (
	"list"
	"strings"
	operations "github.com/fatb4f/factory/operations:operations"
	securityHome "github.com/fatb4f/factory/security:security"
)

let currentUnits = units
let currentTasks = tasks
let admissionEvidence = "https://github.com/fatb4f/factory/issues/318"
let homeAdmissionEvidence = "https://github.com/fatb4f/factory/issues/323"

projectLayout: operations.#ProjectLayout & {
	apiVersion: "factory.project-layout/v2"
	root: {id: "factory", title: "Factory"}
	registryUnits:       currentUnits
	registryTasks:       currentTasks
	nativeBindingPolicy: "one-canonical-space-per-admitted-project"
	nativeBindings:      "private-input-only"
	groups: security: securityHome.group
	projects: {
		spaces: {
			id:            "spaces"
			title:         "ChatGPT Spaces integration"
			logicalParent: "factory"
			depth:         1
			projectPath:   "spaces"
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
			projectPath:   "python-stack"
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
		observatory: {
			id:            "observatory"
			title:         "Factory Observatory"
			logicalParent: "factory"
			depth:         1
			projectPath:   "observatory"
			admission: {basis: "explicit-user-request", evidence: ["https://github.com/fatb4f/factory/issues/443"]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["observatory"]
				contracts: ["observatory/contract.cue", "contracts/state/workbook.cue", "contracts/state/introspection.cue"]
				procedures: ["observatory/AGENTS.md", "observatory/validate-v1.sh", "observatory/validate-inspector-experience.sh"]
				reason: "The canonical home owns workbook and inspector qualification. It composes the shared semantic contracts and the Industrial Signals reference workbook."
			}
		}
		monitoring: {
			id:            "monitoring"
			title:         "Monitoring"
			logicalParent: monitoringCatalog.branch.parent
			depth:         1
			projectPath:   "monitoring"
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
			projectPath:   "oss-landscapes"
			admission: {basis: "explicit-user-request", evidence: [admissionEvidence]}
			unitRefs: ["projects.oss-landscapes"]
			current: {
				entrypoints: "realized"
				roots: ["oss-landscapes"]
				contracts: ["oss-landscapes/contract.cue", "oss-landscapes/contracts/landscape.cue"]
				procedures: ["oss-landscapes/AGENTS.md", "oss-landscapes/.agents/AGENTS.md"]
				reason: "The colocated entrypoint delegates to the existing landscape contract; selected monitor profiles keep their authority."
			}
		}
		operations: {
			id:            "operations"
			title:         "Factory operations"
			logicalParent: "factory"
			depth:         1
			projectPath:   "operations"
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
		"cyber-incidents": {
			id:            "cyber-incidents"
			title:         "Cyber Incidents"
			logicalParent: monitoringCatalog.branch.id
			depth:         2
			projectPath:   "cyber-incidents"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: ["projects.cyber-incidents"]
			current: {
				entrypoints: "realized"
				roots: ["cyber-incidents"]
				contracts: ["cyber-incidents/contract.cue", "contracts/projects/cyber-incidents/acquisition.cue", "contracts/projects/cyber-incidents/incident.cue", "contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"]
				procedures: ["cyber-incidents/AGENTS.md", "projects/cyber-incidents/.agents/AGENTS.md"]
				reason: "Canonical entrypoints delegate to existing incident and watch authorities; implementation, registry paths and immutable runs remain under projects/cyber-incidents."
			}
		}
		ivac: {
			id:            "ivac"
			title:         "IVAC"
			logicalParent: "factory"
			depth:         1
			projectPath:   "ivac"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: ["personal.ivac"]
			current: {
				entrypoints: "realized"
				roots: ["ivac"]
				contracts: ["ivac/contract.cue", "contracts/personal/ivac/contract.cue"]
				procedures: ["ivac/AGENTS.md", "personal/ivac/AGENTS.md", "personal/ivac/.agents/AGENTS.md"]
				reason: "Canonical entrypoints delegate to the existing IVAC package and task router; domain implementation and evidence paths remain unchanged."
			}
		}
		gym: {
			id:            "gym"
			title:         "Gym"
			logicalParent: "factory"
			depth:         1
			projectPath:   "gym"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: ["personal.gym"]
			current: {
				entrypoints: "realized"
				roots: ["gym"]
				contracts: ["gym/contract.cue", "contracts/personal/gym/contract.cue"]
				procedures: ["gym/AGENTS.md", "personal/gym/.agents/AGENTS.md"]
				reason: "Canonical entrypoints delegate to existing Gym semantics and the active local workflow; programming, implementation and capture paths remain under their current owners."
			}
		}
		opsec: {
			id:            "opsec"
			title:         "Opsec"
			logicalParent: "security"
			depth:         2
			projectPath:   "security/opsec"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["security/opsec"]
				contracts: ["security/opsec/contract.cue", "projects/opsec/opsec_operational_root.cue", "projects/opsec/phase_02_observe.cue"]
				procedures: ["security/opsec/AGENTS.md"]
				reason: "The canonical home is grouped under Security and delegates to the manual operational contract in projects/opsec; independent UAV research and draft qualification boundaries remain separate."
			}
		}
		compute: {
			id:            "compute"
			title:         "Compute"
			logicalParent: "factory"
			depth:         1
			projectPath:   "compute"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["compute"]
				contracts: ["compute/contract.cue", "compute/harness-review.cue", "operations/contract.cue"]
				procedures: ["compute/AGENTS.md"]
				reason: "Compute records its active domain boundary and the disposition of its bounded harness proposal. Operations owns organizational placement."
			}
		}
		mobile: {
			id:            "mobile"
			title:         "Mobile"
			logicalParent: "security"
			depth:         2
			projectPath:   "security/mobile"
			admission: {basis: "explicit-user-request", evidence: [homeAdmissionEvidence]}
			unitRefs: []
			current: {
				entrypoints: "realized"
				roots: ["security/mobile"]
				contracts: ["security/mobile/contract.cue", "operations/contract.cue"]
				procedures: ["security/mobile/AGENTS.md"]
				reason: "Qualification entrypoints are grouped under Security; domain scope, semantic authority and implementation remain unresolved. Existing device integration notes remain evidence to qualify."
			}
		}
	}
	let admittedUnits = [for _, project in projects for id in project.unitRefs {id}]
	candidates: [for id, u in currentUnits if !list.Contains(admittedUnits, id) {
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
