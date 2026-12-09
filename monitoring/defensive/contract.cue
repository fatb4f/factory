package defensive

import (
	"list"
	"time"
	standards "github.com/fatb4f/factory/monitoring/security-standards:standards"
	cyber "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_cyber_incidents:cyberwatch"
	incident "github.com/fatb4f/factory/contracts/projects/cyber-incidents:cyberincidents"
	worker "github.com/fatb4f/factory/contracts/workers/upstream-monitor:upstreammonitor"
)

policy:        standards.policy
taxiiRoot:     "https://attack-taxii.mitre.org/api/v21/"
schemaVersion: "factory.defensive.observations/v1"

// Capture identity and availability retain the owning project's constraints.
#PublicReference: incident.#Acquisition & {
	sources: [string]: {
		kind:      "reference-catalog"
		format:    "stix-2.1" | "misp-json"
		transport: "https"
		locator:   cyber.#URL
	}
	captures: [string]: locator: cyber.#URL
	gaps: []
}

#Observation: {
	entity:     null | (string & =~"^[a-f0-9]{64}$")
	kind:       "release" | "release-channel-check" | "citation" | "reference" | "collection"
	scope:      worker.#NonEmptyString
	source:     worker.#NonEmptyString
	channel:    worker.#NonEmptyString
	revision:   null | worker.#NonEmptyString
	observedAt: time.Time
	run:        worker.#NonEmptyString
	digest:     string & =~"^[a-f0-9]{64}$"
	if kind == "release" || kind == "release-channel-check" {
		_registered: true & list.Contains(standards.ids, scope)
		channel:     "releases"
		source:      cyber.#URL
	}
	if kind == "release" {revision: worker.#NonEmptyString}
	if kind == "citation" {
		scope:    cyber.#Stream
		source:   cyber.#ID
		channel:  cyber.#ID
		revision: worker.#NonEmptyString
	}
	if kind == "reference" {
		entity:   string
		scope:    "oasis-open" | "misp"
		channel:  "stix-2.1" | "misp-json"
		source:   cyber.#URL
		revision: worker.#NonEmptyString
		if scope == "misp" {channel: "misp-json"}
		if scope == "oasis-open" {channel: "stix-2.1"}
	}
	if kind == "collection" {
		entity:   string
		scope:    "mitre"
		channel:  "taxii-2.1"
		source:   "\(taxiiRoot)collections/"
		revision: null
	}
}
#Observations: [...#Observation]
