package engineeringpocs

import (
	"list"
	"time"
)

// Gated NLP-to-engineering-pocs Handoff and Prototype Promotion Contracts.
//
// Preserves projects/engineering-pocs/.agents/AGENTS.md:
//   1. Funding and initiative demand may raise priority weight only, and never
//      substitute for an admitted engineering mechanism and explicit industrial
//      problem evidence.
//   2. NLP pipeline outputs enter engineering-pocs strictly as poc-candidate
//      hypotheses in state "proposed", annotated with material coverage gaps.
//   3. Promotion to "prototype-ready" requires explicit proposition, bounded
//      test, expected learning, falsifiers, an admit decision, and confirmation
//      that no material source-domain coverage gap invalidates the rationale.

#SlugID:    string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#NonBlank:  string & =~"[^[:space:]]"
#HandoffURL: string & =~"^https?://[A-Za-z0-9.-]+(:[0-9]+)?([/?#][^[:space:]<>]*)?$"
#RunID:     string & =~"^[0-9]{8}T[0-9]{6}Z$"
#SHA256:    string & =~"^[a-f0-9]{64}$"

#BoundedTestSpec: close({
	objective:           #NonBlank
	benchScope:          #NonBlank
	successMetrics:      [#NonBlank, ...#NonBlank]
	boundedDurationDays: int & >=1 & <=90
	materialsOrStack:    [#NonBlank, ...#NonBlank]
})

#CoverageGapAnnotation: close({
	gapID:                #SlugID
	sourceDomain:         #NonBlank
	severity:             "material" | "informational"
	description:          #NonBlank
	invalidatesRationale: bool
})

#PriorityBoostSignal: close({
	fundingProgram?:    #NonBlank
	instrument:         #NonBlank
	amountCAD?:         number & >0
	priorityWeightOnly: true
	note:               #NonBlank
})

#AdmittedMechanismEvidence: close({
	summary:        #NonBlank
	surface:        #NonBlank
	technicalStack: [#NonBlank, ...#NonBlank]
	admittedBasis:  "primary-technical-source" | "institutional-pilot-record" | "manufacturer-release"
	evidenceQuotes: [#NonBlank, ...#NonBlank]
	sourceURLs:     [#HandoffURL, ...#HandoffURL]
})

#IndustrialProblemEvidence: close({
	chokePoint:         #NonBlank
	constraintCategory: "physical" | "supply-chain" | "regulatory" | "energy" | "deployment" | "workforce"
	epistemicState:     "observed-bottleneck" | "reported-risk"
	evidenceQuotes:     [#NonBlank, ...#NonBlank]
	sourceURLs:         [#HandoffURL, ...#HandoffURL]
})

// Downstream context stays lightly referenced so hardware/entity planning
// never bloats the monitoring contract boundary.
#DownstreamContextRef: close({
	benchTrackRef?:      #NonBlank
	grantEvidenceNotes?: #NonBlank
})

// Stage 4 entry payload produced by the monitoring NLP pipeline.
// Locked to entryDisposition: "poc-candidate" and pocState: "proposed".
#POCCandidateHandoff: C={
	schemaVersion:             "factory.poc-candidate-handoff/v1"
	candidateID:               #SlugID
	sourceSignalID:            #SlugID
	runID:                     #RunID
	generatedAt:               time.Time
	entryDisposition:          "poc-candidate"
	pocState:                  "proposed"
	priorityScore:             number & >=0 & <=100
	hypothesis:                #POCHypothesis & {state: "proposed"}
	engineeringMechanism:      #AdmittedMechanismEvidence
	industrialProblemEvidence: #IndustrialProblemEvidence
	priorityBoost?:            #PriorityBoostSignal
	coverageGaps:              [...#CoverageGapAnnotation]
	hasMaterialCoverageGap:    bool
	boundedTestDraft?:         #BoundedTestSpec
	downstreamContext?:        #DownstreamContextRef

	_validRunID: time.Parse("20060102T150405Z", C.runID)
	let materialGaps = [for g in C.coverageGaps if g.severity == "material" {g}]
	_materialFlagConsistent: true & (C.hasMaterialCoverageGap == (len(materialGaps) > 0))
	_uniqueGapIDs:           true & list.UniqueItems([for g in C.coverageGaps {g.gapID}])
}

#GatedRejectionRecord: close({
	signalID:    #SlugID
	disposition: "track" | "investigate" | "low-relevance"
	reason:      #NonBlank
})

#POCHandoffBundle: B={
	schemaVersion:                      "factory.poc-handoff-bundle/v1"
	runID:                              #RunID
	generatedAt:                        time.Time
	sourceExtractionSHA256:             #SHA256
	candidates:                         [...#POCCandidateHandoff]
	rejectedForMissingMechanismOrProblem: [...#GatedRejectionRecord]
	coverageGaps:                       [...#CoverageGapAnnotation]

	_validRunID:      time.Parse("20060102T150405Z", B.runID)
	_uniqueCandidates: true & list.UniqueItems([for c in candidates {c.candidateID}])
	_uniqueRejections: true & list.UniqueItems([for r in rejectedForMissingMechanismOrProblem {r.signalID}])
	_sameRun: [for c in candidates {
		runID: c.runID & B.runID
	}]
}

// Explicit promotion gate from proposed -> prototype-ready.
// Cannot be minted automatically by the ingestion/NLP pipeline.
#PrototypeReadyPromotionGate: P={
	schemaVersion:    "factory.poc-prototype-ready-gate/v1"
	candidateID:      #SlugID
	promotedAt:       time.Time
	hypothesis:       #POCHypothesis & {state: "prototype-ready"}
	boundedTest:      #BoundedTestSpec
	coverageGaps:     [...#CoverageGapAnnotation & {invalidatesRationale: false}]
	reviewerDecision: #POCDecision & {hypothesis: P.hypothesis.id, decision: "admit"}
	grantEvidencePackage?: close({
		technicalUncertainty:    #NonBlank
		systematicInvestigation: #NonBlank
		advancementClaim:        #NonBlank
	})

	_uniqueGapIDs: true & list.UniqueItems([for g in P.coverageGaps {g.gapID}])
}
