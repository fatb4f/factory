package factory

import (
	architecture "github.com/fatb4f/factory/contracts/architecture:architecture"
	standards "github.com/fatb4f/factory/monitoring/security-standards:standards"
)

// The navigation tree is not a new unit registry, scheduler, or domain graph.
let currentTasks = tasks

// Reuse the registered scopes, including their original source and request history.
securityStandards: standards.#Scopes & {
	for key in standards.ids {
		(key): landscapeSchedule.landscapes[key]
	}
}

monitoringCatalog: architecture.#MonitoringCatalog & {
	apiVersion: "factory.monitoring-catalog/v1"
	root: {id: "factory", title: "Factory"}
	branch: {id: "monitoring", title: "Monitoring", parent: "factory"}
	registeredTasks: currentTasks
	leaves: [
		{
			id:           "oss-landscapes"
			title:        "OSS Landscapes"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: [landscapeSchedule.task.id]
			authorities: ["oss-landscapes/contracts/landscape.cue", "python-stack/contract.cue", landscapeSchedule.task.authority]
			procedures: ["oss-landscapes/AGENTS.md", landscapeSchedule.task.agent]
			content: ["oss-landscapes", for id, _ in landscapeSchedule.landscapes {"monitoring/oss-landscapes/\(id)"}]
			tracking: ["https://github.com/fatb4f/factory/issues/152", "https://github.com/fatb4f/factory/issues/235", "https://github.com/fatb4f/factory/issues/239", "https://github.com/fatb4f/factory/issues/312", "https://github.com/fatb4f/factory/issues/349"]
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "security-standards"
			title:        "Security standards"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: [landscapeSchedule.task.id]
			authorities: ["monitoring/security-standards/contract.cue", "oss-landscapes/contracts/landscape.cue", "python-stack/contract.cue", landscapeSchedule.task.authority]
			procedures: [landscapeSchedule.task.agent, "monitoring/security-standards/AGENTS.md", "monitoring/security-standards/README.md"]
			content: ["monitoring/security-standards", for _, scope in securityStandards {"monitoring/security-standards/\(scope.id)"}]
			tracking: ["https://github.com/fatb4f/factory/issues/353"]
			execution: {status: "not-observed", reason: "Weekly registration does not establish hosted execution."}
		},
		{
			id:           "montreal-maker-resources"
			title:        "Montréal maker resources"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["monitoring/montreal-maker-resources/contract.cue"]
			procedures: ["monitoring/montreal-maker-resources/AGENTS.md"]
			content: ["monitoring/montreal-maker-resources"]
			tracking: ["https://github.com/fatb4f/factory/issues/367"]
			execution: {status: "not-observed", reason: "Contract only. No registered runner or hosted schedule."}
		},
		{
			id:           "ctrl-upstreams"
			title:        "ctrl upstream intelligence"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["contracts/workers/upstream-monitor/profiles_ctrl/contract.cue"]
			procedures: ["projects/ctrl/.agents/AGENTS.md"]
			content: ["projects/ctrl/upstream-monitor"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "epistemic-plant"
			title:        "Epistemic Plant upstream intelligence"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["contracts/workers/upstream-monitor/profiles_epistemic_plant_bootstrap/contract.cue"]
			procedures: ["projects/epistemic-plant-bootstrap/.agents/AGENTS.md"]
			content: ["projects/epistemic-plant-bootstrap/upstream-monitor"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "global-cyber-incidents"
			title:        "Global major cyber incidents"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["projects.cyber-incidents.upstream-monitor", "projects.cyber-incidents.ttp-review"]
			authorities: ["contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"]
			procedures: ["projects/cyber-incidents/.agents/AGENTS.md", "projects/cyber-incidents/.agents/ttp-review/AGENTS.md"]
			content: ["projects/cyber-incidents/global-major-cyber"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "canadian-surveillance"
			title:        "Canadian surveillance and privacy"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["projects.cyber-incidents.upstream-monitor", "projects.cyber-incidents.ttp-review"]
			authorities: ["contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"]
			procedures: ["projects/cyber-incidents/.agents/AGENTS.md", "projects/cyber-incidents/.agents/ttp-review/AGENTS.md"]
			content: ["projects/cyber-incidents/canadian-surveillance"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "biochemical-wearables"
			title:        "Biochemical wearables"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["contracts/workers/upstream-monitor/profiles_biochemical_wearables/contract.cue"]
			procedures: ["projects/biochemical-wearables/.agents/AGENTS.md"]
			content: ["projects/biochemical-wearables"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "uqam-catalog"
			title:        "UQAM catalog"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["contracts/academic/uqam/catalog/contract.cue"]
			procedures: ["academic/uqam/.agents/catalog/AGENTS.md"]
			content: ["academic/uqam/catalog"]
			tracking: []
			execution: {status: "not-observed", reason: "Registry configuration does not establish current hosted execution."}
		},
		{
			id:           "engineering-signals"
			title:        "Engineering signals"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["world.engineering-signals.monitor"]
			authorities: ["contracts/world/engineering-signals/contract.cue"]
			procedures: ["world/engineering-signals/.agents/AGENTS.md"]
			content: ["world/engineering-signals"]
			tracking: []
			execution: {
				status:     "observed"
				observedAt: "2026-11-27T15:38:05Z"
				evidence: ["https://github.com/fatb4f/factory/blob/1f6fab241089c0c7943c77dcd60780658bb1e24a/world/engineering-signals/runs/20261127T153805Z/manifest.json"]
			}
		},
		{
			id:           "industrial-signals"
			title:        "Industrial signals"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["world.industrial-signals.monitor"]
			authorities: ["contracts/world/industrial-signals/contract.cue"]
			procedures: ["world/industrial-signals/.agents/AGENTS.md"]
			content: ["world/industrial-signals"]
			tracking: []
			execution: {
				status:     "observed"
				observedAt: "2026-11-27T15:38:05Z"
				evidence: ["https://github.com/fatb4f/factory/blob/1f6fab241089c0c7943c77dcd60780658bb1e24a/world/industrial-signals/runs/20261127T153805Z/manifest.json"]
			}
		},
		{
			id:           "industrial-constraints"
			title:        "Industrial constraints"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["world.industrial-constraints.monitor"]
			authorities: ["contracts/world/industrial-constraints/contract.cue"]
			procedures: ["world/industrial-constraints/.agents/AGENTS.md"]
			content: ["world/industrial-constraints"]
			tracking: []
			execution: {
				status:     "observed"
				observedAt: "2026-11-27T15:38:05Z"
				evidence: ["https://github.com/fatb4f/factory/blob/1f6fab241089c0c7943c77dcd60780658bb1e24a/world/industrial-constraints/runs/20261127T153805Z/manifest.json"]
			}
		},
		{
			id:           "canada-clean-energy"
			title:        "Canada clean energy"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["world.canada-clean-energy.monitor"]
			authorities: ["contracts/world/canada-clean-energy/contract.cue"]
			procedures: ["world/canada-clean-energy/.agents/AGENTS.md"]
			content: ["world/canada-clean-energy"]
			tracking: []
			execution: {
				status:     "observed"
				observedAt: "2026-11-27T15:38:05Z"
				evidence: ["https://github.com/fatb4f/factory/blob/1f6fab241089c0c7943c77dcd60780658bb1e24a/world/canada-clean-energy/runs/20261127T153805Z/manifest.json"]
			}
		},
		{
			id:           "canada-climate-readiness"
			title:        "Canada climate readiness"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "registered"
			taskRefs: ["world.canada-climate-readiness.monitor"]
			authorities: ["contracts/world/canada-climate-readiness/contract.cue"]
			procedures: ["world/canada-climate-readiness/.agents/AGENTS.md"]
			content: ["world/canada-climate-readiness"]
			tracking: []
			execution: {
				status:     "observed"
				observedAt: "2026-11-27T15:38:05Z"
				evidence: ["https://github.com/fatb4f/factory/blob/1f6fab241089c0c7943c77dcd60780658bb1e24a/world/canada-climate-readiness/runs/20261127T153805Z/manifest.json"]
			}
		},
		{
			id:           "financial-signals"
			title:        "Financial signals"
			parent:       "monitoring"
			kind:         "leaf"
			registration: "research-only"
			taskRefs: []
			authorities: ["contracts/world/financial-signals/contract.cue"]
			procedures: ["world/financial-signals/.agents/AGENTS.md"]
			content: ["world/financial-signals"]
			tracking: []
			execution: {status: "not-observed", reason: "Wave-1 research-only target; NLP source contract defined, awaiting initial issuer universe and first run."}
		},
	]
	excludedTasks: []
	coverage: {
		repositoryTasks: {status: "complete", method: "exhaustive", paginationExhausted: true, unresolved: 0}
		externalSurfaces: {
			status:              "not-observed"
			method:              "none"
			paginationExhausted: false
			unresolved:          0
			reason:              "Private ChatGPT Project, Space, conversation and automation inventories are maintained outside this public projection."
		}
	}
	dispositions: []
}
