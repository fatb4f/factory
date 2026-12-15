package modules

// Recommendations remain local, including on a green replay.
#Maintenance: {
	maxAgeSeconds: 3600
	on: {
		agreement:          "retain"
		"confirmed-drift":  "review-owner-projection-and-lock"
		"missing-evidence": "reacquire"
		inapplicable:       "review-applicability"
	}
	onPolicyChange: "review-and-start-new-series"
	scheduling:     "manual-or-ci"
	rollback:       "replay-previous-reviewed-inputs"
}
