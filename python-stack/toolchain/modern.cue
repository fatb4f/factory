package toolchain

#VersionPolicy: {
	target:     "latest-stable" | "latest-prerelease" | "pinned"
	promotion:  "qualification-required"
	resolution: "latest-compatible"
	exceptions: [...{
		dependency:     #Text
		constraint:     #Text
		owner:          #Text
		rationale:      #Text
		evidence:       [#Text, ...#Text]
		reviewRequired: true
	}]
	if target == "pinned" {exceptions: [_, ...]}
}
defaultPolicy: #VersionPolicy & {target: "latest-stable", promotion: "qualification-required", resolution: "latest-compatible", exceptions: []}
modernMatrix: {
	dependencies: matrix.baseline
	modernPython: matrix.python
	modernCue:    matrix.cue
	full:         matrix.combined
}
candidateRoots: {
	observatory:   ["ibis-framework", "rich"]
	development:   ["uv", "ruff", "ty", "pytest", "hypothesis-jsonschema"]
	authorization: ["casbin"]
	observability: ["opentelemetry-sdk"]
}

modernChecks: ["prepare", "contracts", "native", "ivac", "spaces", "ibis", "analytics"]
#ModernMeasurement: {
	cell:      or([for id, _ in modernMatrix {id}])
	revision:  #Manifest.revision
	converter: #Text
	substrate: #Text
	artifacts: #Pair
	discovery: #Digest
	roots:     #Digest
	lock:      #Digest | null
	resolver:  {version: #Text, digest: #Digest}
	checks: {
		prepare: #Check
		for name in modernChecks if name != "prepare" {
			if prepare.status == "passed" {(name): #Check}
		}
	}
	if checks.prepare.status == "passed" {lock: #Digest}
}
#ModernReview: {
	revision:          #Manifest.revision
	discovery:         #Digest
	previousSelection: #Digest
	// Identifies the independently reviewed hosted job and its actual environment.
	hostedRun:          =~"^https://github[.]com/fatb4f/factory/actions/runs/[0-9]+/job/[0-9]+$"
	runnerInventory:    #Digest
	receipts:           {for cell, _ in modernMatrix {(cell): #Digest}}
	consumerAcceptance: #Digest
}

#ConsumerAcceptance: {
	receipt:   #Digest
	hostedRun: #ModernReview.hostedRun
	evidence:  {for id in ["native-binding", "ivac", "spaces", "observatory", "platform"] {(id): #Digest}}
}

#OwnerAcceptance: {
	owner:      "native-binding" | "ivac" | "spaces" | "observatory" | "platform"
	decision:   "accepted"
	receipt:    #Digest
	hostedRun:  #ModernReview.hostedRun
	references: [#Text, ...#Text]
}

#ModernRunner: {
	for k, v in #RunnerInventory {(k): v}
	runId:       =~"^[1-9][0-9]*$"
	attempt:     =~"^[1-9][0-9]*$"
	packages:    #Digest
	measurement: #Digest
}
