#!/usr/bin/env bash
set -euo pipefail
exec python3 -I "${BASH_SOURCE[0]%/*}/worktree_environment.py" validate --project ivac --suite integration
