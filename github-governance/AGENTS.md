# GitHub governance

Work issue #426 belongs to governance umbrella #425. The CUE package in
`src/factory_github_governance/contracts/` owns handoff, evidence surfaces,
routing, and report semantics. The project-level `contract.cue` owns independent
packaging. Project TOML with `python3 python-stack/project_to_toml.py generate github-governance`
from the repository root. Update the project lock when dependencies change.

Run `bash github-governance/tests/qualify-wheel.sh` to qualify an installed wheel
outside the checkout. Use CUE 0.16.1 and uv 0.13.13. Follow the
[handoff procedure](../docs/development/github-governance.md) for reporting and
the separate same-head invalidation and ruleset-promotion criteria.
