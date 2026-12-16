package admin

import "github.com/fatb4f/factory/admin/contracts/modules"

// External consumers use this package. The implementation package never
// imports its parent. The only plan serialized by the adapters is contract.
#Contract: {
	apiVersion:    "factory.admin/v1"
	platform:      #Platform
	adminIssue:    adminTracker
	governance:    #Governance
	maintenance:   #Maintenance
	ci:            #CI
	inventory:     fixture
	capabilities:  #Capabilities
	evidence:      #EvidencePolicy
	observability: telemetry
	comparison:    "contracts/state/capability-reconciliation.cue#CapabilityComparison"
	reference:     {repository: "fatb4f/lattice", revision: "4148dc1a2d1adfa0782e93e89ea402ce41c56d35"}
}
contract: #Contract

// Keep validation and the operational projections on the same public package.
#Architecture:           modules.#Architecture
#Projection:             modules.#Projection
#Governance:             modules.#Governance
#Maintenance:            modules.#Maintenance
#CI:                     modules.#CI
#Capabilities:           modules.#Capabilities
#Project:                modules.#Project
#Inventory:              modules.#Inventory
#Millis:                 modules.#Millis
#Measurement:            modules.#Measurement
#Observation:            modules.#Observation
#Sample:                 modules.#Sample
#Assessment:             modules.#Assessment
#EvidencePolicy:         modules.#EvidencePolicy
#Entry:                  modules.#Entry
#History:                modules.#History
#Transition:             modules.#Transition
#Record:                 modules.#Record
#Filing:                 modules.#Filing
#AdminMetricAttributes:  modules.#AdminMetricAttributes
#AdminMetrics:           modules.#AdminMetrics
#AdminMetricProjection:  modules.#AdminMetricProjection
#AdminInferenceMetadata: modules.#AdminInferenceMetadata

fixture:   modules.fixture
telemetry: modules.telemetry
tracker:   modules.tracker

#Platform:    modules.#Platform
#Admission:   modules.#Admission
#Daily:       modules.#Daily
#Delivery:    modules.#Delivery
adminTracker: modules.adminTracker
