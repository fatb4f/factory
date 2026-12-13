// Private observation schemas. Histories describe observations, never authorize
// an effect. Admission receipts must be checked against the integrated owner.
package state

import (
	"list"
	"time"
)

// Each history has one subject. Reboot, checkout invalidation and client
// disconnect affect different histories, even when they refer to one host.
_workspaceTransitions: {
	host: {
		initial:             ["booted"]
		booted:              ["manager-ready"]
		"manager-ready":     ["qualified", "booted"]
		qualified:           ["runtime-admitted", "booted", "manager-ready"]
		"runtime-admitted":  ["initialized", "booted", "manager-ready"]
		initialized:         ["app-server-active", "booted", "manager-ready"]
		"app-server-active": ["initialized", "booted", "manager-ready"]
	}
	work: {
		initial:              ["issue-resolved"]
		"issue-resolved":     ["baseline-resolved"]
		"baseline-resolved":  ["checkout-observed"]
		"checkout-observed":  ["checkout-qualified", "baseline-resolved"]
		"checkout-qualified": ["session-bound", "checkout-observed", "baseline-resolved"]
		"session-bound":      ["reviewed", "checkout-observed", "baseline-resolved"]
		reviewed:             ["integrated", "checkout-observed", "baseline-resolved"]
		integrated:           ["retired"]
		retired:              []
	}
	interaction: {
		initial:                ["endpoint-qualified"]
		"endpoint-qualified":   ["desktop-paired", "disconnected"]
		"desktop-paired":       ["workspace-associated", "disconnected"]
		"workspace-associated": ["android-accessible", "disconnected"]
		"android-accessible":   ["disconnected"]
		disconnected:           ["endpoint-qualified"]
	}
}

#WorkspaceLifecycleHistory: {
	lifecycle!: "host" | "work" | "interaction"
	subject!:   #NonEmptyString
	events!:    [#WorkspaceEvent, ...#WorkspaceEvent]
	let graph = _workspaceTransitions[lifecycle]
	_start: true & list.Contains(graph.initial, events[0].state)
	if lifecycle == "work" {
		let worktrees = [for e in events if list.Contains(["checkout-observed", "checkout-qualified", "session-bound", "reviewed", "integrated", "retired"], e.state) {e.worktree}]

		// Re-observing a changed HEAD must only invalidate this worktree.
		_sameWorktree: [for ref in worktrees {consistent: true & (ref == worktrees[0])}]
	}
	_steps: [for i, event in events if i > 0 {
		let prior = events[i-1]
		permitted: true & list.Contains(graph[prior.state], event.state)
		inOrder:   true & (prior._orderedTime <= event._orderedTime)
		// A boot, rediscovery, or requalification starts its own evidence chain.
		if lifecycle == "host" && event.state != "booted" {
			sameBoot: true & (event.bootRef == prior.bootRef)
		}
		if lifecycle == "work" && list.Contains(["checkout-qualified", "session-bound"], event.state) {
			sameHead: true & (event.head == prior.head)
		}
		if lifecycle == "interaction" && event.state != "endpoint-qualified" {
			sameEndpoint: true & (event.endpoint == prior.endpoint)
		}
		if event.state == "android-accessible" {
			sameSession: true & (event.session == prior.session)
		}
	}]
}

#WorkspaceEvent: {
	state!:       #NonEmptyString
	observedAt!:  time.Time
	_orderedTime: time.FormatString("2006-01-02T15:04:05.000000000Z", time.Parse(time.RFC3339Nano, observedAt))
	evidence!:    [#NonEmptyString, ...#NonEmptyString]
	if list.Contains(["booted", "manager-ready", "qualified", "runtime-admitted", "initialized", "app-server-active"], state) {
		bootRef!: #NonEmptyString
	}
	if state == "manager-ready" {manager!: "systemd"}
	if state == "qualified" {qualificationReceipt!: #NonEmptyString}
	if state == "runtime-admitted" {
		admission!: {scope!: "runtime-effects", effectiveRevision!: #WorkspaceGitRevision, decisionReceipt!: #NonEmptyString}
	}
	if state == "initialized" {releaseRevision!: #WorkspaceGitRevision}
	if state == "app-server-active" {
		service!:  {manager!: "systemd-user", activation!: "manual", effectiveUID!: int & >0, invocation!: #NonEmptyString}
		endpoint!: #NonEmptyString
	}
	if state == "issue-resolved" {issueKey!: #IssueKey & =~"^engineering:"}
	if state == "baseline-resolved" {
		projectID!:          #Slug
		governanceRevision!: #WorkspaceGitRevision
	}
	if list.Contains(["checkout-observed", "checkout-qualified", "session-bound", "reviewed", "integrated", "retired"], state) {
		worktree!: #NonEmptyString
	}
	if list.Contains(["checkout-observed", "checkout-qualified", "session-bound", "reviewed"], state) {
		head!: #WorkspaceGitRevision
	}
	if state == "checkout-qualified" {
		checkout!: {contentsReceipt!: #NonEmptyString, uvReceipt!: #NonEmptyString, executionInstructionsReceipt!: #NonEmptyString}
	}
	if state == "session-bound" {
		session!:  #NonEmptyString
		endpoint!: #NonEmptyString
	}
	if state == "reviewed" {
		reviewReceipt!:             #NonEmptyString
		reviewInstructionsReceipt!: #NonEmptyString
	}
	if state == "integrated" {integrationRevision!: #WorkspaceGitRevision}
	if state == "retired" {retirementReceipt!: #NonEmptyString}
	if list.Contains(["endpoint-qualified", "desktop-paired", "workspace-associated", "android-accessible", "disconnected"], state) {
		endpoint!: #NonEmptyString
	}
	if state == "endpoint-qualified" {capabilityReceipt!: #NonEmptyString}
	if state == "desktop-paired" {pairingReceipt!: #NonEmptyString}
	if state == "workspace-associated" {
		workspace!:                       #NonEmptyString
		conversationInstructionsReceipt!: #NonEmptyString
		session!:                         #NonEmptyString
	}
	if state == "android-accessible" {
		session!:          #NonEmptyString
		transportReceipt!: #NonEmptyString
	}
}

// A private inventory joins an existing canonical project to observed Git
// state. A branch name may be absent only when Git reports detached HEAD.
#WorkspaceBinding: {
	projectID!: #Slug
	hostID!:    #NonEmptyString
	checkout!: {
		repository!:   #NonEmptyString
		worktree!:     #NonEmptyString
		head!:         #WorkspaceGitRevision
		branch!:       null | #NonEmptyString
		checkoutMode!: "full" | "sparse"
		if checkoutMode == "sparse" {
			sparseContentsReceipt!: #NonEmptyString
		}
		evidence!: #NonEmptyString
	}
	desktop?: {
		workspace!:          #NonEmptyString
		worktree!:           checkout.worktree
		provisioner!:        "factory" | "desktop" | "unknown"
		associationReceipt!: #NonEmptyString
	}
	codex?: {
		endpoint!:       #NonEmptyString
		session!:        #NonEmptyString
		worktree!:       checkout.worktree
		sessionReceipt!: #NonEmptyString
	}
}

#WorkspaceBindingInventory: {
	bindings!: [...#WorkspaceBinding]
	_unique:   true & list.UniqueItems([for b in bindings {[b.projectID, b.hostID, b.checkout.worktree]}])
}
