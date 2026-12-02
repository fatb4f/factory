package ivacworkbench

import (
	"list"
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
)

#MatrixRole: "report-item" | "legal-criterion" | "treating-assessment" | "internal-opinion" |
	"formal-decision" | "clinical-assessment" | "research" | "daily-function" | "claimant-account" | "review-question"

// Cross-domain review dimension, not a schedule unit, rating or finding.
#ReintegrationFacet: "education" | "occupation" | "social" | "emotional-regulation" |
	"adaptive-function" | "autonomy" | "reported-alternatives" | "physical-recovery" |
	"substance-use"
#ReintegrationReview: close({
	kind:               "sustainable-reintegration"
	status:             "clinical-hypothesis"
	hypothesis:         string & !=""
	causation:          "unresolved"
	permanence:         "unresolved"
	legalApplicability: "not-determined"
	// Unknowns are dimension-specific and never encoded as zero capacity.
	gaps: [#ReintegrationFacet]: string & !=""
})

#MatrixLink: close({
	role: #MatrixRole
	text: string & !=""
	refs!: [...ivac.#ID]
	// refs preserves citation order. Overrides type individual contextual sources.
	contextualRoles?: [string]: #MatrixRole | "source-record"
	facets?: [#ReintegrationFacet, ...#ReintegrationFacet]
	stance: "documented" | "contrary" | "unresolved" | "population-context"
})

#MatrixItem: close({
	id:     ivac.#ID
	origin: "report-item" | "additional-hypothesis"
	label:  string & !=""
	// Report locator for original items; explicit assessment gap for proposals.
	anchor:         string & !=""
	reintegration?: #ReintegrationReview
	links!: [...#MatrixLink]
})

// Reference IDs and narrative are private and bound to the caller's snapshot.
// List positions preserve the source's order, including unscored manifestations.
#MatrixTransport: close({
	caseID:     ivac.#ID
	snapshotID: ivac.#ID
	rows!: [...#MatrixItem]
})

#ReportReviewMatrix: #MatrixTransport & {
	caseID: _
	rows:   _
	if caseID != "" {
		_uniqueRows: true & list.UniqueItems([for r in rows {r.id}])
		_checks: [for r in rows {
			let sourceItems = [for link in r.links if link.role == "report-item" {link}]
			if r.origin == "report-item" {
				_source: [#MatrixLink & {stance: "documented"}, ...] & sourceItems
			}
			if r.origin == "additional-hypothesis" {
				_source: [] & sourceItems
			}
			if r.reintegration != _|_ {
				_origin: r.origin & "additional-hypothesis"
				// Require gap/readiness coverage for all three participation settings.
				_gaps: [for facet in ["education", "occupation", "social"] {
					true & list.Contains([for key, _ in r.reintegration.gaps {key}], facet)
				}]
			}
			_links: [for link in r.links {
				if link.facets != _|_ {
					_review: true & list.Contains([for key, _ in r {key}], "reintegration")
					_distinctFacets: true & list.UniqueItems(link.facets)
				}
				_distinctRefs: true & list.UniqueItems(link.refs)
				if link.contextualRoles != _|_ {
					_roles: [for id, role in link.contextualRoles {
						_present: [id] & [for ref in link.refs if ref == id {ref}]
						_alternate: role & !=link.role
					}]
					if link.stance != "unresolved" && link.role != "review-question" {
						_primary: [ivac.#ID, ...ivac.#ID] & [for ref in link.refs if link.contextualRoles[ref] == _|_ {ref}]
					}
				}
				if link.stance != "unresolved" && link.role != "review-question" {
					_refs: [ivac.#ID, ...ivac.#ID] & link.refs
				}
				if link.role == "research" {
					_stance: ("population-context" | "contrary" | "unresolved") & link.stance
				}
				if link.stance == "population-context" {_role: "research" & link.role}
				if link.role == "report-item" {_stance: "documented" & link.stance}
				if link.role == "review-question" {_stance: "unresolved" & link.stance}
			}]
		}]
	}
}

sequelaMatrixTransport: matrix: #MatrixTransport
