package standards

import (
	"list"
	oss "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_oss_landscapes:ossmonitor"
)

// This leaf selects independent scopes from the existing weekly schedule.
// Source lists, history and comparison semantics stay with the OSS profile.
ids: ["mitre", "nist", "owasp", "oasis-open", "misp"]
#Scopes: S={
	for key in ids {
		(key): oss.#Registration & {id: key}
		_request: true & list.Contains(S[key].requests, "security-standards-\(key)")
	}
}

policy: {
	access: "public-read-only"
	acquisition: ["published-reference", "sealed-watch"]
	reporting:           "aggregate"
	targeting:           false
	intrusiveCollection: false
}
