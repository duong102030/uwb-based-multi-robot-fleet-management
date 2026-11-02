#!/usr/bin/env bash
# Create the project virtual environment and install pinned development requirements.
# Args: none. Runs in the repository; pip failures propagate via Bash exit status.

set -euo pipefail

cd "$(dirname "$0")"

python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
