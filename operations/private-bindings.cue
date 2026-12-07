package operations

import (
	"list"
	"time"
)

// Schema is public; instances and their native identities are private.
// Prefix validation is not proof that a resource exists or is accessible.
#NativeProjectID: string & =~"^g-p-[A-Za-z0-9_-]+$"
#NativeSpaceID:   string & =~"^page_space_[A-Za-z0-9_-]+$"
#NativePageID:    string & =~"^page_[a-f0-9]{32}$"

// Factory project homes do not require a native ChatGPT Project. Observed
// native Projects are enumerated separately and explicitly mapped or unresolved.
#ObservedNativeProject: {
	chatgptProjectId: #NativeProjectID
	observedAt:       time.Time
	evidence: projectRead: #Text
	state: "unmapped" | "mapped"
	if state == "unmapped" {reason: #Text}
	if state == "mapped" {
		projectId: #ProjectID
		evidence: mappingRead: #Text
	}
}

#PrivateBinding: {
	projectId: #ProjectID
	state:     "unbound" | "candidate" | "verified" | "blocked"
	if state != "verified" {reason: #Text}
	if state == "candidate" {
		candidateSpaceIds: [#NativeSpaceID, ...#NativeSpaceID]
		_uniqueCandidates: true & list.UniqueItems(candidateSpaceIds)
	}
	if state == "verified" {
		spaceId:    #NativeSpaceID
		rootPageId: #NativePageID
		observedAt: time.Time
		// An executor must inspect these authenticated-read receipts. CUE
		// validates the declaration, not the authenticity of the receipts.
		evidence: {
			spaceRead:           #Text
			rootAssociationRead: #Text
		}
	}
}

#PrivateBindings: {
	apiVersion:   "factory.project-bindings/v1"
	scope:        "admitted-factory-and-observed-native-projects"
	accountKey:   #Text
	workspaceKey: null | #Text
	observedAt:   time.Time
	coverage: {
		chatgptProjects: #Coverage
		chatgptSpaces:   #Coverage
	}
	reconciliation: "partial" | "complete"
	bindings: [...#PrivateBinding]
	nativeProjects: [...#ObservedNativeProject]

	_uniqueProjects: true & list.UniqueItems([for b in bindings {b.projectId}])
	_uniqueSpaces: true & list.UniqueItems([for b in bindings if b.state == "verified" {b.spaceId}])
	_uniqueRoots: true & list.UniqueItems([for b in bindings if b.state == "verified" {b.rootPageId}])
	_uniqueNativeProjects: true & list.UniqueItems([for p in nativeProjects {p.chatgptProjectId}])
	_uniqueMappedOwners: true & list.UniqueItems([for p in nativeProjects if p.state == "mapped" {p.projectId}])
	if coverage.chatgptProjects.total != null {
		_projectCount: true & (coverage.chatgptProjects.total >= len(nativeProjects))
	}
	if coverage.chatgptProjects.status == "complete" {
		coverage: chatgptProjects: total: len(nativeProjects)
	}
	if reconciliation == "complete" {
		coverage: {
			chatgptProjects: status: "complete"
			chatgptSpaces: status:   "complete"
		}
		bindings: [...#PrivateBinding & {state: "verified"}]
		nativeProjects: [...#ObservedNativeProject & {state: "mapped"}]
	}
}

// Adapter assembles this envelope from freshly exported public CUE plus one
// private file. The private file cannot supply or replace the public layout.
#PrivateEvaluation: {
	layout:  #ProjectLayout
	private: #PrivateBindings
	let projectIDs = [for id, _ in layout.projects {id}]
	let bindingIDs = [for b in private.bindings {b.projectId}]
	let verified = [for b in private.bindings if b.state == "verified" {b}]
	_references: [for id in bindingIDs {exists: true & list.Contains(projectIDs, id)}]
	_nativeReferences: [for p in private.nativeProjects if p.state == "mapped" {
		admitted: true & list.Contains(projectIDs, p.projectId)
	}]
	if private.coverage.chatgptSpaces.total != null {
		_spaceCount: true & (private.coverage.chatgptSpaces.total >= len(verified))
	}
	if private.reconciliation == "complete" {
		_completeGroups: [for _, group in layout.groups {
			realized: group.current.entrypoints & "realized"
		}]
		_completeProjects: [for id in projectIDs {
			bound:    true & list.Contains(bindingIDs, id)
			realized: layout.projects[id].current.entrypoints & "realized"
		}]
	}
}
