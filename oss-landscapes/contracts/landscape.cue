package landscapes

#Evidence: {
    url:        string & !=""
    observedAt: string & !=""
    kind:       "repository" | "release" | "issue" | "proposal" | "specification" | "advisory" | "benchmark" | "community"
    confidence: "high" | "medium" | "low"
}

#Development: {
    id:       string & !=""
    title:    string & !=""
    status:   "pending" | "emerging" | "established" | "resolved"
    summary:  string
    evidence: [...#Evidence]
}

#ForecastTopic: string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#ForecastDirection: "rising" | "steady" | "declining" | "unknown"
#WeeklyForecast: {topic!: #ForecastTopic, direction!: #ForecastDirection, ...}

#Forecast: {
    topic?:         #ForecastTopic
    direction?:     #ForecastDirection
    horizonMonths: 3 | 6 | 12 | 24
    claim:         string
    confidence:    number & >=0 & <=1
    basis:         "observed" | "declared" | "inferred"
    evidence:      [...#Evidence]
}

#AIIntegration: {
    capability: string
    scope:      "native" | "plugin" | "external" | "development" | "planned"
    mechanism:  string
    maturity:   "production" | "experimental" | "proposed" | "inferred"
    execution:  "local" | "hosted" | "hybrid" | "unknown"
    evidence:   [...#Evidence]
}

#Compatibility: {
    classification: "native" | "adapter" | "bridge" | "poor" | "unknown"
    rationale:      string
    evidence:       [...#Evidence]
    score?:         number & >=0 & <=100
    confidence:     "high" | "medium" | "low"
}

#Project: {
    id:           string & !=""
    name:         string & !=""
    repository?:  string
    developments: [...#Development]
    forecasts?:   [...#Forecast]
    ai?:          [...#AIIntegration]
    compatibility?: #Compatibility
}

#Landscape: {
    schemaVersion: "1.0.0"
    id:            string & !=""
    name:          string & !=""
    observedAt:    string & !=""
    scope:         [...string]
    projects:      [...#Project]
    convergence?:  [...{
        projects: [...string]
        mechanism: string
        evidence:  [...#Evidence]
    }]
    monitoring: {
        status: "pending" | "registered" | "failed" | "not-required"
        reference?: string
    }
}
