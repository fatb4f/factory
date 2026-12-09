package ivacworkbench

import ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"

// Published examples guide questions. They have no slot for a case finding,
// an observed result, a diagnosis or a selected legal class.
#ActivityReferences: close({
	sources: [string]: close({title: ivac.#ID, url: string & =~"^https://[^ ]+$"})
	examples: [string]: close({
		sourceID: ivac.#ID
		locator:  ivac.#ID
		topic:    "hand" | "routine" | "orientation" | "finance" | "meds" | "safety" | "breath" | "housing"
		scope:    "annex-I" | "annex-II" | "home-assistance" | "relocation" | "external"
		example:  ivac.#ID
		units: [...ivac.#ID]
		ratings?: close({textDigest: string & =~"^sha256:[a-f0-9]{64}$", offsets: [ivac.#ID, ...ivac.#ID]})
		use: "reference-only"
	})
})

#AssessmentTask: close({
	title: ivac.#ID
	exampleIDs: [...ivac.#ID]
	related?: [string]: "context" | "contrary"
	prompts: [ivac.#ID, ...ivac.#ID]
	gaps: [...ivac.#ID]
})
#ActivitySupport: close({
	provider: "household" | "care-team" | "physician" | "nurse" | "social-worker" | "occupational-therapist" | "other" | "unknown"
	action:   "reminder" | "preparation" | "check" | "supervision" | "direct" | "substitution" | "accompaniment" | "decision-support" | "unspecified"
	status:   "received" | "needed" | "recommended" | "offered" | "declined" | "unknown"
	detail:   ivac.#ID
	minutes?: int & >=0
})
#ActivityMeasure: close({
	metric:    ivac.#ID
	value:     int & >=0
	unit:      "seconds" | "minutes" | "days" | "occurrences" | "metres" | "steps" | "pauses" | "errors" | "percentile" | "repetitions"
	qualifier: "exact" | "approximate" | "minimum" | "maximum"
	context:   ivac.#ID
})

// The map key is the immutable activity ID. Date/period, attribution, degree,
// frequency narrative, assistance narrative and limits resolve from the index.
// Absent quantities are unknown. Do not impute a zero or an unaided outcome.
#ActivityObservation: close({
	taskID:      ivac.#ID
	performance: "independent" | "adapted" | "with-support" | "by-another" | "partial" |
		"unable" | "not-attempted" | "unknown"
	supports: [...#ActivitySupport]
	measures: [...#ActivityMeasure]
	consequence?: ivac.#ID
	side?:        "left" | "right" | "both" | "unspecified"
	context?:     ivac.#ID
	frequency?: close({
		window:        ivac.#ID
		outcome:       "assisted" | "completed" | "interrupted" | "missed" | "unable"
		count:         int & >=0
		opportunities: int & >=1
	})
})
#ActivityComparison: close({
	earlier:  ivac.#ID
	later:    ivac.#ID
	question: ivac.#ID
	alternatives: [ivac.#ID, ...ivac.#ID]
	status: "requires-review"
})
#ActivityAssessmentTransport: close({
	version:  "ivac.activity-assessment/v1"
	baseline: #IndexDigest
	tasks: [string]:        #AssessmentTask
	observations: [string]: #ActivityObservation
	comparisons: [string]:  #ActivityComparison
	adjudication: "not-determined"
})
activityAssessmentTransport: #ActivityAssessmentTransport
