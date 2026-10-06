#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo "Run ./setup.sh first." >&2
  exit 1
fi
scenario=demo
if [[ $# -gt 0 ]]; then scenario="$1"; fi
exec .venv/bin/python tools/with_sim.py --gui -- .venv/bin/python main.py --backend coppelia --scenario "$scenario" --realtime --dashboard 8080
