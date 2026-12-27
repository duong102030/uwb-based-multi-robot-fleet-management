# UWB-Based Multi-Robot Fleet Management

Coordinate up to ten autonomous mobile robots in an 18 × 12 m warehouse. The default demo uses simulated ultra-wideband (UWB) ranges to guide three robots from parking to pickup and delivery stations and back. Run the Python model locally or watch the fleet in CoppeliaSim.

[Quick start](#quick-start) · [3D demo](#run-the-3d-demo) · [Live tasks](#dispatch-a-task) · [Documentation](#documentation)

![CoppeliaSim warehouse with parking bays, storage racks and shared aisles](docs/warehouse_overview.png)

## Quick start

Use Python 3.12 or 3.13 with `pip` and `venv`. The mock backend runs without CoppeliaSim. Clone the repository or open an existing checkout, then run all commands from its root.

```bash
git clone https://github.com/duong102030/uwb-based-multi-robot-fleet-management.git
cd uwb-based-multi-robot-fleet-management
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py --backend mock --scenario demo
```

### Ubuntu Bash or Windows Git Bash

On Ubuntu, install `python3-venv` if needed. In Git Bash on Windows, replace `.venv/bin/python` with `.venv/Scripts/python.exe` in Bash examples.

```bash
./setup.sh
.venv/bin/python main.py --backend mock --scenario demo
```

### Check the result

Look for `"accepted": true`, `"tasks_completed": 3`, zero collisions and zero reservation violations. The `results` field points to a new run directory containing `metrics.json`, `tasks.csv`, `manifest.json` and local telemetry.

To watch the mock run in a browser, repeat the last command with `--realtime --dashboard-auto`. Open the URL printed after `Dashboard:` while the controller is running.

## Run the 3D demo

Install CoppeliaSim Edu 4.10.0 rev0 separately on the same desktop as Python. The [warehouse scene](simulation/warehouse.ttt) is included. Leave the simulator closed so the launcher can start its own instance on TCP port 23000.

After setup, use either command below for your shell.

**Bash**

```bash
./run_demo.sh demo
```

**PowerShell**

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python tools/with_sim.py --gui -- $python main.py --backend coppelia --scenario demo --realtime --dashboard-auto
```

At the prompt, enter the installation folder or executable path. Press Enter to reuse the suggested path. The launcher stores the selection in `.local/coppeliasim.json`.

Open the printed dashboard URL. The launcher prefers `http://127.0.0.1:8080` and can choose another free port. The controller advances the simulation and exits after the demo finishes. The launcher then closes its simulator.

## Dispatch a task

Start an idle fleet with one of the commands below. For the 3D version, use `./run_demo.sh interactive` in Bash or change `--scenario demo` to `--scenario interactive` in the PowerShell launcher above.

**PowerShell**

```powershell
.\.venv\Scripts\python.exe main.py --backend mock --scenario interactive --realtime --dashboard-auto
```

**Bash**

```bash
.venv/bin/python main.py --backend mock --scenario interactive --realtime --dashboard-auto
```

Open the printed URL. The dashboard labels are in Vietnamese.

1. Select `AMR_01` and choose `Pickup_A` in **Trạm**.
2. Set a payload such as 100 kg and click **Giao nhiệm vụ**.
3. Wait for `APPLIED` to confirm dispatch. The completed count increases after the robot returns to parking.
4. During motion, try **Tạm dừng** (pause) and **Tiếp tục** (resume). The fleet slows gradually.

The interactive run stays open after delivery. Press Ctrl+C in the controller terminal to end it early. Use the [HTTP API](REFERENCE.md#dashboard-api) for tasks with multiple stops.

## Choose a scenario

Pass a [scenario name](config/scenarios) to `--scenario` or as the first argument to `./run_demo.sh`.

| Scenario | What to observe |
| --- | --- |
| `demo` | Timed motion with 1,000, 600 and 0 kg payloads |
| `interactive` | Live dispatch and pause controls |
| `tc01_single` | One round trip using ground truth |
| `demo_legacy` | Atomic reservations held for the whole trip |
| `tc08_heartbeat` | Expected fault with blocked resources |
| `fleet10` | All ten robots active |

## Run the tests

Run `.\.venv\Scripts\python.exe -m pytest -q` in PowerShell or `.venv/bin/python -m pytest -q` in Ubuntu Bash. The [test guide](REFERENCE.md#testing-and-validation) covers scenario suites, dashboard checks and scene validation.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Missing Python package | Repeat setup for your OS and use the project interpreter. |
| Simulator port 23000 is busy | Close your previous session or [attach to a stopped simulator](REFERENCE.md#attach-to-a-stopped-simulator). |
| Dashboard closes after delivery | Check the terminal for the final result. Use `interactive` for ongoing dispatch. |
| Run fails | Compare `faults`, task counts and violations in `metrics.json` with the [scenario criteria](algorithm/algorithms.md#testing-and-validation). |

## Documentation

- [Project reference](REFERENCE.md) covers architecture, configuration, HTTP commands and output files.
- [Algorithms](algorithm/algorithms.md) explains routing, reservations, UWB localization and motion control.
- [Recorded results](REFERENCE.md#recorded-results) links to historical simulation and test reports.

**Simulation scope.** Station service represents loading and unloading. Motion is kinematic. The model cannot establish physical braking performance, radio accuracy or hardware safety.
