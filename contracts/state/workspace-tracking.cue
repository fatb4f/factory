package state

// The branch is the public worktree reference. Paths, clients and conversation
// references can only appear in the private join below.
#WorkspaceIssueReference: {
	key!:    #IssueKey & =~"^engineering:"
	number!: int & >=1
}

#WorkspaceGitRevision: string & =~"^([a-f0-9]{40}|[a-f0-9]{64})$"

#WorkspaceTracking: H={
	apiVersion:          "factory.workspace-tracking/v1"
	repository!:         "fatb4f/factory"
	governanceRevision!: #WorkspaceGitRevision
	umbrella!:           #WorkspaceIssueReference
	issue!: #WorkspaceIssueReference & {
		key:    !=H.umbrella.key
		number: !=H.umbrella.number
	}
	worktree!: {
		branch!:           string & =~"^(feat|fix|docs|chore|contracts|test)/\(H.issue.number)-[a-z0-9]+(-[a-z0-9]+)*$"
		baselineRevision!: #WorkspaceGitRevision
	}
	// Supply this only after observing the PR. Local execution and review
	// may legitimately point to different revisions.
	pullRequest?: {
		number!:       int & >=1 & !=H.issue.number & !=H.umbrella.number
		headBranch!:   H.worktree.branch
		headRevision!: #WorkspaceGitRevision
	}
}

#PrivateWorkspaceTracking: P={
	handoff!: #WorkspaceTracking
	binding!: {
		issueKey!:          P.handoff.issue.key
		conversationRef!:   #NonEmptyString
		hostRef!:           #NonEmptyString
		worktreePath!:      #NonEmptyString
		branch!:            P.handoff.worktree.branch
		executionRevision!: #WorkspaceGitRevision
	}
}

// Public snapshot at provisioning. Tracker handoffs extend it with the actual
// PR number and observed head. The live PR head belongs in the tracker receipt.
workspaceReconciliationHandoff: #WorkspaceTracking & {
	repository:         "fatb4f/factory"
	governanceRevision: "222d4c15bce9137e36d44992d7c5ba50e19d1c0d"
	umbrella: {
		key:    "engineering:project:compute:architecture:host-to-operator-transition"
		number: 336
	}
	issue: {
		key:    "engineering:contract:workspace-reconciliation:schema:capability-comparison"
		number: 431
	}
	worktree: {
		branch:           "contracts/431-workspace-reconciliation"
		baselineRevision: "222d4c15bce9137e36d44992d7c5ba50e19d1c0d"
	}
}
