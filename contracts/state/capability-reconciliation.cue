package state

import (
	"list"
	"time"
)

// Domains supply concrete operands in a common representation. Agreement describes
// an independently observed value at the pinned baseline. The observed value must
// never be constructed from the desired one.
#CapabilityDisposition: "agreement" | "confirmed-drift" | "missing-evidence" | "inapplicable"

#ComparisonScope: "integrated-policy" | "observed-behavior"

#ComparisonPolicyCitation: {
	kind!:     "policy-citation"
	revision!: #NonEmptyString
	ref!:      #NonEmptyString
}

// Consumers resolve the receipt and verify its provenance before using its
// observed value. These fields distinguish it from a reference to desired policy.
#ComparisonBehaviorReceipt: {
	kind!:       "behavior-receipt"
	ref!:        #NonEmptyString
	observer!:   #NonEmptyString
	observedAt!: time.Time
}

#CapabilityComparison: {
	scope!:            #ComparisonScope
	capability!:       #Slug
	owner!:            #NonEmptyString
	baselineRevision!: #NonEmptyString
	desired!:          _
	observed?:         _
	disposition!:      #CapabilityDisposition
	let pinned = baselineRevision
	evidence!: [...((#ComparisonPolicyCitation & {revision!: pinned}) | #ComparisonBehaviorReceipt)]
	let policies = [for e in evidence if e.kind == "policy-citation" {e.ref}]

	if disposition == "agreement" || disposition == "confirmed-drift" {
		observed!: _
		if scope == "integrated-policy" && len(policies) == 0 {
			_invalid: error("an integrated-policy result requires a citation at the compared revision")
		}
		if scope == "observed-behavior" && len([for e in evidence if e.kind == "behavior-receipt" {e}]) == 0 {
			_invalid: error("an observed-behavior result requires an independent observation receipt")
		}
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
		if !list.Contains(policies, applicabilityRule) {
			_invalid: error("evidence must reference the rule that excludes this case")
		}
	}
}
