#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
plan=$(CUE_REGISTRY=none cue export ./ivac -e environmentPlan)
manifest=$(jq -r .requirements <<<"$plan")
closure=$(jq -r .qualification.closure <<<"$plan")
python=$(jq -r .qualification.python <<<"$plan")
[[ "$(uv --version | cut -d' ' -f2)" == "$(jq -r .qualification.tools.uv <<<"$plan")" ]]
candidate=$(mktemp)
trap 'rm -f "$candidate"' EXIT
printf '# manifest-sha256: %s\n' "$(sha256sum "$manifest" | cut -d' ' -f1)" >"$candidate"
env -i HOME="$HOME" PATH="$PATH" UV_OFFLINE="${UV_OFFLINE:-0}" UV_CACHE_DIR="${UV_CACHE_DIR:-$(uv cache dir)}" \
  uv --no-config pip compile --python "$python" --no-build --generate-hashes \
  --no-header --no-annotate "$manifest" >>"$candidate"
cp "$candidate" "$closure"
