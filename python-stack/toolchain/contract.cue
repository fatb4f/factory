package toolchain

import "strings"

import monitor "github.com/fatb4f/factory/contracts/workers/upstream-monitor:upstreammonitor"

#Text:   string & !=""
#Digest: string & =~"^sha256:[a-f0-9]{64}$"
#Artifact: {
	tool:        "cpython" | "cue"
	version:     #Text
	distributor: #Text
	platform:    "linux-x86_64-gnu"
	source:      =~"^https://"
	digest:      #Digest
}
#Tool: {
	owner:    #Text
	upstream: #Text
	policy:   "latest-qualified-stable" | "consumer-constraint" | "compatibility-pin"
	if policy == "compatibility-pin" {
		constraint: #Text
		requalify:  #Text
	}
}
#Observation: monitor.#SourceObservation
#Installation: {
	artifact:         #Artifact
	location:         #Text
	installer:        #Text
	executableDigest: #Digest
}
#Manifest: {
	revision:  =~"^[a-f0-9]{40}$"
	cpython:   #Artifact & {tool: "cpython"}
	cue:       #Artifact & {tool: "cue"}
	substrate: #Text
	inputs: [string]: #Digest
}
#Check: {
	status:     "passed" | "failed" | "blocked"
	durationNs: int & >=0
	peakRssKiB: int & >=0
	evidence:   #Digest
}
checks: ["contracts", "ivac", "spaces", "runner-provenance"]
#Receipt: {
	manifest: #Digest
	checks:   {for id in checksList {(id): #Check}}
}
let checksList = checks
#Selection: {
	active: #Digest
	let current = active
	retired: [...(#Digest & !=current)]
	review:  #Text
}
sources: {
	cpython: monitor.#UpstreamSource & {id: "cpython", repository: "https://www.python.org/downloads/", role: "upstream_evidence_only", channels: stable: {id: "stable", ref: "https://www.python.org/downloads/", mode: "release-watch", required: true}}
	cue:     monitor.#UpstreamSource & {id: "cue", repository: "https://github.com/cue-lang/cue", role: "upstream_evidence_only", channels: stable: {id: "stable", ref: "https://api.github.com/repos/cue-lang/cue/releases/latest", mode: "release-watch", required: true}}
}

#RunnerInventory: {
	image:          "ubuntu-24.04"
	imageVersion:   #Text
	actions:        {for id in ["actions/checkout", "actions/setup-python", "cue-lang/setup-cue"] {(id): =~"^[0-9a-f]{40}$"}}
	uvVersion:      #Text
	popplerVersion: "pdftotext version 24.02.0"
}
#Review: {
	discovery: #Digest
	revision:  #Manifest.revision
	receipts:  {for id in ["baseline", "python", "cue", "combined"] {(id): #Digest}}
}

// The workflow specifies a Python minor. This concrete patch and distributor
// build identify the baseline used for reproducible local comparisons.
baselinePolicy: {
	cpython: "3.12.13"
	build:   "20260718"
	cue:     "v0.16.1"
}
matrix: {
	baseline: ["baseline", "baseline"]
	python:   ["candidate", "baseline"]
	cue:      ["baseline", "candidate"]
	combined: ["candidate", "candidate"]
}

#Pair: {
	cpython: #Artifact & {
		tool:        "cpython"
		distributor: "astral-sh/python-build-standalone"
		version:     =~"^3[.][0-9]+[.][0-9]+$"
		let base = "https://github.com/astral-sh/python-build-standalone/releases/download/"
		source: =~"^https://github[.]com/astral-sh/python-build-standalone/releases/download/[0-9]{8}/cpython-[^/]+[.]tar[.]gz$"
		let build = strings.Split(strings.TrimPrefix(source, base), "/")[0]
		source: base + build + "/cpython-" + version + "%2B" + build + "-x86_64-unknown-linux-gnu-install_only.tar.gz"
	}
	cue: #Artifact & {
		tool:        "cue"
		distributor: "cue-lang/cue"
		version:     =~"^v[0-9]+[.][0-9]+[.][0-9]+$"
		source:      "https://github.com/cue-lang/cue/releases/download/\(version)/cue_\(version)_linux_amd64.tar.gz"
	}
}
#Discovery: {
	observedAt: #Text
	artifacts: {
		baseline: #Pair & {
			cpython: {
				version: baselinePolicy.cpython
				source:  "https://github.com/astral-sh/python-build-standalone/releases/download/\(baselinePolicy.build)/cpython-\(version)%2B\(baselinePolicy.build)-x86_64-unknown-linux-gnu-install_only.tar.gz"
			}
			cue: version: baselinePolicy.cue
		}
		candidate: #Pair
	}
	let selected = artifacts.candidate
	observations: {for id in ["cpython", "cue"] {
		(id): #Observation & {source: id, channel: "stable", status: "resolved", version: selected[id].version}
	}}
}
