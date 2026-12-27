# UWB-Based Multi-Robot Fleet Management

Simulate warehouse robots that share aisles, collect loads and return to parking. The default demo sends three robots on overlapping routes using simulated ultra-wideband (UWB) ranges. Run it locally in Python or watch the same scenario in CoppeliaSim.

[Quick start](#quick-start) · [3D demo](#run-the-3d-demo) · [Live tasks](#dispatch-a-task) · [Documentation](#documentation)

![CoppeliaSim warehouse with parking bays, storage racks and shared aisles](docs/warehouse_overview.png)

## Quick start

Use Python 3.12 or 3.13 with `pip` and `venv`. The mock backend needs no simulator. If you already have a checkout, open its root directory and skip the clone step.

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

### Ubuntu Bash

Install `python3-venv` if your Python installation lacks `venv`.

```bash
./setup.sh
.venv/bin/python main.py --backend mock --scenario demo
```

**Check the result.** Look for `"accepted": true`, `"tasks_completed": 3`, zero collisions and zero reservation violations. The `results` field points to a new run directory containing `metrics.json`, `tasks.csv`, `manifest.json` and local telemetry.

To watch the mock run in a browser, repeat the last command with `--realtime --dashboard-auto`. Open the URL printed after `Dashboard:` while the controller is running.

## Run the 3D demo

Install CoppeliaSim Edu 4.10.0 rev0 separately on the same desktop as Python. The [warehouse scene](simulation/warehouse.ttt) is included. Leave the simulator closed so the launcher can start its own instance on TCP port 23000.

**Ubuntu or Windows Git Bash** — run `./setup.sh` first if this checkout has no virtual environment.

```bash
./run_demo.sh demo
```

**Windows PowerShell** — reuse the environment from the quick start.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python tools/with_sim.py --gui -- $python main.py --backend coppelia --scenario demo --realtime --dashboard-auto
```

At the prompt, enter the installation folder or executable path. Press Enter to reuse the suggested path. The launcher stores the selection in `.local/coppeliasim.json`.

Open the printed dashboard URL. The launcher prefers `http://127.0.0.1:8080` and can choose another free port. The controller advances the simulation and exits after the demo finishes. The launcher then closes its simulator.

## Dispatch a task

Run the mock dashboard in a new session, or use `./run_demo.sh interactive` for the 3D version. The fleet starts idle.

```powershell
.\.venv\Scripts\python.exe main.py --backend mock --scenario interactive --realtime --dashboard-auto
```

```bash
.venv/bin/python main.py --backend mock --scenario interactive --realtime --dashboard-auto
```

Open the printed URL. The dashboard labels are in Vietnamese.

1. Select `AMR_01` and choose `Pickup_A` in **Trạm**.
2. Set a payload such as 100 kg and click **Giao nhiệm vụ**.
3. Wait for `APPLIED`, then follow the robot and the completed task count. `APPLIED` confirms that the fleet accepted the command.
4. Try **Tạm dừng** (pause) and **Tiếp tục** (resume) during motion. The fleet slows gradually. The interactive run stays open after delivery. Press Ctrl+C in the controller terminal to end it early.

## Choose a scenario

Pass a [scenario name](config/scenarios) to `--scenario` or as the first argument to `./run_demo.sh`.

| Scenario | What to observe |
| --- | --- |
| `demo` | Three timed routes with 1,000, 600 and 0 kg loads |
| `interactive` | Manual dispatch and pause controls |
| `tc01_single` | One round trip using simulator or mock ground truth |
| `demo_legacy` | Atomic reservations hold shared resources for the whole trip |
| `tc08_heartbeat` | Expected fault with blocked resources |
| `fleet10` | All ten robots in the saved scene |

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Python cannot import a package | Run the setup for your OS and use its virtual environment interpreter. |
| Simulator port already in use | Close your previous session or [attach to an open project](docs/HUONG_DAN_TU_DAU.md#attach-to-an-open-project). |
| Dashboard disappears | Check the terminal for the final result. Use `interactive` for ongoing dispatch. |
| A run fails | Inspect `faults`, task counts and violations in `metrics.json` against the selected scenario. |

## Run the tests

Run `.\.venv\Scripts\python.exe -m pytest -q` in PowerShell or `.venv/bin/python -m pytest -q` in Ubuntu Bash. See [test commands](docs/TEST_COMMANDS.md) for simulator and dashboard checks.

## Documentation

| Goal | Guide |
| --- | --- |
| Configure the simulator or create a scenario | [Operator guide](docs/HUONG_DAN_TU_DAU.md) |
| Look up flags, units and output files | [Configuration reference](REFERENCE.md) |
| Trace a tick or use the HTTP API | [Architecture and interfaces](docs/KIEN_TRUC_KY_THUAT.md) |
| Understand route conflicts and localization | [Algorithms](algorithm/algorithms.md) · [Worked examples](docs/CAU_HOI_BAO_VE_KY_THUAT.md) · [Atomic design](docs/IMPLEMENTATION.md) |
| Run tests and review findings | [Test commands](docs/TEST_COMMANDS.md) · [Engineering review](docs/ENGINEERING_REVIEW.md) |
| Inspect historical evidence | [Atomic](docs/VALIDATION.md) · [Timed](docs/PARALLEL_VALIDATION.md) · [Coverage](docs/TEST_VALIDATION.md) |

**Scope.** Motion is kinematic. Payload and UWB parameters are simulation assumptions. The results cannot establish physical braking performance, radio accuracy or hardware safety.
