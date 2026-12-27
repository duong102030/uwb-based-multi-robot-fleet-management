# AGENTS.md — UWB Warehouse Fleet Engineering Rules

## Purpose and scope

These instructions apply to all Codex-generated or Codex-modified source, configuration, scripts, and technical documentation in this CoppeliaSim warehouse fleet repository. The current stack is Python, Lua, Bash, and browser JavaScript with HTML/CSS/SVG; JSON defines warehouse, robot, and scenario configuration. Preserve correctness, maintainability, reviewability, and compatibility with existing components.

Follow more specific subsystem `AGENTS.md` files when present. Read [README.md](README.md) for operating workflows, [REFERENCE.md](REFERENCE.md) for configuration and interfaces, and [algorithm/algorithms.md](algorithm/algorithms.md) for atomic and timed coordination. See [recorded results](REFERENCE.md#recorded-results) for historical validation evidence. Historical reports are evidence for their recorded runs, not proof that subsequent changes pass. If documents and implementation disagree on a material contract, investigate and clarify rather than silently choosing new behavior.

These rules guide new and modified code; they do not authorize a repository-wide refactor. Existing compressed code is not a formatting convention to copy. No C/C++, TypeScript, ROS 2, embedded firmware, or hardware implementation is currently part of the source stack; add appropriate safeguards if such work is explicitly introduced.

Examples illustrate design and formatting unless identified as executable checks. Proposed file layouts and helper names are not claims that those files or APIs already exist. Numeric examples are not new simulation requirements.

## 1. Naming conventions

**Examples — naming (BAD → GOOD):**

```python
# BAD: Ambiguous subject and missing units.
t = 0.3

def process(data): ...

# GOOD: Subject + property + unit; action + object.
command_timeout_s = robot_config["command_timeout_s"]

def validate_robot_count(robot_count: int) -> None: ...
```

```javascript
// BAD
const status = 'QUEUED';
function send(data) { /* ... */ }

// GOOD: camelCase locally; preserve backend field names at the API boundary.
const commandStatus = receipt.status;
const robotSpeedMps = robotState.speed_mps;
function renderRobotState(robotState) { /* ... */ }
```

```lua
-- GOOD: Descriptive new local names; preserve simulator callback names.
local command_age_s = sim.getSimulationTime() - received
local is_command_fresh = command_age_s <= settings.command_timeout_s

function sysCall_beforeSimulation()
    commands = {}
end
```

```bash
# GOOD: Existing shell filenames use underscores; do not rename for style alone.
scenario_name="${1:-demo}"
check_simulator_path() { :; }
```

- Use descriptive English names and the **S_V (Subject_Value)** principle: include the owner/subject and its property, measurement, or state. S_V is semantic, not a mandatory two-token spelling or a mechanical prefix.
- Name functions by intent: verb + object + optional context. Prefer `is_`, `has_`, `can_` for Python/Lua predicates and `is`, `has`, `can` for JavaScript predicates.
- Python: `snake_case` modules/functions/variables, `PascalCase` classes, `UPPER_SNAKE_CASE` constants.
- Lua: prefer `snake_case` for new internal helpers/locals and descriptive uppercase names for constants. Preserve existing integration names, including `sysCall_*` and RPC entry points. Avoid unrelated renames of existing locals.
- JavaScript: `camelCase` functions/variables, `PascalCase` classes, uppercase shared constants where appropriate. Preserve JSON/API keys such as `payload_kg` and `command_id`.
- Bash: `snake_case` functions/local variables and uppercase exported environment variables. Preserve established filenames such as `run_demo.sh`.
- HTML/CSS: use meaningful IDs and class names, normally `kebab-case` for new names. Keep selectors synchronized with JavaScript; do not rename existing IDs without updating callers.
- Prefer units such as `_m`, `_s`, `_ms`, `_mps`, `_mps2`, `_kg`, `_rad`, `_radps` when useful. Document units and reference frames for established fields that cannot be renamed.
- Preserve public identifiers, required framework names, conventional mathematical symbols, and ordinary loop indices when clearer. Never rename an API solely to satisfy style.

## 2. Technical documentation

**Examples — document the actual contract:**

```python
"""HTTP dashboard: request threads enqueue; the simulation thread applies commands."""


def validate_robot_count(robot_count: int) -> None:
    """Validate the requested fleet size against the saved scene capacity.

    Args:
        robot_count: Number of active robots requested by the scenario.

    Raises:
        ValueError: If the count is outside the supported scene capacity.
    """
```

```javascript
/**
 * Render the backend receipt for one submitted command.
 * @param {{status: string, error?: string}} commandReceipt - Backend receipt.
 * @returns {void}
 * APPLIED means the command was applied; it does not mean the task completed.
 */
function renderCommandReceipt(commandReceipt) { /* ... */ }
```

```lua
-- snapshot
-- Return simulator time in seconds, robot world poses {x_m, y_m, yaw_rad},
-- proximity distances, and native collision pairs through the bridge RPC.
-- Python decodes Lua array entries into zero-based sequences.
function snapshot()
    -- Existing implementation belongs here.
end
```

```bash
# check_simulator_path
# Args: $1 = CoppeliaSim installation directory.
# Returns: 0 if coppeliaSim.sh is executable; 1 otherwise. Does not launch it.
check_simulator_path() {
    [[ -x "$1/coppeliaSim.sh" ]]
}
```

- Add a concise file/module header describing purpose, important dependencies, and constraints. For HTML/CSS use short comments where useful; document JSON schemas/meaning in adjacent documentation because JSON does not support comments.
- Python: use PEP 257 docstrings, with Args/Returns/Raises for nontrivial interfaces. JavaScript: use JSDoc for exported or nontrivial functions. Lua/Shell: describe arguments, return values, side effects, lifecycle, and errors in concise comments.
- Document units, world/body reference frames, timestamps, table/vector layouts, state ownership, and error behavior at integration boundaries.
- Explain whether an operation enqueues a command, applies it, or completes a task. Never imply an HTTP acknowledgment guarantees task completion.
- Keep documentation consistent with actual behavior. Do not claim physical braking, traction, UWB RF fidelity, browser validation, or hardware safety from a kinematic simulation.

## 3. Meaningful code comments

**Examples — explain intent and constraints, not syntax:**

```python
# BAD: Repeats the statement.
# Drain commands.
dashboard.drain(fleet)

# GOOD: Explain the ownership boundary.
# Apply queued HTTP commands on the simulation thread before advancing fleet state.
dashboard.drain(fleet)
```

```lua
-- Use simulation time so the watchdog follows the same clock as actuation.
local command_age_s = sim.getSimulationTime() - received
```

```javascript
// SVG y increases downward; negate world y so warehouse +y appears upward.
const robotScreenY = -robotPose[1] * mapUnitsPerMeter;
```

- Comment non-obvious invariants, concurrency, timing, coordinate conversions, uncertainty handling, protocol layouts, and recovery behavior.
- Prefer short English comments above the relevant block. Avoid narration, stale comments, and comments asserting unverified simulator behavior.
- Explain ground-truth access by its actual role: sensor generation, explicitly selected L0 localization, display comparison, or independent evaluation.
- Mark unresolved work with actionable TODOs identifying missing information. Do not use TODOs to conceal required behavior.

## 4. Formatting and whitespace

**Examples — readable blocks instead of compressed source:**

```python
# BAD
robot_count=scenario['robots'];adapter.start()
if robot_count<1:raise ValueError('Invalid count')

# GOOD
robot_count = scenario["robots"]
if robot_count < 1:
    raise ValueError("Robot count must be positive")

adapter.start()
```

```javascript
// BAD
const rows=document.querySelector('#rows');rows.replaceChildren();for(const robot of robots){renderRobot(robot)}

// GOOD
const robotRows = document.querySelector('#rows');
robotRows.replaceChildren();

for (const robotState of robots) {
  renderRobot(robotState);
}
```

```css
/* BAD: compressed authoring source */
.grid{display:grid;gap:24px}button{font:inherit}

/* GOOD: each rule and declaration is easy to review */
.grid {
  display: grid;
  gap: 24px;
}

button {
  font: inherit;
}
```

- Do not compress multiple statements, branches, functions, or HTML sections onto one line. Keep normal loop syntax and short literal expressions where readable.
- Separate dependencies, constants, types/state, helpers, public interfaces, and entry points. Use blank lines between logical phases, not every assignment.
- Indent HTML nesting and expand CSS/JavaScript/Lua/Python blocks consistently. Keep tightly related statements together.
- Use configured formatters/linters if available. Do not introduce a formatting toolchain or unrelated formatting churn as part of a focused change.
- Generated/minified artifacts may use their generator's format; human-maintained source must remain readable. Apply these rules to edited areas without automatically reformatting every existing file.

## 5. Architecture, modularity, and integration

**Example — preserve ownership and simulator boundaries:**

```text
HTTP thread → command queue → main simulation thread → fleet / scheduler
                                                   → planning / robot / localization
                                                   → adapter → Lua FleetBridge
Simulator truth → sensor generation / independent evaluator

BAD:  HTTP handler mutates fleet state or calls sim.step().
GOOD: HTTP handler enqueues; Dashboard.drain() applies commands at tick boundaries.
```

- Inspect architecture, call sites, configuration, and tests before significant changes. Keep planning, fleet coordination, robot control, localization, transport, adapters, evaluation, and UI responsibilities distinct.
- `main.py` owns simulation stepping; do not add competing stepping loops or run multiple fleet controllers against one simulator.
- HTTP request threads enqueue commands and access synchronized snapshots/receipts. Apply fleet mutations on the simulation thread through the established drain boundary.
- Keep algorithm modules independent of CoppeliaSim API calls. Preserve the consumed adapter contracts for both mock and CoppeliaSim backends; use small abstractions or dependency injection where useful.
- Preserve **atomic** and **timed** coordination as distinct modes. Atomic retains route bundles and token-fenced release; timed uses trajectory reservations and a shared phase clock. Do not silently transfer release, timeout, pause, or scheduling semantics between modes.
- Preserve the ground-truth boundary: L0 may explicitly use truth; noisy/range localization must not be corrected from evaluator truth. Simulator truth may generate sensors and independent metrics without becoming navigation feedback.
- Distinguish **simulation time**, **phase time**, and **wall-clock time**. Use the clock required by the contract; do not replace simulation-age checks with wall-clock checks or assume phase seconds equal simulation seconds during slowdown.
- Document world/body frames and vector order. Preserve conversions at adapter/bridge/rendering boundaries and test them when changed.
- Do not change API fields, bridge RPC layouts, scene object paths, reservation semantics, timing, config schemas, or dependencies without justification and explicit authorization when compatibility or behavior could change.

**Examples — clock and localization mistakes to avoid:**

```text
BAD:  Compare an HTTP receipt's wall-clock timestamp to simulation time.
GOOD: Compare timestamps from the same documented clock; convert explicitly if needed.

BAD:  Replace an uncertain L2 estimate with simulator truth so tracking tests pass.
GOOD: Preserve the estimate and follow the configured validity/fault policy.
```

## 6. Code organization and implementation quality

**Example — separate dashboard responsibilities:**

```text
BAD:  index.html contains markup, a large <style>, and all application JavaScript.

GOOD target layout:
dashboard/
├── index.html       # Semantic structure, forms, table, map container
├── styles.css       # Base styles, layout, components, responsive rules
└── app.js           # API calls, rendering, events, initialization
```

```html
<!-- index.html: reference separately maintained assets. -->
<head>
  <meta charset="utf-8">
  <title>Warehouse Fleet</title>
  <link rel="stylesheet" href="/styles.css">
  <script src="/app.js" defer></script>
</head>
```

This is a target organization, not a claim that the existing dashboard has already been split. When implementing the split, update `tools/dashboard.py` to serve the explicit assets with correct content types and test their routes. Do not expose arbitrary filesystem paths through a generic static-file handler.

- Give every file one primary responsibility. Separate HTML structure, CSS presentation, and JavaScript application behavior into files by default. Avoid inline event handlers and large inline style/script blocks.
- Organize HTML by page sections; CSS by base/layout/components/responsive rules; JavaScript by dependencies/constants, API helpers, rendering, events, and initialization. Split further only when responsibilities justify it.
- Apply the same responsibility-based organization to Python, Lua, and Bash. Avoid both monolithic functions and mechanical fragmentation into many tiny modules. Do not impose arbitrary file-length limits.
- Separating files must also improve readability within them; moving compressed code unchanged is insufficient.
- Validate external inputs early, keep backend validation authoritative, and propagate meaningful errors. Reject nonfinite or out-of-range measurements/configuration as the confirmed contract requires.
- Centralize repeated logic/configuration. Avoid hidden state and duplicated protocol definitions. Do not add fallback paths that disguise configuration, simulator, or service failures.
- Preserve behavior during structural refactors. Do not change polling cadence, API payloads, safety thresholds, or scheduling semantics incidentally.

**Example — validate before side effects:**

```python
# BAD: Start the simulator before discovering invalid configuration.
adapter.start()
validate_robot_count(robot_count)

# GOOD: Reject invalid configuration before simulator side effects.
validate_robot_count(robot_count)
adapter.start()
```

## 7. Named constants; no unexplained magic numbers

**Examples — preserve configuration and explain fixed conversions:**

```python
# BAD: A new literal silently replaces the configured watchdog timeout.
command_timeout_s = 1.0

# GOOD: Retain the source of truth.
command_timeout_s = robot_config["command_timeout_s"]
```

```javascript
// Existing dashboard polling cadence, expressed in milliseconds.
const STATE_POLL_INTERVAL_MS = 500;
setInterval(updateState, STATE_POLL_INTERVAL_MS);
```

```lua
-- Convert simulator yaw radians to degrees only for a degree-based display.
local DEGREES_PER_RADIAN = 180 / math.pi
```

- Name non-obvious constants and include units. Explain their origin: configuration, mathematical identity, protocol, algorithm, or documented simulation assumption.
- Prefer config values for runtime policy; do not duplicate JSON defaults across Python, Lua, and JavaScript without an explicit need and synchronization strategy.
- Python: module-level uppercase constants or enums. JavaScript: `const`, uppercase for shared constants. Lua: local named constants. Bash: named variables, `readonly` where appropriate.
- Obvious identities, indexes, and ordinary loop increments may remain literal. Do not extract every `0` or `1` into a constant.
- Never relax uncertainty, tracking, clearance, speed, or timeout thresholds merely to obtain passing results. A parameter change needs the same reasoning and verification as an algorithm change.

## 8. Clarification and decision policy — mandatory

**Examples — investigate existing contracts before asking:**

```text
BAD:  "Timed mode can probably release reservations like the atomic baseline."
GOOD: Read the relevant implementation and algorithms.md. If release behavior is
      still unspecified for the requested change, ask which contract must apply.

BAD:  "Increase tracking_envelope_m until the collision scenario passes."
GOOD: Identify whether the failure is localization, tracking, or an invalid
      assumption; clarify a required threshold change before implementing it.
```

- Do not guess about material requirements affecting correctness, data integrity, compatibility, security, timing, or safety behavior. Inspect available code/configuration/documentation first; stop only the affected decision if it remains unresolved.
- Ask specific questions for unknown RPC layouts, reference frames, clock semantics, retry/order policies, reservation release, config schemas, or fault recovery. Wait before implementing that decision.
- Distinguish confirmed facts from assumptions. Do not invent simulator APIs, device capabilities, physical measurements, production values, or test outcomes.
- Follow established conventions for minor reversible choices without blocking work. Continue independent, unambiguous work while a material question is pending.

**Response template when blocked:**

```text
Blocked decision: <specific unknown>
Impact: <what could break>
Question: <one concrete decision requested from the developer>
Safe work completed: <if applicable>
```

## 9. Tests and workflow verification — mandatory

**Example — test the confirmed atomic release contract with pytest:**

```python
from fleet.reservation_table import ReservationTable


def test_stale_release_preserves_current_reservation():
    reservation_table = ReservationTable()
    reservation_token = reservation_table.acquire("AMR_01", {"node:X"})

    assert reservation_token is not None
    assert not reservation_table.release("AMR_01", "old-token", clear=True)
    assert reservation_table.valid("AMR_01", reservation_token)


def test_release_requires_clearance():
    reservation_table = ReservationTable()
    reservation_token = reservation_table.acquire("AMR_01", {"node:X"})

    assert reservation_token is not None
    assert not reservation_table.release("AMR_01", reservation_token, clear=False)
    assert reservation_table.valid("AMR_01", reservation_token)
    assert reservation_table.release("AMR_01", reservation_token, clear=True)
    assert not reservation_table.valid("AMR_01", reservation_token)
```

This example uses the current `ReservationTable` API and synthetic resource names. It can be collected by pytest from a test module; it does not verify simulator geometry or timed reservations. Extend tests using confirmed contracts, not invented fixture APIs.

**Workflow test matrix — select cases affected by the change:**

| Area | Expected assertion |
| --- | --- |
| Graph/routing | Valid path, unreachable destination, and geometry constraints |
| Atomic reservation | Head-on exclusion, FIFO, stale/duplicate token rejection, timeout retaining locks |
| Timed reservation | Between-sample conflicts, trajectory endpoints, tracking envelope, concurrent missions |
| Localization | Seeded measurements, dropout/staleness/uncertainty, no truth correction |
| ACC/load/braking | Applicable speed/payload bounds, gap response, profile limits, fault behavior |
| Transport | Delay/loss/duplicate behavior and confirmed ordering/retry policy |
| Dashboard | Invalid input, bounded queue, HTTP receipt, application on simulation thread |
| Pause/resume | Mode-specific slowdown/resume; resume does not clear a latched timed fault |
| Lua bridge | RPC layouts, coordinate conversion, watchdog, startup/reset/cleanup |
| Static assets/UI | HTML/CSS/JS routes and content types, interactions, responsive layout |
| Launcher | Missing executable, occupied port, failed child, cleanup limited to owned processes |

- For functional changes, add/update focused positive, negative, boundary, and failure-path tests. Use pytest, the existing framework; do not introduce a new framework without justification.
- Prefer controlled clocks, seeded inputs, mocks/fakes, and deterministic assertions. Check relevant atomic/timed paths when shared code changes.
- Scale validation to impact: documentation-only edits need document checks; pure logic changes need focused tests; adapter/bridge/scene changes need relevant CoppeliaSim verification when available.
- Mock results do not substitute for CoppeliaSim evidence. Syntax checks and HTTP tests do not prove browser layout or click behavior. Report unavailable simulator/browser/hardware verification explicitly.
- Run appropriate existing checks. Do not add a frontend build/test framework solely for a small asset split; use available tools and justify new dependencies.
- Report exact commands and actual results. Historical report counts are not the current test count. Never write PASS for an example, unexecuted command, or unrelated old report.

**Example commands — run only the checks appropriate to the change:**

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall main.py adapters communication fleet localization planning robot tools tests
bash -n setup.sh run_demo.sh open_project.sh
# If installed:
shellcheck setup.sh run_demo.sh open_project.sh

# New report name: do not overwrite a historical acceptance report.
.venv/bin/python tools/run_suite.py --backend mock --scenarios demo demo_legacy tc04_head_on tc05_obstacle tc07_transport --seeds 42 --report results/review_mock.json

# Requires an available CoppeliaSim installation and GUI environment.
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/run_suite.py --backend coppelia --scenarios demo --seeds 42 --report results/review_coppelia.json
```

## 10. Language-specific safeguards

### Python

- Follow PEP 8/257; add type hints to new/modified public interfaces where practical. Use context managers and avoid mutable defaults.
- Catch specific exceptions, preserve context, and make timeout/retry behavior explicit. Ensure cleanup runs on errors and interruption without hiding the primary failure.
- Keep HTTP concurrency synchronized and fleet mutation on the simulation thread. Avoid importing simulator dependencies into pure algorithm modules.

```python
# BAD: Shared mutable default.
# def append_robot_id(robot_id, robot_ids=[]): ...

# GOOD: Each default call owns its list.
def append_robot_id(robot_id: str, robot_ids: list[str] | None = None) -> list[str]:
    if robot_ids is None:
        robot_ids = []
    robot_ids.append(robot_id)
    return robot_ids
```

### Lua / CoppeliaSim bridge

- Use `local` by default. Globals must be intentional simulator callbacks, RPC entry points, or documented shared state; do not change existing callback/RPC visibility for style.
- Preserve lifecycle behavior, command reset, watchdog clock, and cleanup of owned UI/drawing resources. Avoid blocking waits in simulation callbacks.
- Document table shapes, missing-command behavior, and Lua one-based indexing versus Python zero-based indexing. Preserve world/body conversions and wheel order.
- Verify APIs against the installed simulator version and relevant official documentation when needed. Do not invent `sim`/`simUI` functions.

```lua
-- BAD: Accidental global state for a temporary measurement.
command_age_s = sim.getSimulationTime() - received

-- GOOD: Temporary measurement stays local; required callback stays global.
local command_age_s = sim.getSimulationTime() - received

function sysCall_beforeSimulation()
    commands = {}
    -- Existing timestamp reset policy must also be preserved.
end
```

### JavaScript

- Prefer `const`, use `let` for reassignment, avoid `var`. Keep static imports at the top if modules are used; do not adopt a framework/bundler without a justified requirement.
- Handle rejected promises, non-success HTTP status, and invalid response shapes. Distinguish network/server errors from command rejection.
- Use `textContent`/DOM APIs for dynamic labels and values. Avoid interpolating untrusted task/robot/error strings into `innerHTML`.
- Preserve receipt semantics and polling behavior. A failed state request must not display stale information as a confirmed live update.

```javascript
// BAD: fetch resolves even when the server returns an HTTP error.
const commandReceipt = await (await fetch('/api/tasks', requestOptions)).json();

// GOOD: Check status; let the caller display the rejection or network error.
const commandResponse = await fetch('/api/tasks', requestOptions);
const commandReceipt = await commandResponse.json();
if (!commandResponse.ok) {
  throw new Error(commandReceipt.error || 'Task submission failed');
}
// Display the receipt; do not mark the task completed here.
```

### HTML / CSS / SVG

- Keep markup semantic, nested, and readable. Associate labels with inputs, use appropriate button types, and expose command feedback through a status region.
- Keep CSS in a separate stylesheet, group rules by purpose, and support narrow viewports. Preserve visible keyboard focus and readable labels; do not communicate critical state through color alone.
- Keep JavaScript in separate files with external script references. Preserve DOM readiness through `defer` or an explicit module/lifecycle strategy.
- Document SVG coordinate scaling/y inversion and distinguish estimate from optional ground-truth overlays.

```html
<!-- GOOD: Associated label, explicit action type, accessible feedback. -->
<label for="payload">Payload (kg)</label>
<input id="payload" name="payload_kg" type="number" min="0" required>
<button id="pause" type="button">Pause</button>
<p id="feedback" role="status"></p>
```

### Bash / process launchers

- Match the shebang; the current scripts use Bash. Quote expansions and paths, check statuses, and preserve exit codes through `exec` when appropriate.
- Use `set -euo pipefail` only with a compatible error-handling design. Do not assume Bash syntax works in future `/bin/sh` scripts.
- Respect `COPPELIASIM_ROOT` and the project virtual environment. Do not install packages globally or silently rewrite machine configuration.
- Terminate only processes/process groups created by the launcher. Do not kill arbitrary listeners on an occupied port. Restrict destructive file operations to verified project-owned targets.

```bash
# BAD: Broadly kills unrelated simulator sessions.
# pkill -f coppeliaSim

# GOOD: Quote the configured path; replace only this launcher process.
simulator_root="${COPPELIASIM_ROOT:?Set COPPELIASIM_ROOT to the simulator directory}"
exec "$simulator_root/coppeliaSim.sh" "$scene_path"
```

The shell example illustrates explicit configuration, not a request to remove an existing documented path default. Python launcher cleanup must likewise use its recorded child/process-group identity.

### JSON / scene and result artifacts

- Keep valid, readable JSON with no comments or nonfinite numbers. Validate types, ranges, references, and units at the consuming boundary; preserve established keys and override order.
- Effective robot configuration starts with `config/robots.json` and is updated by `scenario.robot_overrides`; retain the effective configuration in run manifests.
- Keep geometry/config and saved scene consistent. After geometry or Lua bridge changes, rebuild/update the relevant `.ttt`/`.ttm` assets with project tools and verify the saved scene actually contains the intended changes.
- Scene/model binaries are required tracked assets. Do not hand-edit their bytes, regenerate unrelated assets, or discard intentional GUI changes without reviewing their source and purpose.
- Preserve historical acceptance evidence. Use separate run/report destinations; do not change acceptance criteria or replace old metrics to conceal a regression. Respect `.gitignore` rules for bulk telemetry/events and compact evidence.

```text
BAD:  Edit fleet_bridge.lua and assume an existing warehouse.ttt embeds the new code.
GOOD: Update/rebuild the saved scene, then validate the bridge loaded from that scene.

BAD:  Overwrite suite_coppelia_final.json with a partial exploratory mock run.
GOOD: Write a separately named mock report and identify its backend and scope.
```

## 11. Import and dependency organization — mandatory

**Default:** Declare dependencies near the top, before constants, functions, classes, and executable application logic. Keep them explicit, minimal, and deterministic. Preserve initialization contracts.

- Python: standard library, blank line, third-party, blank line, local imports. Prefer absolute imports; no wildcards. Do not move imports across runtime path setup blindly.
- JavaScript: static imports at module top when using modules. Dynamic imports need a documented runtime-loading reason. Reference external CSS/JS from HTML without introducing dependencies on accidental script order.
- Lua: put `require` dependencies near the top where lifecycle permits. A callback-local `require` is allowed only when a verified initialization/lifecycle constraint requires it; document the reason next to it.
- Bash: keep required `source`/`.` statements near initialization. Function-local sourcing requires an intentional documented runtime context.
- Keep runtime dependencies declared in `requirements.txt` and test dependencies in `requirements-dev.txt`; retain the existing pinning approach. Do not add unavailable or undeclared packages.
- Local/conditional imports require a demonstrated constraint, such as optional backend loading, runtime search-path setup, or justified lazy initialization. A test's convenience alone is not a reason.
- Before changing backend imports or launcher/path initialization, inspect existing call paths and import-time side effects. Ask only when a material runtime contract remains unclear.

**Example — ordinary dependencies stay at module scope:**

```python
# BAD: json has no demonstrated need for a local import.
def encode_command_receipt(command_status: str) -> str:
    import json
    return json.dumps({"status": command_status})

# GOOD: In the actual module, put this import before application definitions.
import json


def encode_command_receipt(command_status: str) -> str:
    return json.dumps({"status": command_status})
```

**Example — an existing runtime path constraint:**

```python
from pathlib import Path
import sys

# Direct script execution requires repository imports to resolve first.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from planning.graph import Graph
```

This mirrors the kind of setup used by project tools; it is not a recommendation to add path mutation everywhere. Preserve or improve it only after verifying supported invocation modes. Backend-local imports may remain only if their technical reason is confirmed and documented; do not assume every existing local import is necessary.

## 12. Codex delivery checklist

**Example — concise handoff format, not a claim of completed work:**

```text
Changed:
- dashboard/index.html: structure and external asset references
- dashboard/styles.css: presentation and responsive layout
- dashboard/app.js: API calls, rendering, and events
- tools/dashboard.py: explicit static asset routes

Design: preserved API payloads, receipt semantics, and simulation-thread ownership.
Validation: list exact commands actually run, with their real results.
Not verified: list browser/simulator checks that could not be performed.
```

Before considering a task complete:

1. Verify requested behavior and resolve material unanswered requirements.
2. Check naming, units, clocks, frames, and preserved public interfaces.
3. Update accurate documentation and meaningful comments; keep source readable.
4. Review file responsibilities, HTML/CSS/JS separation, imports, dependencies, validation, errors, concurrency, and cleanup.
5. Add/update focused tests for functional changes and applicable failure paths; document-only changes need proportionate document checks.
6. Run relevant available checks, tests, and scene/browser verification. Confirm effective config and saved scene consistency when affected.
7. Summarize changed files, design decisions, exact commands/results, and remaining limitations. Distinguish mock, CoppeliaSim, browser, and hardware evidence.

**Priority:** correctness and data/safety behavior first; explicit requirements and interface contracts next; readability, testability, and maintainability throughout. Investigate before asking; ask rather than invent material requirements.
