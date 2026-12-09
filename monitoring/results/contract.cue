package results

import "time"

// Minimal normalized, source-qualified monitoring output.
#NonEmpty: string & !=""
#Result: {
    schemaVersion: "factory.monitoring-result/v1"
    taskID: #NonEmpty
    targetID: #NonEmpty
    runID: #NonEmpty
    observedAt: time.Time
    source: {
        uri: #NonEmpty
        recordID: #NonEmpty
        acquiredAt: time.Time
    }
    coverage: "complete" | "partial" | "blocked"
    assessment: "supported" | "contradicted" | "insufficient-evidence"
    title: #NonEmpty
    summary: #NonEmpty
    if coverage != "complete" {
        gapReason: #NonEmpty
    }
}
#Run: {
    schemaVersion: "factory.monitoring-run/v1"
    taskID: #NonEmpty
    targetID: #NonEmpty
    runID: #NonEmpty
    generatedAt: time.Time
    results: [...#Result]
    for r in results {
        taskID: taskID
        targetID: targetID
        runID: runID
    }
}
