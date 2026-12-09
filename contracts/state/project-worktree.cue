package state

import "list"

// This profile owns development checkout mechanics, not project placement,
// package membership, release admission, or private data access.
#ProjectWorktreePath: string & =~"^[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*(/[.]?[a-zA-Z0-9_][a-zA-Z0-9_.-]*)*$"

#ProjectWorktreeProfile: close({
	apiVersion: "factory.project-worktree/v1"
	project:    #Slug
	baseline:   "cached-origin-main-or-explicit-ancestor"
	publish:    "create-only-first-push"
	checkout: close({
		default: "sparse"
		sparseDirs: [#ProjectWorktreePath & project, ...#ProjectWorktreePath] & list.UniqueItems()
		requiredFiles: [#ProjectWorktreePath, ...#ProjectWorktreePath] & list.UniqueItems()
	})
	environment: close({
		manager:      "uv"
		location:     ".venv"
		requirements: #ProjectWorktreePath
	}) | close({
		manager:          "uv"
		location:         ".venv"
		projectDirectory: #ProjectWorktreePath
		pyproject:        "\(projectDirectory)/pyproject.toml"
		lockfile:         "\(projectDirectory)/uv.lock"
	})
})
