#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
uv build --project "$project" --wheel --out-dir "$work/dist"
uv venv --python 3.12 "$work/venv"
uv export --project "$project" --locked --no-dev --no-emit-project --format requirements.txt --output-file "$work/deps.txt" >/dev/null
uv pip sync --python "$work/venv/bin/python" --require-hashes "$work/deps.txt"
uv pip install --python "$work/venv/bin/python" --no-deps "$work"/dist/*.whl
"$work/venv/bin/python" -I "$project/tests/test_installed_cli.py" -v
"$work/venv/bin/python" -I "$project/tests/test_governance.py" -v
