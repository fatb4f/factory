package modules

import (
	"list"
	"time"
	"github.com/fatb4f/factory/contracts/state"
)

_file: {
	path!:   string & !~"(^|/)[.][.]?(/|$)"
	sha256!: =~"^[0-9a-f]{64}$"
}

_conversation: C={
	id!:        =~"^[a-z0-9][a-z0-9_-]*$" & !="generated"
	project!:   "admin"
	summary!:   string & =~"\\S"
	issueKey!:  state.#IssueKey
	issue?:     int & >0
	milestone?: int & >0
	files!: [
		_file & {path: =~"^\(C.id)/raw[.](md|txt|jsonl?)$"},
		_file & {path: "\(C.id)/summary.json"},
		...(_file & {path: =~"^generated/\(C.id)/[^./][^/]*$"}),
	]
	_distinctFiles: true & list.UniqueItems([for f in files {f.path}])
}

// Only synthetic instances may be committed. Missing exports are not a census.
#Daily: {
	date!:    time.Format("2006-01-02")
	records!: [_conversation, ..._conversation]
	_ids:     true & list.UniqueItems([for r in records {r.id}])
}

// Evidence for a completed delivery, never a command to merge. In-progress
// work can be inspected without claiming this terminal predicate.
#Delivery: D={
	conversation!: _conversation & {issue!: int & >0}
	issue!: {
		number!: D.conversation.issue
		key!:    D.conversation.issueKey
		if D.conversation.milestone != _|_ {milestone!: D.conversation.milestone}
	}
	integration!: {
		branch!: =~"^(feat|fix|docs|chore|contracts|test)/\(D.issue.number)-[a-z0-9]+(-[a-z0-9]+)*$"
		head!:   state.#WorkspaceGitRevision
	}
	pr!: {
		number!:      int & >0 & !=D.issue.number
		issueKey!:    D.issue.key
		head!:        D.integration.head
		base!:        state.#WorkspaceGitRevision & !=D.integration.head
		disposition!: "keep-open" | "close-on-merge"
	}
	ci!: {
		head!: D.pr.head
		base!: D.pr.base
		for workflow in #Platform.github.workflows {"\(workflow)"!: "success"}
	}
	codex!: {
		head!:     D.pr.head
		reviewer!: #Platform.github.codexLogin
		outcome!:  "approved" | "comments-addressed"
	}
	acceptance!: {head!: D.pr.head, ownerID!: #Platform.github.ownerID, decision!: "accepted"}
	delivered!:  state.#WorkspaceGitRevision & !=D.pr.base
}
