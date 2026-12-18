package awareness

#FixtureEnvelope: {
	version:      "network-awareness.baseline/v1"
	probeVersion: manifest.version
	profile:      manifest.profile
	collectedAt:  "2026-01-01T00:00:00Z"
	...
}

#FixtureObservation: {
	kind:    "signalDBm"
	probe:   "station"
	subject: "if-2"
	at:      "2026-01-01T00:00:00Z"
	...
}

// The test runner vets each document independently against #Baseline.
acceptance: [
	{
		name:  "four observation states"
		valid: true
		document: #FixtureEnvelope & {
			observations: [
				#FixtureObservation & {status: "known", value: -60},
				#FixtureObservation & {status: "unknown", reason: "not-exposed"},
				#FixtureObservation & {status: "unsupported", reason: "missing-tool"},
				#FixtureObservation & {status: "failed", reason: "timeout"},
			]
		}
	},
	{
		name:  "known requires value"
		valid: false
		document: #FixtureEnvelope & {observations: [#FixtureObservation & {status: "known"}]}
	},
	{
		name:  "known forbids reason"
		valid: false
		document: #FixtureEnvelope & {
			observations: [#FixtureObservation & {status: "known", value: -60, reason: "timeout"}]
		}
	},
	{
		name:  "failed requires reason"
		valid: false
		document: #FixtureEnvelope & {observations: [#FixtureObservation & {status: "failed"}]}
	},
	{
		name:  "failed forbids value"
		valid: false
		document: #FixtureEnvelope & {
			observations: [#FixtureObservation & {status: "failed", reason: "timeout", value: -60}]
		}
	},
	{
		name:  "signal is numeric"
		valid: false
		document: #FixtureEnvelope & {
			observations: [#FixtureObservation & {status: "known", value: "-60"}]
		}
	},
	{
		name:  "known probe must supply this observation kind"
		valid: false
		document: #FixtureEnvelope & {
			observations: [{
				kind:    "signalDBm"
				probe:   "adapter"
				subject: "if-2"
				at:      #FixtureObservation.at
				status:  "known"
				value:   -60
			}]
		}
	},
	{
		name:  "address must be an alias"
		valid: false
		document: #FixtureEnvelope & {
			observations: [{
				kind:    "addresses"
				probe:   "addresses"
				subject: "if-2"
				at:      #FixtureObservation.at
				status:  "known"
				value: [{family: 4, id: "192.0.2.20", prefix: 24}]
			}]
		}
	},
	{
		name:  "prefix must fit address family"
		valid: false
		document: #FixtureEnvelope & {
			observations: [{
				kind:    "addresses"
				probe:   "addresses"
				subject: "if-2"
				at:      #FixtureObservation.at
				status:  "known"
				value: [{family: 4, id: "ip4-1", prefix: 33}]
			}]
		}
	},
	{
		name:  "ownership requires evidence"
		valid: false
		document: #FixtureEnvelope & {
			observations: [{
				kind:    "ipOwner"
				probe:   "ownership"
				subject: "if-2"
				at:      #FixtureObservation.at
				status:  "known"
				value:   "systemd-networkd"
			}]
		}
	},
]
