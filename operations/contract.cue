package operations

import (
	"list"
	unit "github.com/fatb4f/factory/contracts:unit"
)

// Cross-Factory organization only. Do not import the root package or concrete
// project packages here: root instances inject registry data into this schema.
#ProjectID:      #PublicText & =~"^[a-z0-9]+(-[a-z0-9]+)*$" & !="factory"
#GroupID:        #ProjectID
#TopLevelFolder: #PublicText & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#ProjectPath:    #PublicText & =~"^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)?$"
#Text:           string & !=""
#PublicText:     #Text & !~"[\r\n]" & !~"(page_space_|g-p-|libfile[_-]|page_[a-f0-9]{32})"
#PublicPath:     unit.#RepositoryPath & #PublicText
#PublicEvidence: string & =~"^https://github\\.com/fatb4f/factory/(issues|pull|blob|tree|commit)/[^[:space:]]+$" & #PublicText

// A home may be organizationally admitted before its domain is qualified.
// Closed records keep unknown scope and adjacent material from becoming domain
// authority or implementation through an instance edit.
#UnresolvedQualification: {
	status: "unresolved"
	requiredEvidence: [#PublicText, ...#PublicText]
}

#QualificationHome: {
	projectId:      #ProjectID
	kind:           "qualification-only"
	scope:          #UnresolvedQualification
	authority:      #UnresolvedQualification
	implementation: #UnresolvedQualification
	domainWork:     "not-admitted"
}

#Coverage: {
	status:              "complete" | "partial" | "blocked" | "not-observed"
	method:              "exhaustive" | "bounded-search" | "none"
	paginationExhausted: bool
	unresolved:          int & >=0
	total:               null | (int & >=0)
	if status == "complete" {
		method:              "exhaustive"
		paginationExhausted: true
		unresolved:          0
		total:               int & >=0
	}
	if status != "complete" {
		reason: #PublicText
	}
	if status == "not-observed" {
		method:              "none"
		paginationExhausted: false
		total:               null
	}
}

#Admission: {
	basis: "explicit-user-request" | "contract-admission"
	evidence: [#PublicEvidence, ...#PublicEvidence]
}

#CurrentPlacement: {
	entrypoints: "pending" | "realized"
	roots: [...#PublicPath]
	contracts: [#PublicPath, ...#PublicPath]
	procedures: [...#PublicPath]
	reason:       #PublicText
	_uniqueRoots: true & list.UniqueItems(roots)
}

// A group owns organization and navigation only. Closed definition fields
// deliberately exclude registry ownership, project membership and native IDs.
// Membership is derived from each project's logicalParent in the root instance.
#OrganizationalGroup: {
	id:            #GroupID
	kind:          "organizational-group"
	title:         #PublicText
	logicalParent: "factory"
	depth:         1
	groupFolder:   #TopLevelFolder
	agentsPath:    "\(groupFolder)/AGENTS.md"
	contractPath:  "\(groupFolder)/contract.cue"
	admission:     #Admission
	current:       #CurrentPlacement
	if current.entrypoints == "realized" {
		current: roots: [groupFolder]
		_contractExists: true & list.Contains(current.contracts, contractPath)
		_agentsExist:    true & list.Contains(current.procedures, agentsPath)
	}
}

#Project: {
	id:            #ProjectID
	title:         #PublicText
	logicalParent: "factory" | #ProjectID | #GroupID
	// Positive depth with parent+1 makes cycles impossible, including self edges.
	depth:        int & >=1
	projectPath:  #ProjectPath
	agentsPath:   "\(projectPath)/AGENTS.md"
	contractPath: "\(projectPath)/contract.cue"
	admission:    #Admission
	unitRefs: [...unit.#UnitID]
	current: #CurrentPlacement
	if current.entrypoints == "realized" {
		current: roots: [projectPath]
		_contractExists: true & list.Contains(current.contracts, contractPath)
		_agentsExist:    true & list.Contains(current.procedures, agentsPath)
	}
	_uniqueUnits: true & list.UniqueItems(unitRefs)
}

#RegistryCandidate: {
	unitId:      unit.#UnitID
	currentRoot: #PublicPath
	status:      "candidate"
	reason:      #PublicText
}

