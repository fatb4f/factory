package admin

// Shared tooling. No project, scheduler, workspace or domain admission.
contract: {
	apiVersion:    "factory.admin/v1"
	governance:    #Governance
	maintenance:   #Maintenance
	ci:            #CI
	inventory:     fixture
	capabilities:  ["pyproject", "uv-lock", "lock-freshness"]
	evidence:      {algorithm: "sha256", externalCheckpoint: true, order: "append-only"}
	observability: telemetry
	comparison:    "contracts/state/capability-reconciliation.cue#CapabilityComparison"
	reference:     {repository: "fatb4f/lattice", revision: "4148dc1a2d1adfa0782e93e89ea402ce41c56d35"}
}
