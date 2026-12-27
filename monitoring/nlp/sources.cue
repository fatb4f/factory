package monitoringnlp

// Contract-driven activation manifest and source registry for the custom NLP
// signal and engineering monitoring stack.
//
// Audit strategy:
//   - Wave 1 activates the 6 highest-signal leaves spanning government/policy,
//     engineering/industrial, and financial/business domains.
//   - Wave 2 covers local prototyping/repurposing (montreal-maker-resources)
//     and OSS compatibility tracking (oss-landscapes) after Wave 1 is proven.
//   - Deferred leaves keep their dedicated authorities (defensive Cyber watch
//     and specialized research monitors) without bloating the NLP refactor.
activation: #PipelineActivationManifest & {
	apiVersion: "factory.nlp-monitoring-activation/v1"

	leaves: [
		// --- Wave 1: High-Signal Activation Core (6 leaves) ---
		{
			leafID:            "industrial-signals"
			wave:              "wave-1"
			category:          "engineering-industrial"
			rationale:         "Primary source of funded industrial projects, federal/Quebec grants, capacity expansions, and technology adoption milestones."
			sourceIDs:         ["nrcan-industrial-news", "ised-innovation-awards", "gc-grants-bulk", "canadabuys-tenders", "world-industrial-signals-manifest"]
			pocHandoffAllowed: true
		},
		{
			leafID:            "industrial-constraints"
			wave:              "wave-1"
			category:          "engineering-industrial"
			rationale:         "Surfaces explicit physical, supply-chain, grid, regulatory, and deployment bottlenecks required to ground engineering POC hypotheses."
			sourceIDs:         ["hydro-quebec-grid-notices", "nrcan-industrial-news", "quebec-circular-electronics", "world-industrial-constraints-manifest"]
			pocHandoffAllowed: true
		},
		{
			leafID:            "engineering-signals"
			wave:              "wave-1"
			category:          "engineering-industrial"
			rationale:         "Captures concrete engineering mechanisms, power-electronics/packaging pilots, test results, and failure analyses that establish technical feasibility."
			sourceIDs:         ["nrc-technical-pilots", "c2mi-cmc-tech-transfer", "quebec-circular-electronics", "world-engineering-signals-manifest"]
			pocHandoffAllowed: true
		},
		{
			leafID:            "canada-clean-energy"
			wave:              "wave-1"
			category:          "government-policy"
			rationale:         "Tracks federal and Quebec clean electricity, grid modernization, storage, and electrification initiatives driving industrial engineering demand."
			sourceIDs:         ["hydro-quebec-grid-notices", "digital-clean-energy-announcements", "nrcan-industrial-news", "world-canada-clean-energy-manifest"]
			pocHandoffAllowed: true
		},
		{
			leafID:            "canada-climate-readiness"
			wave:              "wave-1"
			category:          "government-policy"
			rationale:         "Tracks adaptation grants, resilience standards, and electrical/infrastructure readiness obligations across Canada and Quebec."
			sourceIDs:         ["fcm-climate-adaptation", "world-canada-climate-readiness-manifest"]
			pocHandoffAllowed: true
		},
		{
			leafID:            "financial-signals"
			wave:              "wave-1"
			category:          "financial-business"
			rationale:         "Wave-1 priority-weight and capital-allocation leaf; kept research-only in registry until an initial issuer universe is admitted, surfacing an explicit coverage gap when unconfigured."
			sourceIDs:         ["sedar-capital-filings"]
			pocHandoffAllowed: false
		},

		// --- Wave 2: Local Maker & OSS Technical Context (2 leaves) ---
		{
			leafID:            "montreal-maker-resources"
			wave:              "wave-2"
			category:          "engineering-industrial"
			rationale:         "Local prototyping, repair, and electronics-repurposing bench access (FOULAB, LESPACEMAKER, Benny Fab, Repair Café Montréal); downstream execution context."
			sourceIDs:         ["montreal-maker-seed-roster"]
			pocHandoffAllowed: false
		},
		{
			leafID:            "oss-landscapes"
			wave:              "wave-2"
			category:          "engineering-industrial"
			rationale:         "Already governed by dedicated 13-scope upstream-monitor registration and replay harness; integrate into NLP triage in Wave 2."
			sourceIDs:         []
			pocHandoffAllowed: false
		},

		// --- Deferred: Dedicated Defensive / Specialized Research Leaves (7 leaves) ---
		{
			leafID:            "security-standards"
			wave:              "deferred"
			category:          "security-defensive"
			rationale:         "Covered by dedicated OSS security-standards registration and defensive adapter."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "global-cyber-incidents"
			wave:              "deferred"
			category:          "security-defensive"
			rationale:         "Covered by dedicated daily Cyber watch and Monday TTP review chain."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "canadian-surveillance"
			wave:              "deferred"
			category:          "security-defensive"
			rationale:         "Covered by dedicated daily Cyber watch and Monday TTP review chain."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "ctrl-upstreams"
			wave:              "deferred"
			category:          "specialized-research"
			rationale:         "Research-only upstream intelligence with its own sealed profile."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "epistemic-plant"
			wave:              "deferred"
			category:          "specialized-research"
			rationale:         "Research-only bootstrap upstream intelligence with its own sealed profile."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "biochemical-wearables"
			wave:              "deferred"
			category:          "specialized-research"
			rationale:         "Specialized research-only domain outside Wave 1 industrial/energy engineering focus."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
		{
			leafID:            "uqam-catalog"
			wave:              "deferred"
			category:          "specialized-research"
			rationale:         "Academic catalog baseline with its own institutional graph contract."
			sourceIDs:         []
			pocHandoffAllowed: false
		},
	]

	sources: [
		{
			id:            "nrcan-industrial-news"
			title:         "Natural Resources Canada clean energy and critical minerals releases"
			category:      "government-policy"
			targetLeaves:  ["industrial-signals", "industrial-constraints", "canada-clean-energy"]
			connector:     "fixture-bundle"
			publisher:     "Natural Resources Canada"
			channel:       "nrcan"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://www.canada.ca/en/natural-resources-canada/news.html"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["clean-energy", "grid-power", "critical-minerals", "r-and-d"]
			notes:         "Federal announcements covering clean energy pilots, grid constraints, and critical mineral R&D."
		},
		{
			id:            "ised-innovation-awards"
			title:         "ISED & Quebec industrial R&D grant and pilot announcements"
			category:      "government-policy"
			targetLeaves:  ["industrial-signals", "engineering-signals"]
			connector:     "fixture-bundle"
			publisher:     "Innovation, Science and Economic Development Canada"
			channel:       "ised"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://ised-isde.canada.ca/site/ised/en"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["r-and-d", "ai", "advanced-packaging", "clean-energy"]
		},
		{
			id:            "gc-grants-bulk"
			title:         "Government of Canada proactive grants and contributions disclosures"
			category:      "government-policy"
			targetLeaves:  ["industrial-signals", "canada-clean-energy"]
			connector:     "csv-bulk"
			publisher:     "Government of Canada"
			channel:       "awards"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://search.open.canada.ca/grants/"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["r-and-d", "clean-energy", "climate-readiness"]
		},
		{
			id:            "canadabuys-tenders"
			title:         "CanadaBuys federal procurement tenders and awards"
			category:      "government-policy"
			targetLeaves:  ["industrial-signals", "industrial-constraints"]
			connector:     "json-feed"
			publisher:     "Public Services and Procurement Canada"
			channel:       "procurement"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://canadabuys.canada.ca/en/tender-opportunities"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["grid-power", "clean-energy", "r-and-d"]
		},
		{
			id:            "hydro-quebec-grid-notices"
			title:         "Hydro-Québec distribution modernization, interconnection, and peak-load notices"
			category:      "engineering-industrial"
			targetLeaves:  ["canada-clean-energy", "industrial-constraints", "engineering-signals"]
			connector:     "fixture-bundle"
			publisher:     "Hydro-Québec"
			channel:       "open-data"
			sourceDomain:  "world.canada-clean-energy"
			baseURL:       "https://donnees.hydroquebec.com/"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["clean-energy", "grid-power", "climate-readiness", "r-and-d"]
		},
		{
			id:            "digital-clean-energy-announcements"
			title:         "DIGITAL / Canadian innovation cluster clean-grid project announcements"
			category:      "financial-business"
			targetLeaves:  ["canada-clean-energy", "industrial-signals"]
			connector:     "fixture-bundle"
			publisher:     "DIGITAL"
			channel:       "project-announcement"
			sourceDomain:  "world.canada-clean-energy"
			baseURL:       "https://digitalsupercluster.ca/"
			admissionRole: "asserted-event"
			enabled:       true
			themes:        ["clean-energy", "grid-power", "ai"]
		},
		{
			id:            "nrc-technical-pilots"
			title:         "NRC and institutional power-electronics and pilot test records"
			category:      "engineering-industrial"
			targetLeaves:  ["engineering-signals", "industrial-constraints"]
			connector:     "fixture-bundle"
			publisher:     "National Research Council Canada"
			channel:       "nrc"
			sourceDomain:  "world.engineering-signals"
			baseURL:       "https://nrc.canada.ca/en/research-development"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["r-and-d", "grid-power", "advanced-packaging", "electronics-repurposing"]
		},
		{
			id:            "c2mi-cmc-tech-transfer"
			title:         "C2MI and CMC Microsystems packaging and electronics pilot records"
			category:      "engineering-industrial"
			targetLeaves:  ["engineering-signals", "industrial-signals"]
			connector:     "fixture-bundle"
			publisher:     "C2MI"
			channel:       "c2mi"
			sourceDomain:  "world.engineering-signals"
			baseURL:       "https://www.c2mi.ca/en/"
			admissionRole: "asserted-event"
			enabled:       true
			themes:        ["advanced-packaging", "r-and-d", "ai"]
		},
		{
			id:            "quebec-circular-electronics"
			title:         "Quebec circular economy and electronics repurposing pilot records"
			category:      "government-policy"
			targetLeaves:  ["engineering-signals", "industrial-constraints", "industrial-signals"]
			connector:     "fixture-bundle"
			publisher:     "RECYC-QUÉBEC"
			channel:       "circular-pilots"
			sourceDomain:  "world.engineering-signals"
			baseURL:       "https://www.recyc-quebec.gouv.qc.ca/"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["electronics-repurposing", "r-and-d", "clean-energy"]
		},
		{
			id:            "fcm-climate-adaptation"
			title:         "FCM Green Municipal Fund and Quebec/Canada climate adaptation grants"
			category:      "government-policy"
			targetLeaves:  ["canada-climate-readiness"]
			connector:     "fixture-bundle"
			publisher:     "Federation of Canadian Municipalities"
			channel:       "adaptation-awards"
			sourceDomain:  "world.canada-climate-readiness"
			baseURL:       "https://greenmunicipalfund.ca/"
			admissionRole: "asserted-event"
			enabled:       true
			themes:        ["climate-readiness"]
		},
		{
			id:            "sedar-capital-filings"
			title:         "Canadian issuer financing disclosures and capital allocation filings"
			category:      "financial-business"
			targetLeaves:  ["financial-signals"]
			connector:     "json-feed"
			publisher:     "SEDAR+"
			channel:       "regulatory-filing"
			sourceDomain:  "world.financial-signals"
			baseURL:       "https://www.sedarplus.ca/"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["clean-energy", "r-and-d", "ai"]
			notes:         "Awaiting explicit initial issuer universe admission under world.financial-signals; records a material coverage gap until configured."
		},
		{
			id:            "syndicated-news-wire"
			title:         "Syndicated newswire discovery feed (deduplication test and lead surface)"
			category:      "financial-business"
			targetLeaves:  ["industrial-signals", "canada-clean-energy"]
			connector:     "fixture-bundle"
			publisher:     "Newswire Syndication"
			channel:       "syndicated-wire"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://www.newswire.ca/"
			admissionRole: "discovery-only"
			enabled:       true
			themes:        ["clean-energy", "grid-power", "r-and-d"]
			notes:         "Discovery-only syndication surface; collapses into primary records during deduplication and never independently mints an admitted engineering mechanism."
		},
		{
			id:            "montreal-maker-seed-roster"
			title:         "Montréal makerspace and community repair seed roster"
			category:      "engineering-industrial"
			targetLeaves:  ["montreal-maker-resources"]
			connector:     "html-announcement"
			publisher:     "Montréal Maker Network"
			channel:       "maker-seed"
			sourceDomain:  "monitoring.montreal-maker-resources"
			baseURL:       "https://foulab.org/"
			admissionRole: "asserted-event"
			enabled:       false
			themes:        ["electronics-repurposing", "r-and-d"]
			notes:         "Wave 2 activation; references monitoring/montreal-maker-resources/sources.cue."
		},
		{
			id:            "world-industrial-signals-manifest"
			title:         "Retained world/industrial-signals event-watch manifests"
			category:      "engineering-industrial"
			targetLeaves:  ["industrial-signals"]
			connector:     "world-manifest"
			publisher:     "Factory World Monitor"
			channel:       "retained-manifest"
			sourceDomain:  "world.industrial-signals"
			baseURL:       "https://github.com/fatb4f/factory/tree/main/world/industrial-signals/runs"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["critical-minerals", "r-and-d", "clean-energy"]
		},
		{
			id:            "world-industrial-constraints-manifest"
			title:         "Retained world/industrial-constraints event-watch bundles"
			category:      "engineering-industrial"
			targetLeaves:  ["industrial-constraints"]
			connector:     "world-manifest"
			publisher:     "Factory World Monitor"
			channel:       "retained-manifest"
			sourceDomain:  "world.industrial-constraints"
			baseURL:       "https://github.com/fatb4f/factory/tree/main/world/industrial-constraints/runs"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["critical-minerals", "grid-power", "r-and-d"]
		},
		{
			id:            "world-engineering-signals-manifest"
			title:         "Retained world/engineering-signals event-watch manifests"
			category:      "engineering-industrial"
			targetLeaves:  ["engineering-signals"]
			connector:     "world-manifest"
			publisher:     "Factory World Monitor"
			channel:       "retained-manifest"
			sourceDomain:  "world.engineering-signals"
			baseURL:       "https://github.com/fatb4f/factory/tree/main/world/engineering-signals/runs"
			admissionRole: "primary-record"
			enabled:       true
			themes:        ["advanced-packaging", "r-and-d", "grid-power"]
		},
		{
			id:            "world-canada-clean-energy-manifest"
			title:         "Retained world/canada-clean-energy event-watch manifests"
			category:      "government-policy"
			targetLeaves:  ["canada-clean-energy"]
			connector:     "world-manifest"
			publisher:     "Factory World Monitor"
			channel:       "retained-manifest"
			sourceDomain:  "world.canada-clean-energy"
			baseURL:       "https://github.com/fatb4f/factory/tree/main/world/canada-clean-energy/runs"
			admissionRole: "asserted-event"
			enabled:       true
			themes:        ["clean-energy", "grid-power"]
		},
		{
			id:            "world-canada-climate-readiness-manifest"
			title:         "Retained world/canada-climate-readiness event-watch manifests"
			category:      "government-policy"
			targetLeaves:  ["canada-climate-readiness"]
			connector:     "world-manifest"
			publisher:     "Factory World Monitor"
			channel:       "retained-manifest"
			sourceDomain:  "world.canada-climate-readiness"
			baseURL:       "https://github.com/fatb4f/factory/tree/main/world/canada-climate-readiness/runs"
			admissionRole: "asserted-event"
			enabled:       true
			themes:        ["climate-readiness"]
		},
	]
}
