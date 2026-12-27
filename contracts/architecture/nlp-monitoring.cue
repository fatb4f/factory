package architecture

import (
	"list"
	"time"
	unit "github.com/fatb4f/factory/contracts:unit"
)

// NLP Signal & Engineering Monitoring Pipeline Contracts
//
// Authority boundary:
//   - Stage 1 (#IngestionBatch / #RawEventRecord): source-qualified raw items
//     with provenance and SHA-256 digests so coverage gaps are measurable.
//   - Stage 2 (#NLPExtractionBundle / #NLPSignalRecord): deduplicated clusters,
//     leaf/theme routing, structured entities, funding priority weight,
//     engineering mechanisms, reality constraints, choke points, and verbatim
//     character-offset evidence spans.
//   - Stage 3 (#CoverageGapReport & CUE validation): fail-closed validation;
//     ungrounded or funding-only records cannot enter POC candidacy.
//   - Stage 4 handoff semantics live in contracts/projects/engineering-pocs/handoff.cue.

#HTTPURL:        string & =~"^https?://[A-Za-z0-9.-]+(:[0-9]+)?([/?#][^[:space:]<>]*)?$"
#SHA256Hex:      string & =~"^[a-f0-9]{64}$"
#NLPRunID:       string & =~"^[0-9]{8}T[0-9]{6}Z$"
#ISODay:         string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
#TimestampOrDay: time.Time | #ISODay

#ActivationWave: "wave-1" | "wave-2" | "deferred"

#Wave1LeafID:
	"industrial-signals" |
	"industrial-constraints" |
	"engineering-signals" |
	"canada-clean-energy" |
	"canada-climate-readiness" |
	"financial-signals"

#SourceDomainCategory:
	"government-policy" |
	"financial-business" |
	"engineering-industrial"

#PriorityTheme:
	"ai" |
	"climate-readiness" |
	"clean-energy" |
	"electronics-repurposing" |
	"r-and-d" |
	"grid-power" |
	"advanced-packaging" |
	"critical-minerals"

#SourceConnectorKind:
	"json-feed" |
	"atom-rss" |
	"csv-bulk" |
	"html-announcement" |
	"world-manifest" |
	"fixture-bundle"

#AdmissionRole:
	"primary-record" |
	"asserted-event" |
	"measurement" |
	"discovery-only"

#AdmittedEvidenceBasis:
	"primary-technical-source" |
	"institutional-pilot-record" |
	"manufacturer-release"

#EngineeringSurfaceTag:
	"power-systems" |
	"power-electronics" |
	"semiconductors" |
	"advanced-packaging" |
	"thermal-management" |
	"energy-storage" |
	"grid-control" |
	"materials" |
	"manufacturing-process" |
	"cleanrooms" |
	"compute-infrastructure" |
	"sensing-controls" |
	"electronics-repurposing"

#SourceSpec: close({
	id:            #CatalogID
	title:         #CatalogText
	category:      #SourceDomainCategory
	targetLeaves:  [#CatalogID, ...#CatalogID]
	connector:     #SourceConnectorKind
	publisher:     #CatalogText
	channel:       #CatalogID
	sourceDomain:  unit.#UnitID | "monitoring.montreal-maker-resources"
	baseURL:       #HTTPURL
	admissionRole: #AdmissionRole
	enabled:       bool
	themes:        [#PriorityTheme, ...#PriorityTheme]
	notes?:        #CatalogText
	_uniqueLeaves: true & list.UniqueItems(targetLeaves)
	_uniqueThemes: true & list.UniqueItems(themes)
})

#LeafActivationEntry: close({
	leafID:            #CatalogID
	wave:              #ActivationWave
	category:          #SourceDomainCategory | "security-defensive" | "specialized-research"
	rationale:         #CatalogText
	sourceIDs:         [...#CatalogID]
	pocHandoffAllowed: bool
	if wave == "wave-1" {
		leafID: #Wave1LeafID
	}
	if wave == "deferred" {
		pocHandoffAllowed: false
	}
	_uniqueSources: true & list.UniqueItems(sourceIDs)
})

#PipelineActivationManifest: {
	apiVersion: "factory.nlp-monitoring-activation/v1"
	leaves:     [#LeafActivationEntry, ...#LeafActivationEntry]
	sources:    [#SourceSpec, ...#SourceSpec]

	let leafIDs = [for l in leaves {l.leafID}]
	let sourceIDs = [for s in sources {s.id}]
	let wave1 = [for l in leaves if l.wave == "wave-1" {l.leafID}]
	_uniqueLeaves:   true & list.UniqueItems(leafIDs)
	_uniqueSources:  true & list.UniqueItems(sourceIDs)
	_hasWave1:       true & (len(wave1) > 0)
	_leafSourcesExist: [for l in leaves for sid in l.sourceIDs {
		exists: true & list.Contains(sourceIDs, sid)
	}]
	_sourceLeavesExist: [for s in sources for lid in s.targetLeaves {
		exists: true & list.Contains(leafIDs, lid)
	}]
}

// Stage 1: Contract-driven raw ingestion records

#RawEventRecord: close({
	rawID:          #CatalogID
	sourceID:       #CatalogID
	sourceDomainID: #CatalogText
	sourceCategory: #SourceDomainCategory
	publisher:      #CatalogText
	channel:        #CatalogText
	sourceURL:      #HTTPURL
	publishedAt?:   #TimestampOrDay
	capturedAt:     time.Time
	title:          #CatalogText
	body:           #CatalogText
	language:       "en" | "fr" | "bilingual"
	rawSHA256:      #SHA256Hex
	admissionRole:  #AdmissionRole
	metadata?:      [string]: string | number | bool
})

