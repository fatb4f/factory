#!/usr/bin/env bash
# Project the runtime transport. CUE still validates every incoming declaration.
set -euo pipefail
cd "$(dirname "$0")/.."
cue export ./github-governance/src/factory_github_governance/contracts -e '#Handoff' --out jsonschema |
  jq 'walk(if type == "object" and .allOf and
           ([.allOf[].type] | sort) == ["integer","number"]
           then del(.allOf) + (.allOf[] | select(.type == "integer")) else . end)' |
  python -m datamodel_code_generator --input-file-type jsonschema \
    --output-model-type dataclasses.dataclass --class-name Handoff \
    --disable-timestamp --use-standard-collections --enum-field-as-literal all
