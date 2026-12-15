package governance

policy: codexReview: {receipt: "#CodexReview", mode: "advisory"}

// A review of the full PR diff, conducted in a clean, detached worktree.
// The immutable local base ref is populated from the PR's observed base SHA.
#ReviewSHA: string & =~"^[0-9a-f]{40}$"
#ReviewRevision: {
	head:    #ReviewSHA
	base:    #ReviewSHA
	baseRef: string & !=""
}

#CodexReview: {
	repository: string & =~"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"
	pr:         int & >0
	target:     #ReviewRevision
	argv: ["codex", "review", "--base", "refs/factory/review-base/\(target.base)"]
	cliVersion: string & !=""
	// Compare GitHub's post-run snapshot and the revisions used locally.
	observedAfter: #ReviewRevision | null
	checkout: {head: #ReviewSHA, base: #ReviewSHA, clean: bool, detached: bool}
	exitCode: int | null
	// Retain the final review output at an authorized location, separately from diagnostics.
	output: null | {
		source: string & !=""
		sha256: string & =~"^[0-9a-f]{64}$"
	}
	// Parsed/recorded from the actual final review text, independently of exitCode.
	conclusion: "findings" | "no-findings" | "unavailable"
	findings: [...{
		summary:   string & !=""
		path?:     string & !=""
		line?:     int & >0
		priority?: "P0" | "P1" | "P2" | "P3"
	}]
	if conclusion == "findings" {findings: [_, ...]}
	if conclusion == "no-findings" {findings: []}

	let usable = exitCode == 0 && output != null && conclusion != "unavailable" &&
	checkout.clean && checkout.detached && checkout.head == target.head &&
	checkout.base == target.base && observedAfter == target
	if usable {result: conclusion}
	if !usable {result: "unverified"}
}
