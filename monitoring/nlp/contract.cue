package monitoringnlp

import (
	"list"
	catalog "github.com/fatb4f/factory:factory"
	architecture "github.com/fatb4f/factory/contracts/architecture:architecture"
)

// Local package entrypoint only. Normative pipeline schemas live in
// contracts/architecture/nlp-monitoring.cue; POC handoff rules live in
// contracts/projects/engineering-pocs/handoff.cue.
#PipelineActivationManifest: architecture.#PipelineActivationManifest
#RawEventRecord:             architecture.#RawEventRecord
#IngestionBatch:             architecture.#IngestionBatch
#NLPSignalRecord:            architecture.#NLPSignalRecord
#NLPExtractionBundle:        architecture.#NLPExtractionBundle
#CoverageGapReport:          architecture.#CoverageGapReport

// Bind the concrete activation manifest mechanically to the live 15-leaf
// catalog so every catalog leaf has an explicit activation wave and no
// unknown leaf ID can drift into the NLP pipeline configuration.
let _catalogLeafIDs = [for l in catalog.monitoringCatalog.leaves {l.id}]
let _manifestLeafIDs = [for l in activation.leaves {l.leafID}]
_sameLeafCount: true & (len(_catalogLeafIDs) == len(_manifestLeafIDs))
_allCatalogLeavesMapped: [for lid in _catalogLeafIDs {
	mapped: true & list.Contains(_manifestLeafIDs, lid)
}]
_noUnknownLeaves: [for lid in _manifestLeafIDs {
	known: true & list.Contains(_catalogLeafIDs, lid)
}]
