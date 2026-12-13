package modules

import "list"

// This is the adapter boundary. Python projects only the finite vocabulary.
// CUE still validates structured inputs and computes each assessment.
#Projection: {
	serialization: {
		adapter:    "admin/scripts/contract_io.py"
		input:      "exact-snapshot"
		package:    "./admin/contracts"
		expression: "contract"
		format:     "json"
		schema:     "#Contract"
	}
	generator: "admin/scripts/project_types.py"
	generated: "admin/scripts/generated.py"
	vocabulary: {
		Capability:  #Capabilities
		Disposition: list.SortStrings([for key, _ in #Maintenance.on {key}])
		Status:      list.SortStrings([for key, _ in #CI.statuses {key}])
	}
	adapters: {
		observe: {path: "admin/scripts/observe.py", output: "#Measurement"}
		reconcile: {
			seals:     "#Observation"
			path:      "admin/scripts/reconcile.py"
			modes:     ["check", "record", "replay"]
			validates: ["#History", "#Transition", "#Assessment", "#AdminMetricProjection"]
		}
		telemetry: {
			path:     "admin/scripts/telemetry.py"
			registry: ["contract.observability.manifest", "contract.observability.model"]
			format:   "yaml"
			metric:   "#AdminMetrics"
		}
	}
}
