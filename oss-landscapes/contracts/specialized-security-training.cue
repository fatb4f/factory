package landscapes

import (
	"list"
	"time"
)

// Public discovery leads only. Recheck catalog, issuer, delivery mode, lab
// counts, kit, AI claims and pricing independently at each observation.
#TrainingID: "specialized-security-training"
trainingScope: {
	id:        #TrainingID
	auditDate: "2026-12-03"
	status:    "unverified-leads"
	benchmarks: {
		"pen-210": {provider: "OffSec", course: "PEN-210", credential: "OSWP", focus: "Wi-Fi"}
		"sec617": {provider: "SANS", course: "SEC617", credential: "GIAC GAWN", focus: "Wi-Fi, BLE, RFID, NFC and SDR"}
		"sec575": {provider: "SANS", course: "SEC575", credential: "GIAC GMOB", focus: "Android and iOS application security"}
		"omse": {provider: "8kSec", course: "Offensive Mobile Reversing", credential: "OMSE", focus: "OS internals and ARM64"}
		"iot-essentials": {provider: "OffSec", course: "IoT Essentials", badge: "learning badge", focus: "firmware and ARM"}
		"sec556": {provider: "SANS", course: "SEC556", focus: "hardware interfaces, firmware, BLE, Zigbee and SDR"}
		"mastg": {provider: "OWASP", guide: "MASTG", focus: "mobile application testing"}
	}
	// Each domain has its own observable outcome. Course attendance, badges
	// and certifications cannot satisfy these criteria.
	criteria: {
		"rf-sdr":   "Reproduce passive spectrum measurements on synthetic samples with stated uncertainty."
		wireless:   "Identify protocol boundaries in sanitized Wi-Fi or BLE fixtures."
		mobile:     "Map an Android or iOS fixture result to a versioned MASTG test and explain OS assumptions."
		iot:        "Reproduce a firmware inventory against a known owned-device fixture."
		automotive: "Compare simulated CAN diagnostics with a documented expected trace."
		uav:        "Validate simulated telemetry against a versioned message schema."
	}
	lab: {
		authorization:           "owned-or-explicitly-authorized"
		environment:             "isolated-offline"
		radio:                   "passive-only"
		vehicleAndUAV:           "simulation-only"
		transmit:                false
		liveTargets:             false
		privateData:             false
		executeDuringMonitoring: false
	}
}

#TrainingText: string & =~"[^[:space:]]"
#TrainingURL:  string & =~"^https://[^/[:space:]]+/[^[:space:]]+$"

// Normalize to whole UTC seconds for comparable evidence windows.
#TrainingEvidence: #Evidence & {url: #TrainingURL, observedAt: time.Time & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"}
#TrainingSources: [#TrainingEvidence, ...#TrainingEvidence]
#TrainingDomain: or([for k, _ in trainingScope.criteria {k}])
#TrainingBenchmark: or([for k, _ in trainingScope.benchmarks {k}])

// A primary document verifies what was published, not a learning outcome.
// Proposals and marketing are insufficient evidence of shipped functionality.
#TrainingClaim: {
	claim:    #TrainingText
	basis:    "verified-observation" | "declared-roadmap" | "inference"
	evidence: #TrainingSources
	if basis == "verified-observation" {
		evidence: [...{kind: "repository" | "release" | "specification" | "advisory" | "benchmark"}]
	}
	if basis == "declared-roadmap" {
		evidence: [...{kind: "proposal" | "issue" | "specification" | "repository"}]
	}
	if basis == "inference" {
		assumptions: #TrainingText
		confidence:  "low" | "medium" | "high"
	}
}

#TrainingOffer: {
	benchmark:  #TrainingBenchmark
	issuer:     #TrainingText
	credential: "certification" | "badge" | "none" | "unknown"
	if credential == "certification" || credential == "badge" {name: #TrainingText}
	if benchmark == "iot-essentials" {credential: "badge" | "none" | "unknown"}
	if benchmark == "mastg" {credential: "none"}
	evidence: #TrainingSources & [...{kind: "specification" | "release"}]
	costs: [...{
		component: "tuition" | "exam" | "kit" | "subscription" | "renewal"
		status:    "quoted" | "included" | "unknown"
		if status == "quoted" {
			amount:   number & >=0
			currency: string & =~"^[A-Z]{3}$"
			delivery: #TrainingText
			region:   #TrainingText
			tax:      "included" | "excluded" | "unknown"
			evidence: #TrainingSources & [...{kind: "specification" | "release"}]
		}
	}]
}

