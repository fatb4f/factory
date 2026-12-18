package landscapes

import (
	"list"
	spaces "github.com/fatb4f/factory/spaces:chatgptspaces"
)

#PresentationInput: {mode: "registry"} | {mode: "manual", receipt: _} | {mode: "weekly", run: _}

// Only the renderer creates headings and links. Source values are literal cells.
#ReviewRow: {
	section: "coverage" | "findings" | "standards" | "qualification"
	scope:   string
	kind:    "registration" | "membership" | "outcome" | "gap" | "development" | "forecast" | "ai" | "compatibility" | "observation" | "convergence" | "training" | "standards" | "qualification"
	basis:   string
	value:   string
	source?: #EvidenceLink
	if kind == "outcome" {basis: "baseline" | "changed" | "unchanged" | "coverage_gap"}
	if kind == "forecast" {basis: "declared" | "observed" | "inferred" | "unknown"}
	if kind == "compatibility" {basis: #Compatibility.classification}
	if kind == "membership" {basis: "new" | "retired"}

}

presentationLayout: {
	version:       "1.0.0"
	weekly:        ["coverage", "findings", "standards", "qualification"]
	detail:        ["outcome", "gap", "observation", "development", "forecast", "convergence", "ai", "compatibility", "training"]
	decisionNotes: spaces.#HumanSection & {id: "decision-notes", title: "Decision notes", owner: "human"}
}

#Presentation: {
	template:  presentationLayout
	mode:      "registry" | "manual" | "weekly"
	revision:  spaces.#SHA
	rows:      [...#ReviewRow]
	questions: [...#DotQuestion] & list.MaxItems(5)
	if mode == "weekly" {
		run:    string
		counts: {baseline: uint, changed: uint, unchanged: uint, coverage_gap: uint}
	}
	_citedQuestions: [for q in questions {
		found: true & list.Contains([for r in rows if r.scope == q.scope {if r.source != _|_ {r.source}}], q.source)
	}]
	if mode == "registry" {
		rows:      [...{kind: "registration" | "gap"}]
		questions: []
	}
	if mode == "manual" {
		rows: [...{kind: !="outcome" & !="standards"}]
	}
	if mode == "weekly" {
		let outcomes = [for r in rows if r.kind == "outcome" {r}]
		_uniqueScopes: true & list.UniqueItems([for r in outcomes {r.scope}])
		counts: {for status in ["baseline", "changed", "unchanged", "coverage_gap"] {
			(status): len([for r in outcomes if r.basis == status {r}])
		}}
	}
}
#EvidenceLink: string & =~"^https://github[.]com/fatb4f/factory/blob/[0-9a-f]{40}/"

#DotQuestion: {
	scope: string & !=""
	text: "What evidence would resolve the coverage gap?" |
		"Which reported change warrants follow-up?" |
		"Which assumption should be checked?"
	source: #EvidenceLink
}
