package results

import (
	"list"
	"time"
	daily "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_cyber_incidents:cyberwatch"
	signals "github.com/fatb4f/factory/contracts/world/industrial-signals:industrialsignals"
	unit "github.com/fatb4f/factory/contracts:unit"
)

// Transport fields are also exported for Python type generation. #Run owns
// the additional constraints that depend on values elsewhere in the instance.
#Text:  string & =~"[^[:space:]]"
#URL:   string & =~"^https?://[A-Za-z0-9.-]+(:[0-9]+)?([/?#][^[:space:]<>]*)?$"
#RunID: string & =~"^[0-9]{8}T[0-9]{6}Z$"
#Day:   string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
#Source: {
	family?:      #Text
	publisher:    #Text
	channel:      #Text
	recordID:     #Text
	uri:          #URL
	revision?:    #Text
	publishedAt?: #Text
	acquiredAt?:  time.Time
}
#Evidence: {
	uri:     #URL
	locator: #Text
	role:    "basis" | "counterevidence"
}
#ResultFields: {
	taskID:            unit.#TaskID
	targetID:          unit.#Name
	runID:             #RunID
	schemaVersion!:    "factory.monitoring-result/v1" | "factory.monitoring-result/v2"
	itemID:            #Text
	observedAt?:       time.Time | #Day
	industrialDetail?: signals.#WatchDetail
	cyber?: {
		item:         daily.#ID
		jurisdiction: #Text
		status:       #Text
		disposition:  daily.#Disposition
		delta:        #Text
		unknowns!: [...#Text]
		next: #Text
		fact: daily.#Fact
		channels!: [daily.#Channel, ...daily.#Channel]
	}
	source: #Source
	evidence: [#Evidence, ...#Evidence]
	kind:         "observation" | "assessment" | "inferred-relationship" | "supported-claim"
	assessment:   "unassessed" | "supported" | "contradicted" | "insufficient-evidence"
	decisionRef?: #URL
	title:        #Text
	summary:      #Text
}
#Result: Item={
	#ResultFields
	if Item.schemaVersion == "factory.monitoring-result/v1" {
		taskID:      !=daily.profile.task & !=daily.weeklyTask
		observedAt!: time.Time | #Day
		if Item.targetID != "industrial-constraints" && Item.targetID != "industrial-signals" {observedAt: time.Time}
		if len(Item.observedAt) == 10 {_calendarDate: time.Parse("2006-01-02", Item.observedAt)}
		source: acquiredAt!: time.Time
		cyber?: _|_
	}
	if Item.schemaVersion == "factory.monitoring-result/v2" {
		taskID:      daily.profile.task
		cyber!:      _
		kind:        "observation"
		observedAt?: _|_
		source: {acquiredAt?: _|_, publishedAt?: _|_}
	}
	if Item.targetID != "industrial-signals" {industrialDetail?: _|_}
	if Item.targetID == "industrial-signals" {
		industrialDetail: signals.#WatchDetail
	}
	if Item.source.recordID =~ "^https?://" {source: uri: Item.source.recordID}
	let counter = [for e in Item.evidence if e.role == "counterevidence" {e}]
	evidence: [#Evidence & {role: "basis"}, ...#Evidence]
	if len(counter) > 0 {assessment: "contradicted" | "insufficient-evidence"}
	if Item.assessment == "contradicted" {_counter: true & (len(counter) > 0)}
	if Item.kind == "supported-claim" {
		assessment:  "supported"
		decisionRef: #URL
	}
	if Item.kind == "observation" {assessment: "unassessed"}
}
#RunFields: {
	taskID:         unit.#TaskID
	targetID:       unit.#Name
	runID:          #RunID
	schemaVersion!: "factory.monitoring-run/v1" | "factory.monitoring-run/v2"
	industrial?: {
		providers!: [string]: #Text
		acquisition!: [...signals.#IndustrialAcquisitionAttempt]
		coverageGaps!: [...signals.#CoverageGap]
	}
	upstreamOutcome: #Text
	generatedAt?:    time.Time
	checkedAt?:      time.Time
	artifact: {
		uri:    #URL
		sha256: string & =~"^[a-f0-9]{64}$"
	}
	coverage: "complete" | "partial" | "blocked"
	gaps!: [...#Text]
	publication: "candidate" | "admitted"
	results!: [...#ResultFields]
}
#Run: R={
	#RunFields
	if R.schemaVersion == "factory.monitoring-run/v1" {
		taskID:       !=daily.profile.task & !=daily.weeklyTask
		generatedAt!: time.Time
		checkedAt?:   _|_
		results: [...{schemaVersion: "factory.monitoring-result/v1"}]
	}
	if R.schemaVersion == "factory.monitoring-run/v2" {
		taskID:       daily.profile.task
		checkedAt!:   time.Time
		generatedAt?: _|_
		results: [...{schemaVersion: "factory.monitoring-result/v2"}]
	}
	if R.targetID != "industrial-signals" {industrial?: _|_}
	if R.targetID == "industrial-signals" {industrial!: _}
	_validRunID: time.Parse("20060102T150405Z", R.runID)
	results: [...#Result & {taskID: R.taskID, targetID: R.targetID, runID: R.runID}]
	if R.coverage == "complete" {gaps: []}
	if R.coverage != "complete" {gaps: [#Text, ...#Text]}
	if R.coverage == "blocked" {results: []}
	_unique: true & list.UniqueItems([for r in results {r.itemID}])
	// Several events can cite a single source record. Its identity within a
	// revision must resolve to the same URI in every citation.
	_sources: {for r in results {
		let s = r.source
		if s.revision != _|_ {(s.publisher): (s.channel): (s.recordID): (s.revision): s.uri}
		if s.revision == _|_ {(s.publisher): (s.channel): (s.recordID): "": s.uri}
	}}
}