#IngestionAttempt: A={
	sourceID:      #CatalogID
	channel:       #CatalogText
	connector:     #SourceConnectorKind
	attemptedAt:   time.Time
	outcome:       "acquired" | "empty" | "unavailable" | "inaccessible" | "parse-error"
	itemCount:     int & >=0
	errorDetail?:  #CatalogText
	if A.outcome == "acquired" {
		itemCount: >0
	}
	if A.outcome == "empty" {
		itemCount: 0
	}
	if A.outcome != "acquired" && A.outcome != "empty" {
		itemCount:    0
		errorDetail!: #CatalogText
	}
}

#CoverageGapReport: close({
	gapID:            #CatalogID
	sourceID?:        #CatalogID
	sourceDomainID:   #CatalogText
	leafID:           #CatalogID
	gapKind:          "source-unavailable" | "source-inaccessible" | "parse-error" | "follow-through-missing" | "unregistered-universe" | "bounded-scope" | "syndication-only"
	severity:         "material" | "informational"
	description:      #CatalogText
	affectsSignalIDs: [...#CatalogID]
	_uniqueAffected:  true & list.UniqueItems(affectsSignalIDs)
})

#IngestionBatch: B={
	schemaVersion: "factory.nlp-ingestion/v1"
	runID:         #NLPRunID
	capturedAt:    time.Time
	attempts:      [#IngestionAttempt, ...#IngestionAttempt]
	items:         [...#RawEventRecord]
	coverageGaps:  [...#CoverageGapReport]

	_validRunID:  time.Parse("20060102T150405Z", B.runID)
	_uniqueRaw:   true & list.UniqueItems([for item in items {item.rawID}])
	_uniqueGaps:  true & list.UniqueItems([for g in coverageGaps {g.gapID}])
	let attemptSources = [for a in attempts {a.sourceID}]
	_itemsHaveAttempt: [for item in items {
		recorded: true & list.Contains(attemptSources, item.sourceID)
	}]
	_failedAttemptsHaveGap: [for a in attempts if a.outcome != "acquired" && a.outcome != "empty" {
		let matching = [for g in coverageGaps if g.sourceID != _|_ && g.sourceID == a.sourceID {g}]
		recorded: true & (len(matching) > 0)
	}]
}

// Stage 2: Custom NLP deduplication, classification, and structured extraction

#EvidenceSpan: S={
	quote:     #CatalogText
	sourceURL: #HTTPURL
	rawID:     #CatalogID
	charStart: int & >=0
	charEnd:   int & >S.charStart
	field:     "entity" | "funding" | "engineering_mechanism" | "reality_constraint" | "choke_point" | "general"
}

#ExtractedEntity: close({
	name:          #CatalogText
	canonicalKey:  #CatalogID
	role:          "funded-company" | "government-agency" | "funding-program" | "research-institution" | "utility-operator" | "manufacturer-supplier" | "makerspace" | "other"
	jurisdiction?: "canada" | "quebec" | "montreal" | "international" | "unknown"
})

#FundingCapitalSignal: close({
	program?:           #CatalogText
	instrument:         "grant" | "contribution" | "tax-credit" | "loan" | "loan-guarantee" | "equity" | "procurement" | "private-capital" | "partnership" | "other-public-support"
	amount?: close({
		value:        number & >0
		currency:     string & =~"^[A-Z]{3}$"
		approximate?: bool
	})
	announcedDate?:     #TimestampOrDay
	// Structurally enforces engineering-pocs authority: funding raises priority
	// weight only and never substitutes for technical mechanism or problem proof.
	priorityWeightOnly: true
	followThroughStage: "announcement-only" | "award" | "disbursement" | "expenditure" | "deployment"
})

#EngineeringMechanism: close({
	summary:               #CatalogText
	surface:               #EngineeringSurfaceTag
	technicalStack:        [#CatalogText, ...#CatalogText]
	pilotStage:            "research" | "bench-prototype" | "pilot" | "commercial-deployment"
	admittedEvidenceBasis: #AdmittedEvidenceBasis
})

#RealityConstraint: close({
	category:       "physical" | "supply-chain" | "regulatory" | "energy" | "deployment" | "workforce" | "capital-follow-through"
	description:    #CatalogText
	chokePoint:     #CatalogText
	severity:       "low" | "moderate" | "high"
	epistemicState: "observed-bottleneck" | "reported-risk" | "follow-through-gap"
})