#ProjectLayout: {
	apiVersion: "factory.project-layout/v2"
	root: {id: "factory", title: "Factory"}
	registryUnits: [unit.#UnitID]: unit.#Unit & {id: #PublicText, agents: #PublicPath}
	registryTasks: [unit.#TaskID]: unit.#Task & {
		id:         #PublicText
		name:       #PublicText
		unit:       #PublicText
		authority?: #PublicPath
		agent:      #PublicPath
	}
	groups: [#GroupID]:     #OrganizationalGroup
	projects: [#ProjectID]: #Project
	candidates: [...#RegistryCandidate]
	coverage: {
		repositoryUnits: #Coverage
		chatgptProjects: #Coverage
		chatgptSpaces:   #Coverage
	}
	nativeBindingPolicy: "one-canonical-space-per-admitted-project"
	nativeBindings:      "private-input-only"

	let projectIDs = [for id, _ in projects {id}]
	let groupIDs = [for id, _ in groups {id}]
	let projectPaths = [for _, p in projects {p.projectPath}]
	let unitIDs = [for id, _ in registryUnits {id}]
	let ownedUnits = [for _, p in projects for id in p.unitRefs {id}]
	let candidateIDs = [for c in candidates {c.unitId}]
	_uniqueProjectPaths: true & list.UniqueItems(projectPaths)
	_uniqueGroupFolders: true & list.UniqueItems([for _, g in groups {g.groupFolder}])
	_uniqueOwnedUnits: true & list.UniqueItems(ownedUnits)
	_uniqueCandidates: true & list.UniqueItems(candidateIDs)
	_projectIdentity: [for key, p in projects {valid: p & {id: key}}]
	_groupIdentity: [for key, g in groups {
		valid: g & {id: key}
		notProject:       false & list.Contains(projectIDs, key)
		folderNotProject: false & list.Contains(projectPaths, g.groupFolder)
	}]
	_registryIdentity: [for key, u in registryUnits {valid: u & {id: key}}]
	_taskIdentity: [for key, task in registryTasks {
		valid: task & {id: key, id: "\(task.unit).\(task.name)"}
		unitExists: true & list.Contains(unitIDs, task.unit)
	}]
	_parentChecks: [for _, p in projects {
		if p.logicalParent == "factory" {validDepth: p.depth & 1}
		if p.logicalParent != "factory" {
			parentExists: true & (list.Contains(projectIDs, p.logicalParent) || list.Contains(groupIDs, p.logicalParent))
		}
		if list.Contains(projectIDs, p.logicalParent) {
			validDepth: p.depth & (projects[p.logicalParent].depth + 1)
		}
		if list.Contains(groupIDs, p.logicalParent) {
			validDepth:  p.depth & (groups[p.logicalParent].depth + 1)
			groupedPath: p.projectPath & "\(groups[p.logicalParent].groupFolder)/\(p.id)"
		}
		if !list.Contains(groupIDs, p.logicalParent) {
			// Project-to-project hierarchy remains logical; only an admitted
			// group permits nesting, bounded to one group/project pair.
			topLevelPath: p.projectPath & #TopLevelFolder
		}
	}]
	_ownedUnits: [for id in ownedUnits {
		exists:       true & list.Contains(unitIDs, id)
		notCandidate: false & list.Contains(candidateIDs, id)
	}]
	_candidateUnits: [for c in candidates {
		exists:           true & list.Contains(unitIDs, c.unitId)
		currentAgentRoot: registryUnits[c.unitId].agents & "\(c.currentRoot)/.agents"
	}]
	_unitCoverage: [for id in unitIDs {
		accounted: true & (list.Contains(ownedUnits, id) || list.Contains(candidateIDs, id))
	}]
	if coverage.repositoryUnits.status == "complete" {
		coverage: repositoryUnits: total: len(unitIDs)
	}
}
