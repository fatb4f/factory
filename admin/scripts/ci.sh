#!/usr/bin/env bash
# Local equivalent of the scoped CI job. Logs carry only aggregate results.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/admin"
cue vet -c ./admin/contracts ./admin/contracts/modules
admin/factory-admin validate
mapfile -t projects < <(cue export ./admin/contracts -e 'contract.inventory.projects' | python3 -c 'import json, sys
for p in json.load(sys.stdin):
    print(p["root"])')
(( ${#projects[@]} > 0 ))
for project in "${projects[@]}"; do
    python3 -B python-stack/project_to_toml.py check "$project"
done
uv run --offline --no-project --no-python-downloads --python "$(command -v python3)" python -B admin/scripts/reconcile.py check
uv run --locked --isolated --offline --no-python-downloads --project admin python -B -m unittest discover -s admin/tests
if [[ -n "${WEAVER_ARCHIVE:-}" ]]; then
    python3 -B admin/scripts/telemetry.py check "$WEAVER_ARCHIVE"
fi
