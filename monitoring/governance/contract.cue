// Monitoring specializes Factory's tracker and workspace identities. These
// observations never dispatch work, admit evidence, or authorize a merge.
package governance

import (
	"list"
	"strings"
	"time"
	state "github.com/fatb4f/factory/contracts/state"
)

policy: {
	repository: "fatb4f/factory"
	rootKey:    "engineering:project:monitoring:architecture:evidence-lifecycle-umbrella"
	base:       "main"
	workflows: ["repository-policy.yml", "contract-validation.yml"]
	weeklyKeyPrefix: "engineering:project:monitoring:integration:weekly-publication-"
}

#EngineeringKey: {
	key!: state.#IssueKey
	let parts = strings.Split(key, ":")
	_count:  5 & len(parts)
	_origin: "engineering" & parts[0]
	_kind:   state.#TrackedEntityKind & parts[1]
	_entity: state.#EntityID & parts[2]
	_class:  state.#EngineeringWorkClass & parts[3]
	_slug:   state.#Slug & parts[4]
}

// Ordered from the native immediate parent to the Monitoring umbrella.
// The issue number is a locator. The shared tracker owns semantic identity.
#Handoff: H={
	apiVersion: "factory.monitoring-handoff/v1"
	workspace!: state.#WorkspaceTracking & {repository: policy.repository}
	parents!: [workspace.umbrella, ...state.#WorkspaceIssueReference]
	_root: policy.rootKey & parents[len(parents)-1].key
	let chain = list.Concat([[workspace.issue], parents])
	_validKeys: [for p in chain {#EngineeringKey & {key: p.key}}]
	_keys: true & list.UniqueItems([for p in chain {p.key}])
	_numbers: true & list.UniqueItems([for p in chain {p.number}])

	scope!:    "engineering" | "montreal-maker-resources" | "weekly-publication"
	checkout!: "full" | "sparse"
	if scope != "montreal-maker-resources" {checkout: "full"}
	if scope == "weekly-publication" {
		monday!: string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
		_day:    "Monday" & time.FormatString("Monday", time.Parse("2006-01-02", monday))
		workspace: {
			issue: key:    "\(policy.weeklyKeyPrefix)\(H.monday)"
			umbrella: key: policy.rootKey
		}
	}
	if scope != "weekly-publication" {
		workspace: issue: key: !~"^\(policy.weeklyKeyPrefix)"
	}

	if workspace.pullRequest == _|_ {stage: "worktree"}
	if workspace.pullRequest != _|_ {
		let pr = workspace.pullRequest
		_distinct: false & list.Contains([for p in parents {p.number}], pr.number)
		target!:       policy.base
		baseRevision!: state.#WorkspaceGitRevision
		status!:       "draft" | "open" | "closed" | "merged"
		// Missing or stale evidence cannot masquerade as a current check.
		workflows!: [string]: {
			runID!:  int & >0
			head!:   pr.headRevision
			base!:   H.baseRevision
			result!: "pending" | "success" | "failed"
		}
		_known: [for name, _ in workflows {true & list.Contains(policy.workflows, name)}]
		_uniqueRuns: true & list.UniqueItems([for _, r in workflows {r.runID}])
		let complete = [for name in policy.workflows if workflows[name] != _|_ if workflows[name].result == "success" {name}]
		if len(complete) == len(policy.workflows) {validation: "passed"}
		if len(complete) != len(policy.workflows) {validation: "incomplete"}

		// Integration is observed independently of checks and review.
		if status != "merged" {stage: status}
		if status == "merged" {
			mergeRevision!: state.#WorkspaceGitRevision
			onMain!:        bool
			if !onMain {stage: "awaiting-readback"}
			if onMain {stage: "integrated"}
		}
	}
}

// Export only the public handoff. A session can be ahead of a reviewed head.
#Session: {
	public!: #Handoff
	private!: state.#PrivateWorkspaceTracking & {handoff: public.workspace}
}
