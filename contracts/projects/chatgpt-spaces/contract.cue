package chatgptspaces

import (
	"list"
	unit "github.com/fatb4f/factory/contracts:unit"
)

#SectionID: string & =~"^[a-z0-9]+(-[a-z0-9]+)*$"
#Heading:   string & =~"^[A-Za-z0-9][A-Za-z0-9 .,&()/-]{0,95}$"
#Path:      unit.#RepositoryPath
#SHA:       string & =~"^[a-f0-9]{40}$"

#GitHubSource: {
	repository: string & =~"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$" & !~"/\\.{1,2}$"
	commit:     #SHA
}

#FactorySection: {
	id:     #SectionID
	title:  #Heading
	owner!: "factory"
	path:   #Path
}

#HumanSection: {
	id:     #SectionID
	title:  #Heading
	owner!: "human"
}

#Section: #FactorySection | #HumanSection

#Template: {
	id:      #SectionID
	version: string & =~"^[0-9]+\\.[0-9]+\\.[0-9]+$"
	title:   #Heading
	sections: [#Section, ...#Section]
	_unique: true & list.UniqueItems([for section in sections {section.id}])
}

#Target: {
	spaceId: string & =~"^page_space_[A-Za-z0-9_-]+$"
	pageId:  string & =~"^page_[a-f0-9]{32}$"
}

#Projection: {
	apiVersion!: "factory.chatgpt-spaces/v1"
	source:      #GitHubSource
	template:    #Template
	target?:     #Target
	policy: {
		mode!:             "plan-only"
		preserveHuman!:    true
		admitCopyToTarget: bool
	}
}

#ManagedDigest: {
	id:     #SectionID
	digest: string & =~"^sha256:[a-f0-9]{64}$"
}

#PageState: {
	apiVersion!: "factory.chatgpt-spaces.page-state/v1"
	target:      #Target
	revision:    string & !=""
	// Bytes of logical managed sections from a trusted read, represented as digests.
	managed!: [...#ManagedDigest]
}

#ProbeResult: "ok" | "denied" | "error" | "not-run"
#CapabilityProbe: {
	apiVersion!:      "factory.chatgpt-spaces.probe/v1"
	checkedOn:        string & =~"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
	surface!:         "chatgpt-work"
	listSpaces:       #ProbeResult
	searchTemplates:  #ProbeResult
	readPageMetadata: #ProbeResult
}

#Capability: {
	id:       #SectionID
	evidence: "documented" | "surface-exposed" | "unverified"
	detail:   string & !=""
	url?:     string & =~"^https://help\\.openai\\.com/"
}

capabilities: [...#Capability] & [
	{id: "spaces-and-pages", evidence: "documented", detail: "Create, edit and nest Pages. List Spaces and Page metadata reads are read-only.", url: "https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt"},
	{id: "page-sharing", evidence: "documented", detail: "Sharing obeys permissions and may be inherited. Copied content becomes visible to page viewers.", url: "https://help.openai.com/en/articles/20001544-chatgpt-space-sharing-data-and-controls"},
	{id: "page-template-use", evidence: "documented", detail: "Pages can start from a template. Search success does not prove template creation or instantiation.", url: "https://help.openai.com/en/articles/20001549-getting-started-with-space-in-chatgpt"},
	{id: "native-template-mutation", evidence: "surface-exposed", detail: "ChatGPT Work exposes operations for saving a Page as a template and copying a template. No live mutation tested."},
	{id: "connected-app-page-updates", evidence: "documented", detail: "Eligible Pages and Slides can update from connected apps. End-to-end GitHub-to-Page delivery is unverified.", url: "https://help.openai.com/en/articles/6825453-chatgpt-release-notes"},
	{id: "github-live-retrieval", evidence: "documented", detail: "Permitted GitHub content can be retrieved on demand. This is not a synced GitHub index.", url: "https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt"},
	{id: "github-pr-webhooks", evidence: "documented", detail: "Supported Work tasks can react to GitHub PR activity. Arbitrary ref/path events, direct pushes and unattended writes are not established here.", url: "https://help.openai.com/en/articles/6825453-chatgpt-release-notes"},
	{id: "dot-coordination", evidence: "surface-exposed", detail: "Coordinator assignment is exposed in ChatGPT Work but does not grant access. Unattended operation was not tested."},
	{id: "external-python-writes", evidence: "unverified", detail: "No verified, supported external Spaces API or unattended service identity for Factory."},
	{id: "repository-sync", evidence: "unverified", detail: "Pasting a GitHub URL has not been shown to establish a native repository mirror or bidirectional synchronization."},
]

// Export envelope for downstream schema/type generation, not a runtime input.
#Wire: {
	projection: #Projection
	handoff:    #Handoff
	plan:       #Plan
	pageState:  #PageState
	probe:      #CapabilityProbe
}

#Provenance: {
	github: #GitHubSource
	path:   #Path
	blob:   #SHA
	url:    string & =~"^https://github\\.com/"
}

#ProjectedContent: {
	markdown: string & !=""
	digest:   string & =~"^sha256:[a-f0-9]{64}$"
	source:   #Provenance
}

#ManagedSection: {
	content: #ProjectedContent
	id:      #SectionID
	title:   #Heading
	owner!:  "factory"
}

#Handoff: {
	apiVersion!: "factory.chatgpt-spaces.handoff/v1"
	template: {
		id:      #SectionID
		version: string
	}
	sections: [...(#ManagedSection | #HumanSection)]
	previewMarkdown: string & !=""
}

#Replacement: {
	section:        #ManagedSection
	expectedDigest: string & =~"^sha256:[a-f0-9]{64}$"
}

#Plan: {
	apiVersion!:      "factory.chatgpt-spaces.plan/v1"
	target:           #Target
	observedRevision: string & !=""
	status:           "proposed" | "unchanged" | "conflict"
	conflicts!: [...#SectionID]
	replacements!: [...#Replacement]
}
