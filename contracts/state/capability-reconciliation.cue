package state

import "list"

// Domains supply concrete operands in a common representation. Agreement describes
// an independently observed value at the pinned baseline. The observed value must
// never be constructed from the desired one.
#CapabilityDisposition: "agreement" | "confirmed-drift" | "missing-evidence" | "inapplicable"

#ComparisonScope: "integrated-policy" | "observed-behavior"

#CapabilityComparison: {
	scope!:            #ComparisonScope
	capability!:       #Slug
	owner!:            #NonEmptyString
	baselineRevision!: #NonEmptyString
	desired!:          _
	observed?:         _
	disposition!:      #CapabilityDisposition
	evidence!:         [...#NonEmptyString]

	if disposition == "agreement" || disposition == "confirmed-drift" {
		observed!: _
		evidence!: [#NonEmptyString, ...#NonEmptyString]
		if (desired == observed) != (disposition == "agreement") {
			_invalid: error("disposition conflicts with independently supplied operands")
		}
	}
	if disposition == "missing-evidence" || disposition == "inapplicable" {
		reason!:   #NonEmptyString
		observed?: _|_
	}
	if disposition == "inapplicable" {
		applicabilityRule!: #NonEmptyString
		evidence!:          [#NonEmptyString, ...#NonEmptyString]
		if !list.Contains(evidence, applicabilityRule) {
			_invalid: error("evidence must reference the rule that excludes this case")
		}
	}
}
