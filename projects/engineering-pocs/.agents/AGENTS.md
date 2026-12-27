# engineering-pocs execution procedure

Semantic authority is `contracts/projects/engineering-pocs/`.

This project owns Factory decisions about what to prototype or test. World domains observe reality; this project decides what Factory should build.

Current execution is `contract-only`; the registry task is disabled.

A future POC qualification must begin from an admitted engineering path plus an explicit industrial problem. Initiative demand and resource-allocation candidates may raise priority, but neither may substitute for the engineering mechanism or industrial problem evidence. `poc-candidate` dispositions from engineering watch are hypotheses only.

A POC becomes `prototype-ready` only when its proposition, bounded test, expected learning, and falsifiers are explicit and material source-domain coverage gaps do not invalidate the experiment rationale.

Gated NLP pipeline handoff payloads are governed by `contracts/projects/engineering-pocs/handoff.cue` (`#POCHandoffBundle`, `#POCCandidateHandoff`, and `#PrototypeReadyPromotionGate`) and land under `projects/engineering-pocs/candidates/` strictly in state `proposed` (`entryDisposition: "poc-candidate"`). Promotion records (`proposition`, `boundedTest`, `expectedLearning`, `falsifiers`, and optional `grantEvidencePackage`) remain reusable as future Quebec student-grant or SR&ED evidence if a pilot is selected, while keeping downstream bench/hardware and corporate structure outside the monitoring pipeline.
