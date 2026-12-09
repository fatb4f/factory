package ivacworkbench

import (
	ivac "github.com/fatb4f/factory/contracts/personal/ivac:ivac"
	"list"
	"time"
)

// IDs are local to a pinned export. Blobs are resolved only by the private adapter.
#IndexDigest: string & =~"^[a-f0-9]{64}$"
#IndexElement: close({
	locator:    ivac.#ID
	digest:     #IndexDigest
	extraction: "text" | "ocr" | "record" | "unreadable"
})
#IndexDocument: close({
	kind:           "archive" | "assessment" | "snapshot" | "declaration" | "schedule" | "literature"
	locator:        ivac.#ID
	digest:         #IndexDigest
	representation: "original" | "projection"
	elements: [string]: #IndexElement
})
#IndexAnchor: close({
	documentID: ivac.#ID
	elementID:  ivac.#ID
})
#IndexFinding: close({
	period:    ivac.#ID
	statement: ivac.#ID
	basis:     "patient" | "history" | "clinical" | "administrative" | "derived" | "research" | "schedule"
	anchors: [#IndexAnchor, ...#IndexAnchor]
	limits: ivac.#ID
})
#IndexActivity: close({
	findingID: ivac.#ID
	domain:    ivac.#ID
	task:      ivac.#ID
	function:  "limitation" | "preserved" | "conditional-capacity" | "context" | "unknown"
	frequency: ivac.#ID
	help:      ivac.#ID
	degree:    ivac.#ID
})
#PlannedContact: close({
	findingID:  ivac.#ID
	service:    ivac.#ID
	start:      string & time.Time
	end:        string & time.Time
	zone:       ivac.#ID
	status:     "scheduled"
	attendance: "unknown"
})
#IndexMarkRef: close({
	block:   ivac.#ID
	passage: ivac.#ID
	mark:    ivac.#ID
})
#IndexTarget: close({
	focus?:    #IndexMarkRef
	annex:     "I" | "II"
	elementID: ivac.#ID
	rationale: ivac.#ID
	state:     "candidate"
})
#IndexQuestion: close({
	evidence: [ivac.#ID, ...ivac.#ID]
	contrary: [...ivac.#ID]
	gaps: [ivac.#ID, ...ivac.#ID]
	targets: [...#IndexTarget]
})
#IndexTransition: close({
	prior:          ivac.#ID
	subsequent:     ivac.#ID
	interpretation: "chronology" | "reported-association" | "hypothesis"
	alternatives: [ivac.#ID, ...ivac.#ID]
	test: ivac.#ID
})
#LongitudinalTransport: close({
	version:  "ivac.longitudinal/v1"
	baseline: #IndexDigest
	documents: [string]:    #IndexDocument
	findings: [string]:     #IndexFinding
	activities: [string]:   #IndexActivity
	appointments: [string]: #PlannedContact
	questions: [string]:    #IndexQuestion
	transitions: [string]:  #IndexTransition
	chains: [string]: [ivac.#ID, ...ivac.#ID]
	adjudication: "not-determined"
})
longitudinalTransport: #LongitudinalTransport

