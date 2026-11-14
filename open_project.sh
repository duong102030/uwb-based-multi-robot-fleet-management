#!/usr/bin/env bash
# Open the saved warehouse scene in a foreground CoppeliaSim process.
# Args: none. Resolve the shared local configuration, prompting on first use.
# exec transfers process ownership to the simulator; no fleet controller is started.

set -euo pipefail

task_root="$(cd "$(dirname "$0")" && pwd)"
if [[ ! -x "$task_root/.venv/bin/python" ]]; then
  echo "Run ./setup.sh first." >&2
  exit 1
fi
sim_dir="$("$task_root/.venv/bin/python" "$task_root/tools/with_sim.py" --configure-only)"

export PATH="$task_root/.venv/bin:$PATH"
cd "$sim_dir"

exec ./coppeliaSim.sh \
  -GpreferredSandboxLang=lua \
  "-GdefaultPython=$task_root/.venv/bin/python" \
  -GzmqRemoteApi.rpcPort=23000 \
  "$task_root/simulation/warehouse.ttt"
