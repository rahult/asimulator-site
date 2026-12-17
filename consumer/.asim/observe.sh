#!/usr/bin/env bash
set -euo pipefail
: "${GITHUB_SHA:?Set GITHUB_SHA to the candidate revision}"
: "${1:?Supply a fresh output file}"
export PYTHONPATH="$PWD"
python3 -B .asim/observe.py > "$1"
