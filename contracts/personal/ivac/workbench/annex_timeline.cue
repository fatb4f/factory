package ivacworkbench

import (
	"crypto/sha256"
	"encoding/hex"
	"list"
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
)

// The forward walk uses candidate regulatory references. The reverse walk
// starts with the full inventory, including items with no regulatory route.
annexTimelineSequence: {
	forward: ["unit", "severityMarker", "criterionPassage", "question", "evidenceRole",
		"finding", "activityAndSupport", "transitions", "owner", "sourceAnchor"]
	reverse: ["sourceAnchor", "disposition", "candidateRoutes"]
}

// A reviewer nominates a criterion passage and a severity marker. Neither
// proximity on the page nor a shared finding establishes class membership.
#AnnexRoute: close({
	questionID: ivac.#ID
	findingID:  ivac.#ID
	severity:   #IndexMarkRef
	criterion: close({block: ivac.#ID, passage: ivac.#ID})
	rationale: ivac.#ID
})

#AnchorReview: close({
	disposition: "linked"
	routes: [#AnnexRoute, ...#AnnexRoute]
}) | close({
	disposition: "unrelated" | "unresolved" | "inaccessible"
	reason:      ivac.#ID
})

// Supply verified package rows and a private, byte-checked assessment.
// An anchor is counted once even when several questions use it.
#AnnexITimelineReview: {
	unit:        ivac.#ID
	acquisition: #TimelineAcquisition
	assessment:  #ActivityAssessment
	// Read these counts from the trusted ingestion receipt before filtering.
	receipt: close({
		dataset_id:             ivac.#RegulatoryDigest
		events:                 int & >=0
		evidence_anchors:       int & >=0
		assessment_comparisons: int & >=0
	})
	anchors: [...#TimelineAnchorRow]
	comparisons: [...#TimelineComparisonRow]
	reviews: [string]: #AnchorReview

	let pkg = acquisition
	let assessed = assessment
	let idx = assessed.index
	let d = idx.input
	let selected = unit
	let rows = anchors
	let decisions = reviews
	if unit != "" && pkg.dataset_id != "" && d.version != "" && idx.corpus.textDigest != "" {
		_counts: receipt & {
			dataset_id:             pkg.dataset_id
			events:                 len(pkg.exchange.timeline)
			evidence_anchors:       len(rows)
			assessment_comparisons: len(comparisons)
		}
		_baseline: pkg.dataset_id & "sha256:\(d.baseline)"
		_unit:     true & (idx.catalog.I[selected] != _|_)
		_ids: true & list.UniqueItems([for a in rows {a.anchor_id}])
		_positions: true & list.UniqueItems([for a in rows {[a.owner_kind, a.owner_id, a.position]}])
		_owners: {
			event: {for e in pkg.exchange.timeline {(e.id): e}}
			assessment: {for a in pkg.exchange.assessments {(a.id): true}}
			vector: {for v in pkg.exchange.sequelae_vectors {(v.id): true}}
			comparison: {for c in comparisons {(c.comparison_id): true}}
		}
		_comparisonIDs: true & list.UniqueItems([for c in comparisons {c.comparison_id}])
		_comparisonScope: [for c in comparisons {pkg.dataset_id & c.dataset_id}]
		_sources: {for s in pkg.exchange.sources {(s.id): s}}
		_inventory: {for a in rows {(a.anchor_id): a}}
		_extra: [for id, _ in decisions {true & (_inventory[id] != _|_)}]
		// Event references are independently enumerable, even when no route exists.
		_eventSlots: {for a in rows if a.owner_kind == "event" {
			(a.owner_id): "\(a.position)": a.anchor_id
		}}
		_required: [for e in pkg.exchange.timeline for i, _ in e.evidence {
			true & (_eventSlots[e.id]["\(i)"] != _|_)
		}]
		_checks: [for a in rows {
			dataset:  pkg.dataset_id & a.dataset_id
			owner:    true & (_owners[a.owner_kind][a.owner_id] != _|_)
			decision: true & (decisions[a.anchor_id] != _|_)
			if a.source_id != null {source: true & (_sources[a.source_id] != _|_)}
			if a.owner_kind == "event" {
				let event = _owners.event[a.owner_id]
				position: a.position & >=0 & <len(event.evidence)
				span: event.evidence[a.position] & {
					source_id: a.source_id, page: a.page, text_path: a.text_path
					start:     a.start, end:      a.end, quote:      a.quote, review: a.review
				}
			}
			let verdict = decisions[a.anchor_id]
			if verdict.disposition == "linked" {
				exact:      a.integrity & "exact-verified"
				sourceID:   a.source_id & ivac.#ID
				textDigest: a.text_sha256 & ivac.#RegulatoryDigest
				start:      a.start & int & >=0
				end:        a.end & int & >start
				quote:      a.quote & ivac.#ID
				// Match an acquired page or a native payload, never an arbitrary path.
				descriptor: [for table in [pkg.pages, pkg.payloads] for _, page in table
					if page.source_id == a.source_id && page.text_path == a.text_path && page.text_sha256 == a.text_sha256 {
						within: true & (a.end <= page.character_count)
						if page.page != _|_ {number: page.page & a.page}
						if page.page == _|_ {unpaged: a.page & null}
					}] & [_, ...]
				let doc = d.documents[a.source_id]
				element: doc.elements[a.anchor_id].digest & hex.Encode(sha256.Sum256(a.quote))
				if doc.representation == "original" {
					original: doc.digest & _sources[a.source_id].raw_sha256
				}
				unique: true & list.UniqueItems([for r in verdict.routes {[r.questionID, r.findingID, r.severity, r.criterion]}])
				links: [for r in verdict.routes {
					let s = r.severity
					let c = r.criterion
					let q = d.questions[r.questionID]
					target: [for t in q.targets if t.annex == "I" && t.elementID == selected if t.focus != _|_ if t.focus == s {true}] & [_, ...]
					kind:    idx.catalog.blocks[s.block].passages[s.passage].marks[s.mark].kind & "severity"
					owned:   true & list.Contains(idx.catalog.I[selected].blocks, c.block)
					passage: true & (idx.catalog.blocks[c.block].passages[c.passage] != _|_)
					role:    idx.paths.byDocument[a.source_id][a.anchor_id][r.findingID][r.questionID].I[selected] & ("evidence" | "contrary")
				}]
			}
		}]

		// Both indexes refer to the same route rows. Preserve unlinked anchors
		// and events with zero anchors independently of the positive join.
		projection: {
			version:      "ivac.annex-timeline/v1"
			sequence:     annexTimelineSequence
			dataset:      pkg.dataset_id
			annex:        "I"
			unit:         selected
			corpusDigest: idx.corpus.textDigest
			adjudication: "not-determined"
			coverage: {
				events: len(pkg.exchange.timeline)
				eventsWithoutEvidence: [for e in pkg.exchange.timeline if len(e.evidence) == 0 {e.id}]
				anchors: len(rows)
				for state in ["linked", "unrelated", "unresolved", "inaccessible"] {
					(state): len([for _, v in decisions if v.disposition == state {true}])
				}
				upstreamGaps:     pkg.exchange.gaps
				upstreamCoverage: pkg.exchange.coverage
			}
			byEvent: {for e in pkg.exchange.timeline {
				(e.id): {
					date:   e.normalized_start
					label:  e.date_label
					status: e.evidence_status
					anchorIDs: [for i, _ in e.evidence {_eventSlots[e.id]["\(i)"]}]
				}
			}}
			byAnchor: {for a in rows {
				(a.anchor_id): {
					owner:      a.owner_kind, ownerID: a.owner_id, sourceID: a.source_id
					integrity:  a.integrity
					review:     a.review
					page:       a.page
					textDigest: a.text_sha256
					if a.source_id != null {originalDigest: _sources[a.source_id].raw_sha256}
					start:       a.start
					end:         a.end
					disposition: decisions[a.anchor_id].disposition
					if decisions[a.anchor_id].reason != _|_ {reason: decisions[a.anchor_id].reason}
					if a.owner_kind == "event" {date: _owners.event[a.owner_id].normalized_start}
				}
			}}
			byUnit: (selected): {}
			for a in rows if decisions[a.anchor_id].disposition == "linked" for i, r in decisions[a.anchor_id].routes {
				let fid = r.findingID
				let qid = r.questionID
				let role = idx.paths.byDocument[a.source_id][a.anchor_id][fid][qid].I[selected]
				let s = r.severity
				let c = r.criterion
				byUnit: (selected): (s.block): (s.passage): (s.mark): (c.block): (c.passage): (qid): (role): (fid): (a.anchor_id): "\(i)": true
				byAnchor: (a.anchor_id): routes: "\(i)": {
					r
					evidenceRole: role
					state:        "candidate"
					gaps:         d.questions[qid].gaps
					period:       d.findings[fid].period
					statement:    d.findings[fid].statement
					basis:        d.findings[fid].basis
					limits:       d.findings[fid].limits
					activities: {for id, act in d.activities if act.findingID == fid {
						let obs = assessed.input.observations[id]
						(id): {
							activity:   act
							assessment: obs
							task:       assessed.input.tasks[obs.taskID]
							comparisons: {for key, pair in assessed.input.comparisons if pair.earlier == id || pair.later == id {
								(key): pair
							}}
						}
					}}
					appointments: {for id, slot in d.appointments if slot.findingID == fid {(id): slot}}
					transitions: {for id, edge in d.transitions if edge.prior == fid || edge.subsequent == fid {(id): edge}}
				}
			}
		}
	}
}

annexTimeline: #AnnexITimelineReview
