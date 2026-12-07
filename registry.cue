package factory

import unit "github.com/fatb4f/factory/contracts:unit"

units: close({
	"projects.oss-landscapes": unit.#Unit & {
		id:     "projects.oss-landscapes"
		kind:   "project"
		agents: "oss-landscapes/.agents"
	}
	"projects.chatgpt-spaces": unit.#Unit & {
		id:     "projects.chatgpt-spaces"
		kind:   "project"
		agents: "spaces/.agents"
	}
	"projects.biochemical-wearables": unit.#Unit & {
		id:     "projects.biochemical-wearables"
		kind:   "project"
		agents: "projects/biochemical-wearables/.agents"
	}
	"projects.cyber-incidents": unit.#Unit & {
		id:     "projects.cyber-incidents"
		kind:   "project"
		agents: "projects/cyber-incidents/.agents"
	}
	"projects.ctrl": unit.#Unit & {
		id:     "projects.ctrl"
		kind:   "project"
		agents: "projects/ctrl/.agents"
	}
	"projects.epistemic-plant-bootstrap": unit.#Unit & {
		id:     "projects.epistemic-plant-bootstrap"
		kind:   "project"
		agents: "projects/epistemic-plant-bootstrap/.agents"
	}
	"projects.engineering-pocs": unit.#Unit & {
		id:     "projects.engineering-pocs"
		kind:   "project"
		agents: "projects/engineering-pocs/.agents"
	}
	"academic.uqam": unit.#Unit & {
		id:     "academic.uqam"
		kind:   "academic"
		agents: "academic/uqam/.agents"
	}
	"world.engineering-signals": unit.#Unit & {
		id:     "world.engineering-signals"
		kind:   "world"
		agents: "world/engineering-signals/.agents"
	}
	"world.industrial-signals": unit.#Unit & {
		id:     "world.industrial-signals"
		kind:   "world"
		agents: "world/industrial-signals/.agents"
	}
	"world.industrial-constraints": unit.#Unit & {
		id:     "world.industrial-constraints"
		kind:   "world"
		agents: "world/industrial-constraints/.agents"
	}
	"world.canada-clean-energy": unit.#Unit & {
		id:     "world.canada-clean-energy"
		kind:   "world"
		agents: "world/canada-clean-energy/.agents"
	}
	"world.canada-climate-readiness": unit.#Unit & {
		id:     "world.canada-climate-readiness"
		kind:   "world"
		agents: "world/canada-climate-readiness/.agents"
	}
	"world.financial-signals": unit.#Unit & {
		id:     "world.financial-signals"
		kind:   "world"
		agents: "world/financial-signals/.agents"
	}
	"world.resource-allocation": unit.#Unit & {
		id:     "world.resource-allocation"
		kind:   "world"
		agents: "world/resource-allocation/.agents"
	}
	"world.financial-opportunities": unit.#Unit & {
		id:     "world.financial-opportunities"
		kind:   "world"
		agents: "world/financial-opportunities/.agents"
	}
	"personal.gym": unit.#Unit & {
		id:     "personal.gym"
		kind:   "personal"
		agents: "personal/gym/.agents"
	}
	"personal.ivac": unit.#Unit & {
		id:     "personal.ivac"
		kind:   "personal"
		agents: "personal/ivac/.agents"
	}
})

tasks: close({
	"projects.oss-landscapes.upstream-monitor": unit.#Task & {
		id:        "projects.oss-landscapes.upstream-monitor"
		name:      "upstream-monitor"
		unit:      "projects.oss-landscapes"
		authority: "contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue"
		agent:     "oss-landscapes/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"projects.cyber-incidents.upstream-monitor": unit.#Task & {
		id:        "projects.cyber-incidents.upstream-monitor"
		name:      "upstream-monitor"
		unit:      "projects.cyber-incidents"
		authority: "contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"
		agent:     "projects/cyber-incidents/.agents/AGENTS.md"
		enabled:   true
		cadence: frequency: "daily"
	}
	"projects.cyber-incidents.ttp-review": unit.#Task & {
		id:        "projects.cyber-incidents.ttp-review"
		name:      "ttp-review"
		unit:      "projects.cyber-incidents"
		authority: "contracts/workers/upstream-monitor/profiles_cyber_incidents/contract.cue"
		agent:     "projects/cyber-incidents/.agents/ttp-review/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"world.engineering-signals.monitor": unit.#Task & {
		id:        "world.engineering-signals.monitor"
		name:      "monitor"
		unit:      "world.engineering-signals"
		authority: "contracts/world/engineering-signals/contract.cue"
		agent:     "world/engineering-signals/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"world.industrial-signals.monitor": unit.#Task & {
		id:        "world.industrial-signals.monitor"
		name:      "monitor"
		unit:      "world.industrial-signals"
		authority: "contracts/world/industrial-signals/contract.cue"
		agent:     "world/industrial-signals/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"world.industrial-constraints.monitor": unit.#Task & {
		id:        "world.industrial-constraints.monitor"
		name:      "monitor"
		unit:      "world.industrial-constraints"
		authority: "contracts/world/industrial-constraints/contract.cue"
		agent:     "world/industrial-constraints/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"world.canada-clean-energy.monitor": unit.#Task & {
		id:        "world.canada-clean-energy.monitor"
		name:      "monitor"
		unit:      "world.canada-clean-energy"
		authority: "contracts/world/canada-clean-energy/contract.cue"
		agent:     "world/canada-clean-energy/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
	"world.canada-climate-readiness.monitor": unit.#Task & {
		id:        "world.canada-climate-readiness.monitor"
		name:      "monitor"
		unit:      "world.canada-climate-readiness"
		authority: "contracts/world/canada-climate-readiness/contract.cue"
		agent:     "world/canada-climate-readiness/.agents/AGENTS.md"
		enabled:   true
		cadence: {frequency: "weekly", weekday: "monday"}
	}
})

_registryIdentity: [for id, registered in units {
	_value: registered & {id: id}
	if id =~ "^projects\\." {
		_kind: registered & {kind: "project"}
	}
	if id =~ "^academic\\." {
		_kind: registered & {kind: "academic"}
	}
	if id =~ "^world\\." {
		_kind: registered & {kind: "world"}
	}
	if id =~ "^personal\\." {
		_kind: registered & {kind: "personal"}
	}
}]

_taskIdentity: [for id, task in tasks {
	_value: task & {id: id, id: "\(task.unit).\(task.name)"}
	_unit: units[task.unit]
}]
