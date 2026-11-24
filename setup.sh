#!/usr/bin/env bash
# Create the project virtual environment and install pinned development requirements.
# Args: none. Runs in the repository; pip failures propagate via Bash exit status.

set -euo pipefail

cd "$(dirname "$0")"

source tools/project_env.sh
if [[ ! -x "$project_python" ]]; then
  if [[ -e .venv ]]; then
    echo "This .venv is incomplete or belongs to another platform. Use a separate checkout or move it before setup." >&2
    exit 1
  fi
  "$bootstrap_python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Python 3.12+ required")'
  "$bootstrap_python" -m venv .venv
fi
"$project_python" -m pip --disable-pip-version-check install -r requirements-dev.txt
