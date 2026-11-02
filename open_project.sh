#!/usr/bin/env bash
# Open the saved warehouse scene in a foreground CoppeliaSim process.
# Args: none. Respect COPPELIASIM_ROOT, otherwise use the documented local default.
# exec transfers process ownership to the simulator; no fleet controller is started.

set -euo pipefail

task_root="$(cd "$(dirname "$0")" && pwd)"
sim_dir="$(printenv COPPELIASIM_ROOT || true)"

if [[ -z "$sim_dir" ]]; then
  sim_dir="/home/rsc/Documents/Work_for_self/download/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04"
fi

export PATH="$task_root/.venv/bin:$PATH"
cd "$sim_dir"

exec ./coppeliaSim.sh \
  -GpreferredSandboxLang=lua \
  "-GdefaultPython=$task_root/.venv/bin/python" \
  -GzmqRemoteApi.rpcPort=23000 \
  "$task_root/simulation/warehouse.ttt"
