# Warehouse Fleet Reference

Start with the [installation and first demo](README.md#quick-start). This guide covers the runtime interfaces, simulation inputs and validation procedures. See [Algorithms](algorithm/algorithms.md) for the planning and control equations.

[Architecture](#system-architecture) · [Simulator](#simulator-setup) · [CLI](#controller-options) · [Scenarios](#scenario-configuration) · [HTTP API](#dashboard-api) · [Tests](#testing-and-validation)

## System architecture

[main.py](main.py) owns the simulation loop. It selects one fleet manager and one adapter per run. HTTP request threads enqueue commands. The simulation thread applies them before the next fleet update.

```mermaid
flowchart LR
    UI[Browser] -->|HTTP| D[Dashboard]
    D -->|Queued commands| M[Simulation thread]
    M -->|State and receipts| D
    D -->|JSON| UI
    M --> F[Atomic or timed fleet]
    F --> P[Routing and reservations]
    P --> C[Robot control]
    C -->|World velocities| A[Mock or CoppeliaSim adapter]
    A -->|World poses| S[Sensor models and L0]
    S -->|Selected poses and gaps| F
    A -->|Ground truth| L[Independent evaluator]
    L --> R[Run files]
```

| Component | Responsibility |
| --- | --- |
| [FleetManager](fleet/fleet_manager.py) | Acquire complete route bundles and verify ownership and clearance before release. |
| [ParallelFleet](fleet/parallel_fleet.py) | Reserve timed trajectories, apply live tasks and adjust the shared phase. |
| [Transport](communication/transport.py) | Simulate seeded delay, loss and duplicate protocol messages. |
| [Mock adapter](adapters/mock_adapter.py) | Integrate motion locally without a simulator process. |
| [CoppeliaSim adapter](adapters/coppeliasim_adapter.py) | Load the saved scene and exchange data with the [Lua bridge](simulation/scripts/fleet_bridge.lua) over ZeroMQ. |
| [RunLogger](tools/run_logger.py) | Compare motion and localization with ground truth and write run evidence. |

### Simulation cycle

```mermaid
sequenceDiagram
    participant M as main.py
    participant A as Adapter
    participant D as Dashboard
    participant F as Fleet
    participant L as Logger
    M->>A: Read current snapshot
    A-->>M: Simulation time and poses
    opt Dashboard enabled
        M->>D: Drain command queue
        D->>F: Apply commands on simulation thread
        F-->>D: Result or rejection
    end
    M->>F: Update localization, plans and control
    F-->>M: Commands, status, zones and estimates
    M->>L: Evaluate current poses and commands
    opt Dashboard enabled
        M->>D: Publish state
    end
    alt Noninteractive mission finished
        M->>A: Stop
    else Continue
        M->>A: Apply one command batch and step
    end
```

Simulation time governs sensor age, heartbeats, watchdogs and run duration. Timed trajectories advance in phase time. Pause reduces the phase rate while the simulation continues. Wall time governs HTTP deadlines, browser polling and optional pacing.

## Technical specifications

| Property | Value | Source |
| --- | --- | --- |
| Warehouse | 18 × 12 m, four rack groups, four UWB anchors, intersections X1 and X2 | [Warehouse configuration](config/warehouse.json) |
| Fleet | 1–10 active robots, `AMR_01` through `AMR_10` | [Input validation](config/validation.py) |
| Robot | 0.60 × 0.50 m body, 0.40 m enclosing radius, 0.36 m tag height | [Robot settings](config/robots.json) |
| Simulation | 0.05 s step, 0.30 s command timeout by default | [Saved scene](simulation/warehouse.ttt) and [AMR model](simulation/models/amr.ttm) |
| Dependencies | NumPy, ZeroMQ client, pyzmq, cbor2, pytest and coverage.py | [Runtime pins](requirements.txt) and [development pins](requirements-dev.txt) |

The bridge returns world poses in `[x_m, y_m, yaw_rad]` order and accepts world commands in `[vx_mps, vy_mps, yaw_rate_radps]` order. Lua arrays start at one and Python sequences start at zero. Missing or stale commands produce zero kinematic velocity. The watchdog runs during simulation callbacks.

## Simulator setup

The examples below use Ubuntu Bash from the repository root. In Git Bash on Windows, substitute `.venv/Scripts/python.exe` for `.venv/bin/python`. For PowerShell, use `.\.venv\Scripts\python.exe`. See the [one-terminal launcher](README.md#run-the-3d-demo) for both platforms.

The [launcher](tools/with_sim.py) accepts the installation directory or executable at its prompt. It saves validated input in `.local/coppeliasim.json`. To replace the saved path without launching CoppeliaSim, run

```bash
.venv/bin/python tools/with_sim.py --reconfigure --configure-only
```

For unattended launches the selection order is `--sim-dir`, `COPPELIASIM_ROOT`, then the saved configuration. On Windows, a checkout path containing non-ASCII characters can require a junction under an ASCII `%TEMP%` path. Saving through that junction changes the original asset.

### Attach to a stopped simulator

Use two terminals to keep the GUI open between runs. The controller **reloads the saved scene** at startup. Save intentional GUI changes before connecting.

1. In terminal A, run `./open_project.sh` or `.\.venv\Scripts\python.exe tools/with_sim.py --open-project` in PowerShell.
2. Leave the simulator stopped. In terminal B, run the controller below.
3. Wait for the controller to exit before starting another run. Close the GUI when finished.

```bash
.venv/bin/python main.py --backend coppelia --scenario tc01_single --realtime --dashboard-auto
```

If another application owns port 23000, select the same free `--port` on both `tools/with_sim.py` and `main.py`. The launcher refuses to stop an existing listener.

## Controller options

| Option | Behavior |
| --- | --- |
| `--backend` | `coppelia` connects to the simulator by default. `mock` runs locally. |
| `--scenario` | Existing JSON file path or name under [config/scenarios](config/scenarios). Defaults to `demo`. |
| `--seed`, `--duration` | Override the random seed and time limit in simulation seconds. A short limit can leave tasks incomplete. |
| `--port` | Simulator RPC port, default 23000. |
| `--dashboard PORT` | Fixed localhost HTTP port. Zero disables HTTP by default. |
| `--dashboard-auto` | Prefer 8080 and print the actual URL. Mutually exclusive with `--dashboard`. |
| `--realtime` | Sleep for one control interval per step and enable simulator rendering. Processing adds wall time. |
| `--render` | Enable simulator rendering without requesting pacing. |
| `--output` | Select a new run directory. Existing paths are rejected. |

## Scenario configuration

| Scenario | Purpose |
| --- | --- |
| `demo`, `interactive` | Timed missions with preset tasks or live dispatch |
| `demo_legacy`, `fleet10` | Atomic reservations with three or ten robots |
| `tc01_single`, `tc02_x1`, `tc03_fifo` | Round trip, junction contention and request order |
| `tc04_head_on`, `tc05_obstacle` | Opposing routes and temporary obstruction |
| `tc06_uwb_l1`, `tc06_uwb_l2`, `tc06_uwb_l3` | Position noise, range estimation and biased ranges |
| `tc06_uwb_bad`, `tc08_heartbeat` | Expected localization and heartbeat faults |
| `tc07_transport`, `tc10_exit_blocked`, `tc12_aging` | Packet effects, blocked exit and repeated requests |

### Create a mission

Save the following JSON as `my_trip.json` in the repository root. It defines a timed round trip with ground-truth localization so the route can be tested before adding sensor noise.

```json
{
  "name": "my_trip",
  "seed": 42,
  "duration_s": 300,
  "robots": 1,
  "coordination": "timed",
  "localization": {"mode": "L0"},
  "transport": {"delay_s": 0, "loss": 0, "duplicate": 0},
  "service_s": 1,
  "tasks": [
    {
      "id": "ORDER_01",
      "robot": "AMR_01",
      "stops": ["Pickup_A", "Drop_A"],
      "payload_kg": 100
    }
  ]
}
```

```bash
.venv/bin/python main.py --backend mock --scenario my_trip.json
```

Look for one completed task and `"accepted": true`. To test simulated UWB, copy the `localization` object from [demo.json](config/scenarios/demo.json) and compare `localization_rmse_m` across runs.

| Field | Contract |
| --- | --- |
| `name` | Supply a short identifier. Omitting it causes a `KeyError` when the controller builds the default output path. |
| `robots` | Integer from 1 to 10. Assign tasks only to active IDs. |
| `coordination` | `timed` selects trajectory scheduling. The default is `atomic`. |
| `tasks` | Unique IDs, 1–12 ordered stops, optional robot and payload. The [scheduler](fleet/task_scheduler.py) selects the oldest eligible task for each robot. |
| `service_s` | Station hold in seconds. Timed service uses phase time. |
| `transport` | Delivery delay in simulation seconds and loss and duplicate probabilities in the range 0–1. |
| `interactive` | Keep running after the queue empties, up to the duration limit. |
| `expected_fault` | Select the [fault acceptance criteria](algorithm/algorithms.md#testing-and-validation). |

### Effective robot settings

The controller applies `robot_overrides` to [robots.json](config/robots.json) before validation. The update is shallow. Replacing `motion` requires the complete set of `MOTION_KEYS` in [validation.py](config/validation.py). The run manifest stores the effective settings.

| Setting | Base | Timed demo |
| --- | ---: | ---: |
| `max_speed_mps` | 0.65 | 2.00 |
| `tracking_envelope_m` | 0.12 | 0.08 |
| `safety_margin_m` | 0.18 | 0.08 |
| `motion.loaded_max_speed_mps` | 1.50 | 1.50 |
| `motion.max_payload_kg` | 1500 | 1500 |

The demo also sets `edge_speed_mps` to 2.0. Loads, short edges, tracking and the shared phase clock can reduce actual speed.

## Dashboard API

Start a timed interactive run with a fixed localhost port. Wait for the first state snapshot before submitting a task.

```bash
.venv/bin/python main.py --backend mock --scenario interactive --realtime --dashboard 18080
```

| Endpoint | Request or response |
| --- | --- |
| `GET /api/state` | Robot states, queue, `completed`, `total`, `time_s`, `phase_s`, `time_scale`, `fault` and `commands` keyed by command ID |
| `POST /api/tasks` | Unique `id` of 1–80 characters, active `robot`, 1–12 station names in `stops` and optional `payload_kg` from zero to the configured maximum |
| `POST /api/pause` | JSON object with `paused` set to `true` or `false` |

The [browser form](dashboard/app.js) sends one station. For multiple stops, run the following commands in a second Bash terminal. Available stations are `Pickup_A`, `Pickup_B`, `Drop_A`, `Drop_B` and `Station_C`.

```bash
base=http://127.0.0.1:18080
curl -sS -H 'Content-Type: application/json' \
  -d '{"id":"ORDER_01","robot":"AMR_01","stops":["Pickup_A","Drop_A"],"payload_kg":100}' \
  "$base/api/tasks"
curl -sS "$base/api/state"
```

```mermaid
stateDiagram-v2
    [*] --> QUEUED: HTTP 202
    QUEUED --> APPLIED: Fleet accepts command
    QUEUED --> REJECTED: Fleet rejects command
    APPLIED --> [*]
    REJECTED --> [*]
```

Look up the returned `command_id` in `commands`. Poll again if the receipt is still `QUEUED`. After `APPLIED`, track the active task and completed count. For `REJECTED`, inspect `error` before resubmitting. A pause request changes the desired phase rate. Resume cannot clear a latched fleet fault.

### Error handling

| Symptom | Action |
| --- | --- |
| HTTP 400, 403 or 415 | Use a timed scenario, same-origin requests and `application/json`. Send a JSON object of at most 8,192 bytes. |
| HTTP 429 | Wait for the [server](tools/dashboard.py) to process commands. It holds up to 128 pending commands and 256 receipts. |
| Controls disabled | Check snapshot freshness, coordination mode and fleet fault. The browser polls every 500 ms with a 3 s timeout. |
| Simulator startup failure | Check the installation, desktop session, RPC port and latest `results/simulator_*.log`. |
| Scene configuration mismatch | Compare the saved warehouse with [warehouse.json](config/warehouse.json). Rebuild only after reviewing the intended geometry. |

## Run outputs

Each run gets a new directory under [results](results) unless `--output` is supplied. The controller returns 0 for an accepted evaluation and 2 for failed criteria. Startup or runtime exceptions can leave incomplete output.

| File | Purpose |
| --- | --- |
| `manifest.json` | Reproduce the backend, seed, versions and effective configuration. |
| `metrics.json` | Inspect completion, faults, collisions, reservation violations and localization error. |
| `tasks.csv` | Inspect individual task records. |
| `telemetry.csv`, `events.jsonl` | Trace per-tick state and events locally. Git ignores these bulk files. |

## Testing and validation

Run these checks after [setup](README.md#quick-start). Stop any dashboard using port 18080 before the interactive check. The frontend check requires Node.js on `PATH`.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python tools/run_tests.py --level system-mock --scenarios demo demo_legacy tc08_heartbeat --seeds 42
.venv/bin/python tools/run_tests.py --level interactive-mock --dashboard 18080
.venv/bin/python tools/run_tests.py --level frontend
```

| [Test level](tools/run_tests.py) | Scope |
| --- | --- |
| `unit`, `integration`, `python` | Individual pytest groups or both with Python coverage |
| `system-mock`, `system-coppelia` | Scenario acceptance on the selected backend |
| `interactive-mock`, `interactive-coppelia` | HTTP command application, pause, resume and task completion |
| `all` | Unit, integration and system-mock with combined Python coverage |
| `frontend` | JavaScript logic in a simulated DOM. Check layout and keyboard interaction in a browser separately. |
| `scene` | Embedded Lua source, reconfiguration, idle behavior and watchdog |

The classified runner writes `summary.json` and stage reports in a new timestamped directory under `results/`. Select `demo` explicitly to include it in a scenario suite. The [default scenario list](tools/run_suite.py) covers the atomic baseline.

### Simulator checks

Configure the installation and close other sessions on the selected port. Each GUI level starts its own simulator.

```bash
.venv/bin/python tools/run_tests.py --level scene --port 23020
.venv/bin/python tools/run_tests.py --level system-coppelia --scenarios demo demo_legacy tc08_heartbeat --seeds 42 --port 23020
.venv/bin/python tools/run_tests.py --level interactive-coppelia --port 23020 --dashboard 18080
```

For maintainers, [update_scene.py](tools/update_scene.py) replaces the embedded Lua bridge, while [build_scene.py](tools/build_scene.py) regenerates the scene and AMR model. Both write tracked assets. Preserve intentional edits first and validate the saved scene afterwards.

## Recorded results

These reports describe historical runs. Use the commands above to evaluate a new checkout. Some reports contain absolute paths from the original host. Match the final directory name under `results/` when locating a run locally.

| Evidence | What to inspect |
| --- | --- |
| [Atomic simulator suite](results/suite_coppelia_final.json) | Nominal trips and expected faults with blocked resources |
| [Timed simulator suite](results/parallel_coppelia.json) | Three seeds, concurrent motion, tracking and minimum gap |
| [Interactive simulator run](results/parallel_interactive_coppelia.json) | Task application, pause and resume |
| [Scene checks](results/rules_docs_scene_20261102.json) | Bridge source identity, reconfiguration and watchdog travel |
| [Coverage baseline](results/test_coverage_baseline_20261115.json) | Historical Python coverage by test scope |

## Limitations and references

The kinematic model uses simulated UWB ranges, simulator yaw and idealized clearance sensing. Load parameters affect motion limits while the footprint stays fixed. These runs cannot establish physical traction, RF performance or safety around people.

- [CoppeliaSim ZeroMQ Remote API](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm)
- [CoppeliaSim scenes and models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm)
- [CoppeliaSim licensing](https://manual.coppeliarobotics.com/en/licensing.htm)