#TrainingTrend: {
	direction: "rising" | "steady" | "declining" | "unknown"
	if direction == "unknown" {reason: #TrainingText}
	if direction != "unknown" {
		metric:        #TrainingText
		previous:      #TrainingEvidence
		current:       #TrainingEvidence
		_ordered:      true & (previous.observedAt < current.observedAt)
		previousValue: number
		currentValue:  number
		delta:         currentValue - previousValue
		if direction == "rising" {delta: >0}
		if direction == "steady" {delta: 0}
		if direction == "declining" {delta: <0}
	}
}

#TrainingAI: {
	status: "unknown" | "marketing" | "planned" | "experimental" | "deployed"
	if status == "unknown" {reason: #TrainingText}
	if status != "unknown" {
		evidence:  #TrainingSources
		mechanism: #TrainingText
		execution: #AIIntegration.execution
		benefit:   #TrainingText
		cost:      #TrainingText
		privacy:   #TrainingText
		license:   #TrainingText
		security:  #TrainingText
	}
	if status == "deployed" {release: #TrainingEvidence & {kind: "release"}}
	if status == "experimental" || status == "deployed" {
		evidence: [...{kind: "repository" | "release" | "benchmark"}]
	}
}

#TrainingAssessment: {
	domains: [#TrainingDomain, ...#TrainingDomain] & list.UniqueItems()
	benchmarks: [...#TrainingBenchmark] & list.UniqueItems()
	maturity: #Development.status
	if maturity == "established" || maturity == "emerging" {
		_observed: true & list.Contains([for f in findings {f.basis}], "verified-observation")
	}
	stage: "proposed" | "merged" | "released" | "production-ready" | "unknown"
	findings: [#TrainingClaim, ...#TrainingClaim]
	if stage == "merged" {merge: #TrainingEvidence & {kind: "repository"}}
	if stage == "released" || stage == "production-ready" {
		release: #TrainingEvidence & {kind: "release"}
	}
	if stage == "production-ready" {qualification: #TrainingEvidence & {kind: "benchmark"}}
	momentum:          #TrainingTrend
	functionalQuality: #TrainingText
	ai: {native: #TrainingAI, plugin: #TrainingAI, development: #TrainingAI, infrastructure: #TrainingAI}
	forecasts: [...{
		#Forecast
		basis:       "inferred"
		claim:       #TrainingText
		evidence:    #TrainingSources
		assumptions: #TrainingText
		scenario:    "baseline" | "accelerated" | "stagnation"
		revisitAt:   #TrainingEvidence.observedAt
		// Revisit after the supporting evidence, preserving forecasts for calibration.
		_future: [for e in evidence {valid: true & (e.observedAt < revisitAt)}]
	}]
	competencies: [_, ...] & [...{
		domain:    #TrainingDomain
		_inScope:  true & list.Contains(domains, domain)
		criterion: trainingScope.criteria[domain]
		status:    "curriculum-only" | "demonstrated" | "gap"
		evidence:  #TrainingSources
		if status == "demonstrated" {
			lab!:               trainingScope.lab
			authorizationBasis: "owned" | "explicit-permission"
			authorizationEvidence: #TrainingEvidence & {kind: "specification" | "benchmark"}
			artifact: #TrainingEvidence & {kind: "benchmark"}
			reproduction: #TrainingText
			result:       #TrainingText
		}
	}]
}

// The sibling assessment preserves the v1 snapshot and its closed wire format.
#TrainingReview: {
	snapshot: #Landscape & {
		id: #TrainingID
		projects: [_, ...] & [...{
			repository: #TrainingURL
			developments: [...{evidence: #TrainingSources}]
			compatibility: #Compatibility & {
				classification: _
				rationale:      #TrainingText
				evidence: [...#TrainingEvidence]
				if classification != "unknown" {evidence: #TrainingSources}
			}
			// Detailed AI and scenarios live in the assessment only.
			ai?: []
			forecasts?: []
		}]
		convergence?: [...{evidence: #TrainingSources}]
	}
	_unique: true & list.UniqueItems([for p in snapshot.projects {p.id}])
	training: {
		version: "1.0.0"
		offers: [...#TrainingOffer]
		// Never silently drop an audit lead or infer an absent offering.
		benchmarkGaps: {[#TrainingBenchmark]: #TrainingText}
		projects: close({for p in snapshot.projects {(p.id): #TrainingAssessment}})
		// Defer completeness checks until a concrete snapshot is supplied.
		if snapshot.observedAt != "" {
			_coverage: [for key, _ in trainingScope.benchmarks {
				reviewed: true & (list.Contains([for o in offers {o.benchmark}], key) !=
					list.Contains([for k, _ in benchmarkGaps {k}], key))
			}]
			_domains: [for d, _ in trainingScope.criteria {
				covered: true & list.Contains([for _, p in projects for c in p.competencies {c.domain}], d)
			}]
		}
	}
}
