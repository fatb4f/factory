package telemetry

import (
	"list"
	"strings"
	"github.com/fatb4f/factory/compute"
	"github.com/fatb4f/factory/contracts/state"
	stack "github.com/fatb4f/factory/python-stack:pythonstack"
)

// Candidate inputs for the offline fixture. Resolution and runtime conformance
// require separate qualification. The complete transitive uv.lock and prepared
// artifacts must be available before running that qualification offline.
inputs: {
	uv:     "0.13.13"
	python: "3.15.2"
	weaver: {
		repository: "https://github.com/open-telemetry/weaver"
		tag:        "v0.29.0"
		revision:   "b53b64a67a6e6f452046471ccfc117d8f6db416b"
		archive:    "weaver-x86_64-unknown-linux-gnu.tar.xz"
		digest:     "sha256:4d15f5cd47ff667b4a7b373c4c0ecfaeb1e8f4718a41e239ccae6a9833831da2"
	}
	semconv: {
		repository: "https://github.com/open-telemetry/semantic-conventions"
		tag:        "v1.45.0"
		revision:   "fb30ca17193b551473b1f43c315482918ab6987c"
		schemaURL:  "https://opentelemetry.io/schemas/1.45.0"
	}
}

pythonProject: stack.#IndependentPyproject & {
	source: {
		name:           "factory-reconciliation-telemetry-fixture"
		version:        "0.1.0"
		requiresPython: "==\(inputs.python)"
		build:          null
		dependencies: [for packageName in ["opentelemetry-api", "opentelemetry-sdk"] {
			name:    packageName
			version: "1.46.1"
			selection: {
				kind:      "exception"
				rationale: "Matched candidate API/SDK release for offline qualification."
				evidence:  "https://pypi.org/pypi/\(packageName)/1.46.1/json"
			}
		}]
		extras:      {}
		groups:      {}
		scripts:     {}
		entryPoints: {}
	}
	resolution: mode: "independent"
}

execution: {
	mode:           "synthetic-offline"
	uvArguments:    ["run", "--locked", "--offline"]
	spanExporter:   "InMemorySpanExporter"
	metricReader:   "InMemoryMetricReader"
	weaverChecks:   ["check", "generate", "diff", "live-check"]
	liveCheckInput: "local-file"
}

_capabilities: list.SortStrings([for capability, _ in compute.reconciliation.rows {capability}])
_dispositions: ["agreement", "confirmed-drift", "missing-evidence", "inapplicable"] & [...state.#CapabilityDisposition]

// Private source, client and execution identities have no metric dimension.
#MetricAttributes: close({
	"factory.reconciliation.capability":  or(_capabilities)
	"factory.reconciliation.disposition": or(_dispositions)
})

_manifestVersion: "0.1.0"
// Export manifest to model/manifest.yaml and model to model/reconciliation.yaml
// with cue export --out yaml. Place the pinned semconv sources at upstream/.
// From the fixture's model/ directory run weaver registry check -r . so the
// dependency path below resolves against Weaver's working directory.
manifest: {
	file_format:  "definition_manifest/2.0"
	description:  "Factory offline reconciliation fixture"
	schema_url:   "https://github.com/fatb4f/factory/schemas/reconciliation/\(_manifestVersion)"
	dependencies: [{schema_url: inputs.semconv.schemaURL, registry_path: "../upstream/model"}]
}

_spanName:   "factory.reconciliation.run"
_metricName: "factory.reconciliation.comparisons"
model: groups: [{
	id:        "span.factory.reconciliation.run"
	type:      "span"
	brief:     "One synthetic reconciliation run."
	stability: "development"
	span_kind: "internal"
	span_name: templates: [_spanName]
	attributes: [{ref: "error.type", requirement_level: "opt_in"}]
}, {
	id:          "metric.factory.reconciliation.comparisons"
	type:        "metric"
	brief:       "Number of comparisons reported in a reconciliation run."
	stability:   "development"
	metric_name: _metricName
	instrument:  "counter"
	unit:        "{comparison}"
	attributes: [for item in [
		{name: "capability", brief: "Governed capability under comparison.", values: _capabilities},
		{name: "disposition", brief: "Result of the capability comparison.", values: _dispositions},
	] {
		id:                "factory.reconciliation.\(item.name)"
		brief:             item.brief
		requirement_level: "required"
		stability:         "development"
		type: members: [for member in item.values {
			id:        strings.Replace(member, "-", "_", -1)
			value:     member
			brief:     member
			stability: "development"
		}]
	}]
}]

// Expected thresholds only. Independent, complete fixture receipts provide
// the numerators and denominators; telemetry sampling cannot establish a pass.
targets: {
	canonicalProjectIdentityCollisions:   0
	duplicateBindings:                    0
	undeclaredDependencyAcquisitions:     0
	falsePositiveAdmissions:              0
	crossWorktreeInterference:            0
	privateIdentifierLeaksInMetricLabels: 0
	seededDriftDetectionPercent:          100
	requiredInstructionCoveragePercent:   100
}

#CoverageArtifact: {
	digest!: state.#SHA256
	cases!:  [state.#Slug, ...state.#Slug] & list.UniqueItems()
}

// Retain the fixture manifest and independent offline result outside the
// metric stream. Their digests identify the source artifacts for replay.
#PassingCoverage: {
	evidence!: {
		target!:  "seeded-drift" | "conversation" | "execution" | "review"
		fixture!: #CoverageArtifact
		result!:  #CoverageArtifact
		if target == "seeded-drift" {method!: "offline-reconciler-output"}
		if target != "seeded-drift" {method!: "offline-instruction-probe"}
		_separateArtifacts: true & (fixture.digest != result.digest)
		_sameCases:         true & (list.SortStrings(fixture.cases) == list.SortStrings(result.cases))
	}
	required!: len(evidence.fixture.cases)
	verified!: len(evidence.result.cases)
}

#PassingQualification: close({
	completeFixtureAccounting!:  true
	negativeAdmissionCases!:     int & >0
	distinctWorktreesExercised!: int & >=2
	inventoryPasses!:            int & >=2
	counts!: {
		for metric, threshold in targets if threshold == 0 {
			"\(metric)"!: 0
		}
	}
	seededDrift!: #PassingCoverage & {evidence!: target!: "seeded-drift"}
	instructions!: {
		for scope in ["conversation", "execution", "review"] {
			"\(scope)"!: #PassingCoverage & {evidence!: target!: scope}
		}
	}
})
