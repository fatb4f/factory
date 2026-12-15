package governance

import "list"

#Key: string & =~"^(engineering|evidence):[a-z0-9][a-z0-9._:/-]*$"
#Handoff: {
	issue:        int & >0
	key:          #Key
	parent:       int & >0
	parentKey:    #Key
	milestone:    string & =~"^[a-z0-9][a-z0-9-]{0,63}$"
	disposition:  "keep-open" | "close-on-merge"
	issueComment: int & >0
	prComment:    int & >0
	evidence!: [=~"^[a-f0-9]{64}$"]: string & =~"^https://github.com/"
}

// Verified endpoints and outcome vocabulary for the reporting adapter.
#Surface: or([for _, surfaces in modules for name, _ in surfaces {name}])
policy: {
	mode: "reporting"
	promotion: {sameHeadEvidenceInvalidation: "required", explicitApproval: "required"}
	routing: {
		issue: ["github-mcp", "github-rest", "gh-api-rest"]
		pr: ["gh-pr-view", "github-mcp", "github-rest", "gh-api-rest"]
		rest: ["github-rest", "gh-api-rest"]
		graphql: ["github-graphql", "gh-api-graphql"]
	}
	api: {
		hierarchy: ["PullRequest.body canonical work and parent URLs", "issues/{issue}", "issues/{issue}/parent"]
		association: ["PullRequest.closingIssuesReferences", "Issue.closedByPullRequestsReferences"]
		reciprocity: ["issues/comments/{issueComment}", "issues/comments/{prComment}"]
		acceptance: ["Comment.author/editor/lastEditedAt/body", "WorkflowRun.pull_requests.base", "issues/{issue}.body", "pulls/{pr}/reviews/{id}", "issues/comments/{id}", "actions/runs/{id}"]
		disposition: ["PullRequest.commits", "PullRequest.mergeStateStatus", "PullRequest.closingIssuesReferences", "Repository.defaultBranchRef", "CrossReferencedEvent.willCloseTarget", "Commit.statusCheckRollup", "pulls/{pr}", "issues/{issue}"]
	}
	// This personal repository delegates judgment to its owner.
	decisionLogins: ["fatb4f"]
	statusContext: "Factory / GitHub governance"
	statusStates: {pass: "success", fail: "failure", unverified: "error"}
}

// A complete negative and a positive observation conflict. Missing directions
// contribute no vote. An empty or wholly negative set preserves keep-open intent.
#Association: {
	observations: [string]: bool
	let values = [for _, matched in observations {matched}]
	if !list.Contains(values, true) {state: "unverified"}
	if list.Contains(values, true) && list.Contains(values, false) {state: "fail"}
	if list.Contains(values, true) && !list.Contains(values, false) {state: "pass"}
}

#State: "pass" | "fail" | "unverified"
#Finding: {
	state:      #State
	detail:     string & !=""
	source?:    string
	criterion?: string & =~"^[a-f0-9]{64}$"
	surfaces?: [...#Surface]
}
#Outcome: {
	findings: [#Finding, ...#Finding]
	let states = [for f in findings {f.state}]
	if list.Contains(states, "fail") {state: "fail"}
	if !list.Contains(states, "fail") && list.Contains(states, "unverified") {state: "unverified"}
	if list.MinItems(states, 1) && !list.Contains(states, "fail") && !list.Contains(states, "unverified") {state: "pass"}
}
#Report: {
	head: string & =~"^[0-9a-f]{40}$"
	pr:   int & >0
	acquisition: [...{
		scope:     string
		operation: string
		surface:   #Surface
		result:    "observed" | "unavailable" | "conflict"
		detail?:   string
	}]
	checks: {for k, _ in policy.api {(k): #Outcome}}
	let states = [for _, c in checks {c.state}]
	if list.Contains(states, "fail") {state: "fail"}
	if !list.Contains(states, "fail") && list.Contains(states, "unverified") {state: "unverified"}
	if !list.Contains(states, "fail") && !list.Contains(states, "unverified") {state: "pass"}
}
