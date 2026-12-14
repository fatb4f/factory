#!/usr/bin/env bash
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/../observatory/validate-inspector-experience.sh" "$@"
