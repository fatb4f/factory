package landscapes

// Each object selects material fields from the validated input. Lists use the
// same selection for each element. "*" preserves keys in data-keyed maps.
let scalar = true
let evidenceFields = {url: scalar, kind: scalar, confidence: scalar}
let forecast = {
	topic:      scalar, direction: scalar, basis: scalar, horizonMonths: scalar
	confidence: scalar, evidence:  evidenceFields
}
let aiRole = {status: scalar, execution: scalar, evidence: evidenceFields, release: evidenceFields}
let assessment = {
	domains: scalar, benchmarks: scalar, maturity: scalar, stage: scalar
	findings: {basis: scalar, confidence: scalar, evidence: evidenceFields}
	merge: evidenceFields, release: evidenceFields, qualification: evidenceFields
	momentum: {
		direction: scalar, metric:          scalar, previousValue: scalar, currentValue: scalar
		previous:  evidenceFields, current: evidenceFields
	}
	ai: {"*": aiRole}
	forecasts: forecast & {scenario: scalar}
	competencies: {
		domain:                scalar, status:           scalar, evidence: evidenceFields, authorizationBasis: scalar
		authorizationEvidence: evidenceFields, artifact: evidenceFields
	}
}

materialComparison: {
	version: "1.0.0"
	fields: {
		observations: {source: scalar, channel: scalar, status: scalar, version: scalar, head_commit: scalar, evidence: scalar}
		snapshot: {
			id: scalar, scope: scalar
			projects: {
				id: scalar, repository: scalar
				developments: {id: scalar, status: scalar, evidence: evidenceFields}
				forecasts: forecast
				ai: {capability: scalar, scope: scalar, maturity: scalar, execution: scalar, evidence: evidenceFields}
				compatibility: {classification: scalar, score: scalar, confidence: scalar, evidence: evidenceFields}
			}
			convergence: {projects: scalar, evidence: evidenceFields}
		}
		training: {
			offers: {
				benchmark: scalar, issuer: scalar, credential: scalar, name: scalar, evidence: evidenceFields
				costs: {component: scalar, status: scalar, amount: scalar, currency: scalar, delivery: scalar, region: scalar, tax: scalar, evidence: evidenceFields}
			}
			benchmarkGaps: {"*": false} // Keep the benchmark identity, omit explanatory prose.
			projects: {"*": assessment}
		}
	}
}
