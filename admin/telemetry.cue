package admin

import (
	"list"
	"strings"
	"github.com/fatb4f/factory/contracts/state"
	upstream "github.com/fatb4f/factory/contracts/state/reconciliation-telemetry:telemetry"
)

// One bounded counter per run. No project, path, revision, receipt or user
// identity belongs in a metric label. Evidence remains independently verifiable.
_adminCapabilities: contract.capabilities
_adminDispositions: list.SortStrings([for key, _ in #Maintenance.on {key}]) & [...state.#CapabilityDisposition]
_adminCounter:      "factory.admin.reconciliation.comparisons"

#AdminMetricAttributes: close({
	"factory.admin.capability"!:  or(_adminCapabilities)
	"factory.admin.disposition"!: or(_adminDispositions)
})

#AdminMetrics: close({
	name!: _adminCounter
	unit!: "{comparison}"
	points!: [...close({
		attributes!: #AdminMetricAttributes
		value!:      int & >0
	})]
	_unique: [for p in points {p.attributes}] & list.UniqueItems()
})

// Executable reference for the Python Counter. Source rows carry only the
// two dimensions, keeping this aggregate separate from private #Sample data.
#AdminMetricProjection: {
	labels!: [...#AdminMetricAttributes]
	snapshot: #AdminMetrics & {
		name: _adminCounter
		unit: "{comparison}"
		points: [for cap in list.SortStrings(_adminCapabilities) for outcome in _adminDispositions
		let n = len([for row in labels
		if row["factory.admin.capability"] == cap && row["factory.admin.disposition"] == outcome {true}])
		if n > 0 {
			attributes: {
				"factory.admin.capability":  cap
				"factory.admin.disposition": outcome
			}
			value: n
		}]
	}
}

// Restricted profile for an optional, separately observed chat inference.
// It cannot be attached to a metric or synthesized by a routine check.
#AdminInferenceMetadata: close({
	"gen_ai.operation.name"!:      "chat"
	"gen_ai.provider.name"!:       "openai" | "anthropic"
	"gen_ai.usage.input_tokens"?:  int & >=0
	"gen_ai.usage.output_tokens"?: int & >=0
})

telemetry: {
	inputs: {
		weaver:  upstream.inputs.weaver
		semconv: upstream.inputs.semconv
		genai: {
			repository:   "https://github.com/open-telemetry/semantic-conventions-genai"
			tag:          "v0.1.0"
			requiresCore: upstream.inputs.semconv.tag & "v1.45.0"
		}
	}
	inference:         {enabledByDefault: false, captureContent: false}
	provesConvergence: false
	// No external registry references. Weaver checks the local metric alone.
	manifest: {
		file_format: "definition_manifest/2.0"
		description: "Factory admin offline comparison counters"
		schema_url:  "https://github.com/fatb4f/factory/schemas/admin/0.1.0"
	}
	model: groups: [{
		id:          "metric.\(_adminCounter)"
		type:        "metric"
		metric_name: _adminCounter
		instrument:  "counter"
		unit:        "{comparison}"
		stability:   "development"
		brief:       "Number of completed comparisons grouped by capability and disposition."
		attributes: [for dim in [
			{id: "capability", brief: "Compared capability.", values: _adminCapabilities},
			{id: "disposition", brief: "Comparison outcome.", values: _adminDispositions},
		] {
			id:                "factory.admin.\(dim.id)"
			brief:             dim.brief
			requirement_level: "required"
			stability:         "development"
			type: members: [for symbol in dim.values {
				id:        strings.Replace(symbol, "-", "_", -1)
				value:     symbol
				brief:     symbol
				stability: "development"
			}]
		}]
	}]
}
