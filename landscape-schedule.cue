package factory

import (
	"list"
	research "github.com/fatb4f/factory/oss-landscapes/contracts:landscapes"
	oss "github.com/fatb4f/factory/contracts/workers/upstream-monitor/profiles_oss_landscapes:ossmonitor"
	coverage "github.com/fatb4f/factory/monitoring/oss-landscapes:coverage"
)

landscapeSchedule: oss.#Schedule & {
	task:       tasks[oss.profile.task]
	landscapes: close(coverage.landscapes)
}

#LandscapeRun: oss.#RunEvidence & {schedule: landscapeSchedule}

// Manual completion binds the request to the selected scope on this revision.
#LandscapeReview: {
	request: oss.#ID
	oss.#ReviewData
	let selected = landscapeSchedule.landscapes[snapshot.id]
	#Sources: selected.sources
	snapshot: name: selected.title
	_registered: true & list.Contains(selected.requests, request)
}

// Bind the presentation's input variants at the schedule authority.
#LandscapePresentationInput: research.#PresentationInput & {
	mode: string
	if mode == "manual" {receipt: #LandscapeReview}
	if mode == "weekly" {run: #LandscapeRun}
}