#CanonicalEventCluster: C={
	clusterID:         #CatalogID
	canonicalHeadline: #CatalogText
	primaryRawID:      #CatalogID
	memberRawIDs:      [#CatalogID, ...#CatalogID]
	dedupMethod:       "exact-hash" | "url-canonical" | "token-jaccard-similarity" | "singleton"
	similarityScore:   number & >=0 & <=1
	sourceCount:       int & ==len(C.memberRawIDs)
	_uniqueMembers:    true & list.UniqueItems(C.memberRawIDs)
	_primaryInMembers: true & list.Contains(C.memberRawIDs, C.primaryRawID)
}

#NLPSignalRecord: R={
	signalID:                  #CatalogID
	clusterID:                 #CatalogID
	runID:                     #NLPRunID
	leafIDs:                   [#CatalogID, ...#CatalogID]
	themes:                    [#PriorityTheme, ...#PriorityTheme]
	headline:                  #CatalogText
	entities:                  [#ExtractedEntity, ...#ExtractedEntity]
	funding_or_capital_signal?: #FundingCapitalSignal
	engineering_mechanism?:    #EngineeringMechanism
	reality_constraints:       [...#RealityConstraint]
	choke_points:              [...#CatalogText]
	evidence_spans:            [#EvidenceSpan, ...#EvidenceSpan]
	disposition:               "track" | "investigate" | "poc-candidate" | "low-relevance"
	priorityScore:             number & >=0 & <=100
	coverageGapIDs:            [...#CatalogID]

	_uniqueLeaves: true & list.UniqueItems(R.leafIDs)
	_uniqueThemes: true & list.UniqueItems(R.themes)
	_uniqueGaps:   true & list.UniqueItems(R.coverageGapIDs)

	// Fail-closed POC-candidate invariant: funding alone can never produce a
	// poc-candidate. Both an admitted engineering mechanism and an explicit
	// non-funding reality constraint + choke point grounded in evidence spans
	// are required.
	if R.disposition == "poc-candidate" {
		engineering_mechanism!: #EngineeringMechanism
		reality_constraints:    [#RealityConstraint, ...#RealityConstraint]
		choke_points:           [#CatalogText, ...#CatalogText]
		let technicalConstraints = [for c in R.reality_constraints if c.category != "capital-follow-through" {c}]
		_hasTechnicalConstraint: true & (len(technicalConstraints) > 0)
		let mechSpans = [for s in R.evidence_spans if s.field == "engineering_mechanism" {s}]
		let constraintSpans = [for s in R.evidence_spans if s.field == "reality_constraint" || s.field == "choke_point" {s}]
		_hasMechanismSpan:  true & (len(mechSpans) > 0)
		_hasConstraintSpan: true & (len(constraintSpans) > 0)
	}
}

#NLPExtractionBundle: E={
	schemaVersion:   "factory.nlp-extraction/v1"
	runID:           #NLPRunID
	generatedAt:     time.Time
	pipelineVersion: #CatalogText
	activeWave:      "wave-1"
	activeLeaves:    [#Wave1LeafID, ...#Wave1LeafID]
	clusters:        [...#CanonicalEventCluster]
	signals:         [...#NLPSignalRecord]
	coverageGaps:    [...#CoverageGapReport]
	summary: close({
		rawItemCount:      int & >=0
		clusterCount:      int & ==len(E.clusters)
		deduplicatedCount: int & >=0
		signalCount:       int & ==len(E.signals)
		pocCandidateCount: int & >=0
		materialGapCount:  int & >=0
	})

	_validRunID:        time.Parse("20060102T150405Z", E.runID)
	_uniqueActiveLeaves: true & list.UniqueItems(E.activeLeaves)
	_uniqueClusters:    true & list.UniqueItems([for c in clusters {c.clusterID}])
	_uniqueSignals:     true & list.UniqueItems([for s in signals {s.signalID}])
	_uniqueGaps:        true & list.UniqueItems([for g in coverageGaps {g.gapID}])

	let clusterIDs = [for c in clusters {c.clusterID}]
	let gapIDs = [for g in coverageGaps {g.gapID}]
	let signalIDs = [for s in signals {s.signalID}]
	let pocCount = len([for s in signals if s.disposition == "poc-candidate" {s}])
	let matGapCount = len([for g in coverageGaps if g.severity == "material" {g}])
	_pocSummaryMatches: true & (summary.pocCandidateCount == pocCount)
	_gapSummaryMatches: true & (summary.materialGapCount == matGapCount)
	_dedupConsistent:   true & (summary.rawItemCount == summary.clusterCount + summary.deduplicatedCount)

	_signalIntegrity: [for s in signals {
		sameRun:        s.runID & E.runID
		clusterExists:  true & list.Contains(clusterIDs, s.clusterID)
		gapsExist: [for gid in s.coverageGapIDs {
			exists: true & list.Contains(gapIDs, gid)
		}]
	}]
	_gapSignalRefsExist: [for g in coverageGaps for sid in g.affectsSignalIDs {
		exists: true & list.Contains(signalIDs, sid)
	}]
}
