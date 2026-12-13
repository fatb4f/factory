package compute

import state "github.com/fatb4f/factory/contracts/state"

// These comparisons describe the reviewed repository baseline. The final three
// rows need qualification receipts from the relevant runtime or client.
#CapabilityValue: {
	"service-management": "systemd-user-unit"
	"worker-supervision": "systemd" | "conditional-s6"
	"python-packaging":   "uv-offline-release"
	"python-execution":   "uv-run" | "unselected"
	"xonsh":              "deferred"
	"runtime-activation": "manual"
	"domain-execution":   "not-admitted" | "admitted"
	"codex-app-server":   "systemd-supervised" | "unmanaged"
	"desktop-worktrees":  "factory-equivalent" | "divergent"
	"android-access":     "session-accessible" | "session-inaccessible"
}

#ReconciledCapability: or([for key, _ in #CapabilityValue {key}])

#ComputeComparison: {
	state.#CapabilityComparison
	trackingIssueKey!: state.#IssueKey
	capability!:       #ReconciledCapability
	baselineRevision!: =~"^[0-9a-f]{40}$"
	desired!:          #CapabilityValue[capability]
	observed?:         #CapabilityValue[capability]
}

reconciliation: {
	// This is the revision compared, independently of admission.baseline.
	baselineRevision: "222d4c15bce9137e36d44992d7c5ba50e19d1c0d"
	let pinnedRevision = baselineRevision
	let policy = {kind: "policy-citation", revision: pinnedRevision}
	let runtimeIssue = "engineering:project:compute:architecture:harness-preimplementation-review"
	let coordinationIssue = "engineering:project:compute:architecture:host-to-operator-transition"
	rows: [key=string]: #ComputeComparison & {capability: key, baselineRevision: pinnedRevision}
	rows: {
		"service-management": {
			scope:            "integrated-policy"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "systemd-user-unit"
			observed:         "systemd-user-unit"
			disposition:      "agreement"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.userUnit"}]
		}
		"worker-supervision": {
			scope:            "integrated-policy"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "systemd"
			observed:         "conditional-s6"
			disposition:      "confirmed-drift"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.s6"}]
		}
		"python-packaging": {
			scope:            "integrated-policy"
			trackingIssueKey: "engineering:contract:factory-workspace-topology:architecture:uv-membership-and-worktree-resolution"
			owner:            "compute"
			desired:          "uv-offline-release"
			observed:         "uv-offline-release"
			disposition:      "agreement"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.uv"}]
		}
		"python-execution": {
			scope:            "integrated-policy"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "uv-run"
			observed:         "unselected"
			disposition:      "confirmed-drift"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.uv"}]
		}
		"xonsh": {
			scope:            "integrated-policy"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "deferred"
			observed:         "deferred"
			disposition:      "agreement"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.xonsh"}]
		}
		"runtime-activation": {
			scope:            "integrated-policy"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "manual"
			observed:         "manual"
			disposition:      "agreement"
			evidence:         [policy & {ref: "compute/harness-review.cue#harnessReview.architecture.capabilities.userUnit"}]
		}
		"domain-execution": {
			scope:            "integrated-policy"
			trackingIssueKey: "engineering:project:compute:qualification:domain-admission"
			owner:            "compute"
			desired:          "not-admitted"
			observed:         "not-admitted"
			disposition:      "agreement"
			evidence:         [policy & {ref: "compute/contract.cue#domain"}, policy & {ref: "compute/harness-review.cue#admission.disposition"}]
		}
		"codex-app-server": {
			scope:            "observed-behavior"
			trackingIssueKey: runtimeIssue
			owner:            "compute"
			desired:          "systemd-supervised"
			disposition:      "missing-evidence"
			reason:           "A manually activated, unprivileged app-server requires an independent qualification receipt."
			evidence:         [policy & {ref: "compute/harness-review.cue#admission.findings.runtime"}]
		}
		"desktop-worktrees": {
			scope:            "observed-behavior"
			trackingIssueKey: coordinationIssue
			owner:            "workspace-governance"
			desired:          "factory-equivalent"
			disposition:      "missing-evidence"
			reason:           "The IVAC Factory profile supplies the reference checkout. Desktop-native provisioning requires an independent equivalence comparison."
			evidence:         [policy & {ref: "ivac/worktree.cue#worktreeProfile"}]
		}
		"android-access": {
			scope:            "observed-behavior"
			trackingIssueKey: coordinationIssue
			owner:            "client-governance"
			desired:          "session-accessible"
			disposition:      "missing-evidence"
			reason:           "Endpoint pairing, transport and Android session attachment each require observed evidence."
			evidence:         [policy & {ref: "compute/harness-review.cue#admission.findings.clientConsumption"}]
		}
	}
}
