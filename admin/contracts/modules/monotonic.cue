package modules

import "github.com/fatb4f/factory/contracts/state"

#EvidencePolicy: {algorithm: "sha256", externalCheckpoint: true, order: "append-only"}

// Evidence is monotonic. The latest assessment can regress. A changed policy
// requires a new series. Digests are recomputed in the offline adapter.
#Entry: {
	sequence!: int & >=1
	parent!:   null | state.#SHA256
	sample!:   #Sample
	digest!:   state.#SHA256
}
#History: H={
	entries!: [#Entry, ...#Entry]
	_first:   true & (entries[0].parent == null)
	_bound: [for i, e in entries {
		ordinal:      true & (e.sequence == i+1)
		samePolicy:   true & (e.sample.policyDigest == H.entries[0].sample.policyDigest)
		sameRevision: true & (e.sample.revision == H.entries[0].sample.revision)
		if i > 0 {
			let last = H.entries[i-1]
			linked:     true & (e.parent == last.digest)
			increasing: true & (last.sample.evaluatedAt < e.sample.evaluatedAt)
			newer: [for o in e.sample.observations {
				true & (last.sample.evaluatedAt < o.observedAt)
			}]
		}
	}]
}
#Transition: {
	before!:    #History
	after!:     #History
	_appendOne: true & (len(after.entries) == len(before.entries)+1)
	_preserved: [for i, e in before.entries {true & (e == after.entries[i])}]
}
