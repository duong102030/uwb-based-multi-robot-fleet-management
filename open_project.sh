#!/usr/bin/env bash
set -euo pipefail
task_root="$(cd "$(dirname "$0")" && pwd)"
sim_dir="$(printenv COPPELIASIM_ROOT || true)"
if [[ -z "$sim_dir" ]]; then sim_dir="/home/rsc/Documents/Work_for_self/download/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04"; fi
export PATH="$task_root/.venv/bin:$PATH"
cd "$sim_dir"
exec ./coppeliaSim.sh -GpreferredSandboxLang=lua "-GdefaultPython=$task_root/.venv/bin/python" -GzmqRemoteApi.rpcPort=23000 "$task_root/simulation/warehouse.ttt"
