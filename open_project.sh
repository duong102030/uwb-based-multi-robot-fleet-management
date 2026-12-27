#!/usr/bin/env bash
# Open the saved warehouse scene in a foreground CoppeliaSim process.
# Accept launcher options. Confirm the installation path on an interactive terminal.
# The launcher waits for the GUI to close and propagates its exit status.

set -euo pipefail

cd "$(dirname "$0")"
source tools/project_env.sh
require_project_python
exec "$project_python" tools/with_sim.py --open-project "${simulator_prompt_args[@]}" "$@"
