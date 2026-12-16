# Administration

Read the repository instructions and `admin/contracts/main.cue` first. For tracking, follow
`contracts/state/tracker.cue` and `.github/ISSUES/AGENTS.md`. Treat this directory
as shared tooling with its own independent uv lock. The offline observer remains
read-only. Use `./admin/factory-admin validate` to check the CLI and projections.
Only explicit worktree and private filing plans may be applied locally. GitHub
inspection has read access only. Admin has no Operations project identity,
schedule, activation rights or authority over owner projects.

Keep the public package in `admin/contracts/main.cue`. Define each function in
`admin/contracts/modules/`, register its file and exports in `architecture.cue`,
and forward public names through the entry point. Keep the independent uv owner
profiles with their projects. Use `admin/scripts/contract_io.py` for plan and
registry serialization. Regenerate the Python vocabulary with
`python3 -B admin/scripts/project_types.py`. Review any change to inventory,
permissions or approved hashes independently of the observation. Never update
a pin because a measurement differs. Start a fresh evidence series after a
reviewed policy or revision change.

Run `bash admin/scripts/ci.sh` from a Factory checkout. Keep examples synthetic.
Keep observation files, source records, identifiers and checkpoint copies out of
Git and CI logs. Do not run automation against real projects from a fixture.
