#!/usr/bin/env bash
# Launch an owned simulator and fleet runner with the localhost dashboard.
# Args: $1 = scenario (default demo), $2 = optional fixed dashboard port.
# The Python launcher owns only the simulator process group it creates.

set -euo pipefail

cd "$(dirname "$0")"

source tools/project_env.sh
require_project_python

scenario="${1:-demo}"
dashboard_args=(--dashboard-auto)
if [[ -n "${2:-}" ]]; then
  dashboard_args=(--dashboard "$2")
fi

exec "$project_python" tools/with_sim.py --gui "${simulator_prompt_args[@]}" -- \
  "$project_python" main.py \
  --backend coppelia \
  --scenario "$scenario" \
  --realtime \
  "${dashboard_args[@]}"
