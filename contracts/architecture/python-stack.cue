package architecture

// Shared reference architecture for compatibility assessment.
// This is an architecture profile, not a mandate that every OSS project use Python.
#PythonStack: {
    id:      "python-centric"
    version: "1.0.0"
    contracts: {
        language: "CUE"
        role:     "authoritative-contracts-and-constraints"
    }
    generation: {
        role: "projected-types-and-adapters"
    }
    runtime: {
        language: "Python"
        role:     "orchestration-and-integration"
    }
    shell: {
        language: "Xonsh"
        role:     "python-aware-automation"
    }
    models: {
        framework: "Pydantic"
        role:      "runtime-validation-and-serialization"
    }
    extensions: {
        mechanism: "custom-python-modules"
        role:      "domain-logic-and-adapters"
    }
    interchange: {
        formats: ["JSON", "Arrow"]
    }
    storage: {
        format: "Parquet"
        role:   "analytical-snapshots"
    }
    pipeline: ["contract", "type-generation", "adapters", "processing", "validation", "evaluation", "output"]
}
pythonStack: #PythonStack