// Compute indexes by keyed unification. A missing link never implies absence of harm.
// Gazette offsets identify ratings, not a percentage or a decision on applicability.
#LongitudinalLattice: {
	corpus: ivac.#PinnedAnnexCorpus
	input:  #LongitudinalTransport
	let d = input
	if input.version != "" && corpus.textDigest != "" {
		_checks: {
			for id, f in d.findings {
				(id): [for a in f.anchors {
					exists:     true & (d.documents[a.documentID].elements[a.elementID] != _|_)
					extraction: d.documents[a.documentID].elements[a.elementID].extraction & !="unreadable"
				}]
			}
		}
		_contacts: [for _, c in d.appointments {
			exists:  true & (d.findings[c.findingID] != _|_)
			basis:   d.findings[c.findingID].basis & "schedule"
			ordered: true & (time.Parse(time.RFC3339, c.end) > time.Parse(time.RFC3339, c.start))
		}]
		_chains: [for _, steps in d.chains {
			unique: true & list.UniqueItems(steps)
			links: [for i, eid in steps {
				exists: true & (d.transitions[eid] != _|_)
				if i > 0 {joins: true & (d.transitions[steps[i-1]].subsequent == d.transitions[eid].prior)}
			}]
		}]
		_moves: [for _, m in d.transitions {
			exists:   true & (d.findings[m.prior] != _|_) & (d.findings[m.subsequent] != _|_)
			distinct: true & (m.prior != m.subsequent)
			before:   d.findings[m.prior].period
			after:    d.findings[m.subsequent].period
		}]
		_tasks: [for _, a in d.activities {exists: true & (d.findings[a.findingID] != _|_), basis: d.findings[a.findingID].basis & !="schedule" & !="research"}]
		_questions: [for _, q in d.questions {
			unique: true & list.UniqueItems(list.Concat([q.evidence, q.contrary]))
			present: [for id in list.Concat([q.evidence, q.contrary]) {true & (d.findings[id] != _|_)}]
			links: [for id in list.Concat([q.evidence, q.contrary]) {d.findings[id].basis}]
			units: [for t in q.targets {catalog[t.annex][t.elementID].id}]
		}]
		_focus: [for _, q in d.questions for t in q.targets if t.focus != _|_ {
			let ref = t.focus
			found: true & (catalog.blocks[ref.block].passages[ref.passage].marks[ref.mark] != _|_)
			if t.annex == "I" {owner: true & list.Contains(catalog.I[t.elementID].blocks, ref.block)}
			if t.annex == "II" {owner: catalog.II[t.elementID].block & ref.block}
		}]
		catalog: {
			I: {for u in corpus.units {(u.number): {id: u.number, blocks: u.pieceIDs, section: u.section}}}
			II: {for b in corpus.blocks for r in b.ratings {
				"\(r.citation.start)": {id: "\(r.citation.start)", block: b.id, titles: b.owners, score: r.score}
			}}
			blocks: {for b in corpus.blocks {
				(b.id): {annex: b.annex, owners: b.owners, passages: {
					for p in b.passages {
						"\(p.citation.start)": {end: p.citation.end, marks: {
							for i, m in p.marks {"\(i)": {kind: m.kind, start: m.citation.start, end: m.citation.end
								if m.titleTargets != _|_ {references: m.titleTargets}
							}}
						}}
					}
				}}
			}}
		}
		paths: {
			byDocument: {}
			chains: {for cid, steps in d.chains {
				(cid): [for eid in steps {id: eid, edge: d.transitions[eid]}]
			}}
			for cid, steps in d.chains for eid in steps {
				byFinding: (d.transitions[eid].prior): chains: (cid):      true
				byFinding: (d.transitions[eid].subsequent): chains: (cid): true
			}
			byBlock: {}
			byTitle: {}
			byUnit: {}
			for uid, u in catalog.I for block in u.blocks {
				byBlock: (block): units: (uid): true
				byUnit: (uid): (block): true
			}
			for rid, r in catalog.II for title in r.titles {
				byTitle: (title): (rid): r.block
				byBlock: (r.block): ratings: (rid): true
			}
			for block, b in catalog.blocks for pid, p in b.passages for mid, m in p.marks if m.references != _|_ for title in m.references {
				byBlock: (block): references: (pid): (mid): (title): true
				referringBlocks: (title): (block): (pid): (mid): true
			}
			byAnnex: {I: {}, II: {}}
			byFinding: {}
			byQuestion: {}
			for id, f in d.findings for a in f.anchors {
				byDocument: (a.documentID): (a.elementID): (id): {}
				byFinding: (id): sources: (a.documentID): (a.elementID): true
			}
			for id, a in d.activities {byFinding: (a.findingID): activities: (id): true}
			for id, c in d.appointments {byFinding: (c.findingID): schedule: (id): true}
			for id, m in d.transitions {
				byFinding: (m.prior): successors: (id):        m.subsequent
				byFinding: (m.subsequent): predecessors: (id): m.prior
			}
			for qid, q in d.questions for role, ids in {evidence: q.evidence, contrary: q.contrary} for fid in ids {
				byFinding: (fid): questions: (qid): role
				byQuestion: (qid): (role): (fid):   true
				for t in q.targets {
					if t.focus != _|_ {
						let ref = t.focus
						byMark: (ref.block): (ref.passage): (ref.mark): (qid): (fid): role
					}
					byFinding: (fid): targets: (t.annex): (t.elementID): (qid): role
					if t.annex == "I" {
						for b in catalog.I[t.elementID].blocks {
							byBlock: (b): candidates: (t.elementID): (qid): (fid): role
						}
					}
					if t.annex == "II" {
						byBlock: (catalog.II[t.elementID].block): candidates: (t.elementID): (qid): (fid): role
					}
					byAnnex: (t.annex): (t.elementID): (qid): (role): (fid): true
					for a in d.findings[fid].anchors {
						byDocument: (a.documentID): (a.elementID): (fid): (qid): (t.annex): (t.elementID): role
					}
				}
			}
		}
	}
}
lattice: #LongitudinalLattice
