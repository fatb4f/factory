package montrealmakerresources

import "list"

#ID:          string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#Text:        string & !=""
#URL:         string & =~"^https://[^[:space:]]+$"
#UnixSeconds: int & >=0
#Activity:    "tour" | "open-night" | "workshop" | "repair-cafe" | "hackathon" | "meetup" | "maker-market"
#Source: {
	url:       #URL
	kind:      "calendar" | "announcements" | "access"
	authority: "organizer" | "municipality"
}
#Provider: {
	name: #Text
	kind: "makerspace" | "hackerspace" | "repair-network" | "library-fab-lab" | "workshop-provider"
	sources: [#Source, ...#Source]
	_uniqueURLs: true & list.UniqueItems([for source in sources {source.url}])
}

#Watch: {
	apiVersion: "factory.montreal-maker-resources/v1"
	scope: {
		city:     "Montréal"
		timezone: "America/Toronto"
		languages: ["fr", "en"]
	}
	acquisition: {
		recommendedCadence: "daily"
		lookAheadDays:      21
		discovery: ["Montréal makerspaces", "ateliers partagés", "fab labs municipaux", "hackerspaces", "cafés réparation", "outillothèques"]
	}
	delivery: {
		firstBaseline: "manual-review"
		onNoChange:    "suppress"
		onIncomplete:  "report-coverage-gap"
	}
	providers: [#ID]: #Provider
}

#Evidence: {
	url:       #URL
	authority: "organizer" | "municipality" | "organizer-linked-registration"
	checkedAt: #UnixSeconds
	if authority == "organizer-linked-registration" {
		linkedFrom: #URL
	}
}

// Only dated occurrences and confirmed venue-access records enter the baseline.
// Link aliases and mutable dates are not part of the occurrence identity.
#Finding: {
	provider: #ID
	localID:  #ID
	id:       "\(provider)/\(localID)"
	title:    #Text
	venue:    #Text
	evidence: #Evidence
	kind:     "occurrence" | "venue-access"
	if kind == "occurrence" {
		activity:             #Activity
		status:               "scheduled" | "cancelled" | "postponed" | "sold-out"
		startsAt:             #UnixSeconds
		endsAt?:              #UnixSeconds & >startsAt
		registrationDeadline: (*null | #UnixSeconds & <=startsAt)
		registrationURL?:     #URL
	}
	admission: "drop-in" | "registration" | "membership" | "unknown"
	cost:      "free" | "donation" | "paid" | "unknown"
	priceCAD?: number & >=0
	prerequisites?: [...#Text]
	equipment?: [...#Text]
	accessibility?: #Text
	language?:      "fr" | "en" | "bilingual" | "unknown"
	// Adapter fingerprints normalized actionable facts only, never timestamps
	// of acquisition, source aliases, arbitrary copy changes or evidence URLs.
	fingerprint: string & =~"^[0-9a-f]{64}$"
}

#Run: {
	asOf: #UnixSeconds
	baseline: null | {[string]: #Finding}
	coverage: {
		for key, _ in watch.providers {
			(key): {
				status: "complete" | "partial" | "blocked"
				if status != "complete" {reason: #Text}
			}
		}
	}
	findings: [...#Finding]
	_uniqueFindings: true & list.UniqueItems([for finding in findings {finding.id}])
	_validFindings: [for finding in findings {
		provider:  watch.providers[finding.provider].name
		checkedAt: finding.evidence.checkedAt & <=asOf
	}]
	coverageGaps: [for key, record in coverage if record.status != "complete" {key}]
	_prior: {[string]: #Finding}
	if baseline != null {_prior: baseline}
	if baseline == null {_prior: {}}
	_baselineIDs: [for key, prev in _prior {prev.id & key}]
	_baselineEvidence: [for _, prev in _prior {prev.evidence.checkedAt & <=asOf}]
	_until: asOf + watch.acquisition.lookAheadDays*86400
	// A missing listing is never a cancellation. A reschedule beyond the
	// horizon may still matter if the original date was in range.
	_candidates: [for f in findings {
		finding:    f
		canCompare: bool
		canBeNew:   bool
		if f.kind == "venue-access" {
			canCompare: true
			canBeNew:   true
		}
		if f.kind == "occurrence" {
			let within = f.startsAt >= asOf && f.startsAt <= _until
			let wasWithin = list.Contains([for key, old in _prior
				if key == f.id if old.kind == "occurrence" {old.startsAt >= asOf && old.startsAt <= _until}], true)
			canCompare: within || wasWithin
			canBeNew: within && f.status == "scheduled" && list.Contains([
				f.registrationDeadline == null,
				if f.registrationDeadline != null {f.registrationDeadline >= asOf},
			], true)
		}
	}]
	changes: list.Concat([
		[for c in _candidates if baseline != null if !list.Contains(_baselineIDs, c.finding.id) if c.canBeNew {
			{id: c.finding.id, type: "new"}
		}],
		[for c in _candidates if c.canCompare if list.Contains(_baselineIDs, c.finding.id)
			if _prior[c.finding.id].fingerprint != c.finding.fingerprint {
				{id: c.finding.id, type: "changed"}
			}],
	])
	decision: "baseline" | "notify" | "coverage-gap" | "quiet"
	if len(changes) > 0 {decision: "notify"}
	if len(changes) == 0 && len(coverageGaps) > 0 {decision: "coverage-gap"}
	if len(changes) == 0 && len(coverageGaps) == 0 && baseline == null {decision: "baseline"}
	if len(changes) == 0 && len(coverageGaps) == 0 && baseline != null {decision: "quiet"}
}
