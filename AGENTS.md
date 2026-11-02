# AGENTS.md — SignalNED Engineering Rules

## Purpose and scope

These instructions apply to all Codex-generated or Codex-modified code in this repository, including Python, C, JavaScript, Bash, and POSIX shell scripts. Optimize for correctness, maintainability, reviewability, extensibility, and safe integration with existing SignalNED components. Follow more specific project documentation and subsystem `AGENTS.md` files when present; do not silently override existing public interfaces or established conventions.

## 1. Naming conventions

**Examples — naming (BAD → GOOD):**

```python
# BAD: Ambiguous subject, missing units, and vague action.
t = 60
def process(data): ...

# GOOD: Subject + property (+ unit); action + object.
mqtt_heartbeat_interval_s = 60
def publish_mqtt_heartbeat(device_id: str) -> None: ...
```

```c
/* BAD */
int x;
int do_it(void);

/* GOOD */
uint32_t eeg_sample_count;
int validate_eeg_frame(const uint8_t *frame, size_t frame_size_bytes);
```

```javascript
// BAD
const status = 'connected';
function send(data) { /* ... */ }

// GOOD: S_V meaning; idiomatic JavaScript camelCase.
const mqttConnectionStatus = 'connected';
function publishEegPacket(eegPacket) { /* ... */ }
```

```bash
# GOOD: Shell function and variable names.
modem_retry_count=0
check_modem_registration() { :; }
```

**Naming decision rule:** prefer established public API identifiers over renaming for style. `S_V` means **Subject + Value/Property**, not necessarily exactly two words. Never prefix every local name mechanically.


- Choose descriptive, unambiguous English names. Avoid vague names such as `data`, `temp`, `handle`, or `process` when a more specific name is available.
- Name functions by their intent, normally **verb + object + optional context**: `validate_eeg_packet`, `publish_mqtt_heartbeat`, `read_adc_register`. Predicate functions should use `is_`, `has_`, or `can_` (or `is`, `has`, `can` in JavaScript).
- Use `snake_case` for Python/C/Shell functions and `camelCase` for JavaScript functions. Follow existing platform APIs and externally mandated identifiers when integration requires them.
- Use the project-specific **S_V (Subject_Value)** principle for variables: include the subject/owner and its state, measurement, or property (for example, `device_status`, `mqtt_connection_state`, `eeg_sample_rate_hz`). In JavaScript write the equivalent `deviceStatus`, `mqttConnectionState`, `eegSampleRateHz`.
- The S_V principle is semantic, not a mandatory two-token spelling. Add context/units when useful. Do not rename established interfaces or use misleading prefixes just to satisfy a pattern.
- Use conventional names for class/type identifiers, constants, required framework parameters, and standard short loop indices when clearer.
- Python: modules/functions/variables `snake_case`, classes `PascalCase`, constants `UPPER_SNAKE_CASE` (PEP 8).
- C: files/functions/variables `snake_case`; macros `UPPER_SNAKE_CASE`; document any public module prefix. Avoid identifiers reserved by the compiler or C standard.
- JavaScript: functions/variables `camelCase`, classes `PascalCase`, stable module constants `UPPER_SNAKE_CASE` when appropriate; preserve established API field names.
- Shell: files normally `kebab-case.sh` or existing repo style; functions/local variables `snake_case`; exported environment variables `UPPER_SNAKE_CASE`.
- Keep filenames descriptive of their module responsibility. Keep one primary responsibility per module/file where practical.

## 2. Technical documentation

**Examples — technical API documentation:**

```c
/**
 * @file eeg_frame.c
 * @brief Validate and decode EEG acquisition frames.
 */

/**
 * @brief Check the size and header of one EEG frame.
 * @param frame Pointer to received bytes; must not be NULL.
 * @param frame_size_bytes Number of accessible bytes in frame.
 * @return true if the frame satisfies the configured format; otherwise false.
 * @note Does not read beyond frame_size_bytes or modify frame.
 */
bool validate_eeg_frame(const uint8_t *frame, size_t frame_size_bytes);
```

```python
"""MQTT heartbeat publishing for SignalNED devices."""

def publish_mqtt_heartbeat(device_id: str) -> None:
    """Publish one heartbeat for the specified device.

    Args:
        device_id: Device identifier used by the configured topic builder.

    Raises:
        MqttPublishError: If the broker rejects or times out the publish.
    """
```

```javascript
/**
 * Publish a validated EEG packet to the configured transport.
 * @param {Uint8Array} eegPacket - Encoded EEG payload bytes.
 * @returns {Promise<void>} Resolves only after the transport accepts the send.
 * @throws {Error} On validation or transport failure.
 */
async function publishEegPacket(eegPacket) { /* ... */ }
```

```bash
# check_modem_registration
# Check the modem's registration state with the configured AT interface.
# Returns: 0 when registered; nonzero on timeout, command failure, or no service.
check_modem_registration() { :; }
```

Document *actual* contract behavior, not an assumed ACK, network guarantee, sampling rate, or undocumented device property.


- Add a concise file/module header describing purpose, responsibilities, important dependencies, and relevant constraints. Keep it accurate after edits.
- C: use Doxygen for nontrivial public functions and modules (`@file`, `@brief`, `@param`, `@return`, and `@note`/`@warning` when needed). Describe units, ownership, preconditions, side effects, error behavior, and thread/interrupt safety when relevant.
- Python: use standard docstrings (PEP 257), with Args/Returns/Raises sections for nontrivial interfaces. Do not force C-style Doxygen syntax into Python.
- JavaScript: use JSDoc (`@param`, `@returns`, `@throws`) for exported or nontrivial functions; document async behavior and data shapes when useful.
- Shell: use a concise header and function comments describing arguments, outputs, exit statuses, dependencies, and side effects. Shell documentation does not require Doxygen syntax.
- Documentation must be technical, specific, concise, and consistent with actual behavior. Never claim testing or guarantees that have not been verified.

## 3. Meaningful code comments

**Examples — explain intent and constraints, not syntax:**

```python
# BAD: Repeats the statement without adding information.
# Increment the count.
eeg_frame_count += 1

# GOOD: The same block needs only one comment when the reason matters.
# Reject gaps before publishing to avoid presenting discontinuous samples as one frame.
if eeg_sequence_number != expected_sequence_number:
    raise EegSequenceError("Missing EEG frame")

expected_sequence_number += 1
```

```c
/* GOOD: Explain a hardware ordering constraint only when verified in its manual. */
/* Clear the documented pending status before enabling this interrupt. */
clear_adc_pending_status();
enable_adc_data_ready_interrupt();
```

Avoid comments that assert a hardware ordering rule until it has been checked against the relevant reference manual.


- Comment non-obvious lines or logical blocks where intent, invariants, hardware behavior, concurrency, timing, protocol format, failure handling, or workaround reasoning would otherwise be unclear.
- Prefer short English comments **above** the relevant statement/block; keep the comment immediately adjacent to the code it explains.
- Avoid line-by-line narration of self-explanatory statements and avoid stale or redundant comments. Group closely related statements under one meaningful block comment.
- For hardware register access, state the peripheral, register/bit meaning, required ordering, and reference-manual assumptions when known.
- Mark unresolved issues with actionable `TODO` comments that include the missing information; do not use TODOs to conceal unimplemented required behavior.

## 4. Formatting and whitespace

**Examples — group steps by responsibility:**

```python
# BAD: No visual separation between validation, conversion, and I/O.
if not eeg_packet: raise ValueError("empty")
eeg_payload = encode_eeg_packet(eeg_packet)
mqtt_client.publish(eeg_topic, eeg_payload)
logging.info("EEG packet published")

# GOOD: One coherent block per phase.
if not eeg_packet:
    raise ValueError("Empty EEG packet")

# Encode the validated measurement before transport.
eeg_payload = encode_eeg_packet(eeg_packet)

mqtt_client.publish(eeg_topic, eeg_payload)
logging.info("EEG packet publish requested")
```

Do **not** insert a blank line between each parameter assignment or tightly related register operation merely for visual spacing.


- Separate imports/includes, constants, types, helpers, and public APIs into readable sections.
- Use blank lines between logical blocks: validation, initialization, processing, I/O, cleanup, and return paths. Keep tightly related statements together.
- Do not insert blank lines between every statement; whitespace should communicate structure.
- Keep indentation consistent with the language and existing repository style. Avoid deeply nested branches by using guard clauses and small helpers.
- Use existing formatters/linters when configured. Do not introduce unrelated formatting churn into focused changes.

## 5. Architecture, modularity, and integration

**Examples — isolate acquisition, processing, and transport:**

```text
BAD:  eeg_reader.py → reads SPI + decodes samples + owns AWS credentials + publishes MQTT
GOOD: adc_driver → eeg_decoder → eeg_workflow → mqtt_transport
                                  (interfaces between layers)
```

```python
# GOOD: Inject the transport so logic can be tested without AWS or a device.
class EegUploadWorkflow:
    def __init__(self, eeg_transport):
        self.eeg_transport = eeg_transport

    def upload_eeg_frame(self, eeg_frame: bytes) -> None:
        validated_payload = validate_and_encode_eeg_frame(eeg_frame)
        self.eeg_transport.publish(validated_payload)
```

Avoid introducing a broad plugin framework for a single fixed hardware backend; add an abstraction only when it simplifies testing or protects a real integration boundary.


- Before a significant change, inspect the current architecture, contracts, call sites, build system, configuration, and test structure.
- Respect separation of concerns: hardware/driver, platform abstraction, business logic, transport/protocol, application orchestration, and UI should remain decoupled where practical.
- Keep interfaces explicit and stable. Prefer dependency injection or small abstractions to hard-coded globals and platform-specific assumptions.
- Design for testability, replacement of hardware backends, future protocol changes, and clear failure recovery—without speculative overengineering.
- Do not introduce dependencies, change on-wire protocol formats, MQTT topics, sampling rates, timing assumptions, persistence schema, or public APIs without justification and explicit authorization when behavior/compatibility could change.
- For device-facing code, consider resource lifetime, concurrency, interrupt safety, timeouts, memory bounds, retries, disconnections, and recovery.

## 6. Code organization and implementation quality

**Examples — guard clauses and explicit errors:**

```python
# BAD: Nested logic, silently discards transport errors.
def send_eeg_packet(eeg_packet, mqtt_client):
    if eeg_packet:
        if mqtt_client:
            try:
                mqtt_client.publish(eeg_packet)
            except Exception:
                pass

# GOOD: Validate early; preserve the failure for the caller.
def publish_eeg_packet(eeg_packet: bytes, mqtt_client) -> None:
    if not eeg_packet:
        raise ValueError("EEG packet must not be empty")

    if mqtt_client is None:
        raise ValueError("MQTT client is not configured")

    mqtt_client.publish(eeg_packet)
```

```javascript
// GOOD: Preserve units and handle the rejection explicitly.
async function connectMqttClient(mqttClient, mqttConnectTimeoutMs) {
  await mqttClient.connect({ timeout: mqttConnectTimeoutMs });
}
```


- Make each function perform one coherent task; split it when responsibilities, branches, or side effects become difficult to review.
- Validate external inputs and return meaningful error/status information. Do not swallow exceptions or silently ignore failure codes.
- Centralize repeated logic and shared configuration. Avoid hidden state and duplicated protocol definitions.
- Use explicit units in names (`_ms`, `_bytes`, `_hz`) and document conversions and ranges.
- Preserve existing behavior unless change is explicitly requested. Limit diffs to the task scope.
- Do not add speculative fallback paths that mask hardware, configuration, or service failures.

## 7. Named constants; no unexplained magic numbers

**Examples — use named, unit-aware constants:**

```c
/* BAD: The meaning of 60000 is unclear. */
if (elapsed_ms > 60000U) { handle_timeout(); }

/* GOOD: Named constant with the same unit as elapsed_ms. */
#define MQTT_HEARTBEAT_TIMEOUT_MS (60000U)
if (elapsed_ms > MQTT_HEARTBEAT_TIMEOUT_MS) { handle_timeout(); }
```

```python
# BAD
if elapsed_seconds > 60:
    reconnect_mqtt()

# GOOD: 60 seconds is an example policy, not an asserted device requirement.
MQTT_HEARTBEAT_TIMEOUT_S = 60
if elapsed_seconds > MQTT_HEARTBEAT_TIMEOUT_S:
    reconnect_mqtt()
```

```javascript
const MQTT_CONNECT_TIMEOUT_MS = 10_000;
await connectMqttClient(mqttClient, MQTT_CONNECT_TIMEOUT_MS);
```

```bash
readonly MODEM_REGISTRATION_TIMEOUT_S=30
```

**Allowed literal:** `for (size_t index = 0; index < frame_count; ++index)` uses `0`/`1` as ordinary iteration mechanics. Avoid misusing `#define` for every number: a typed `const` or `enum` may be safer in C, and a configurable runtime value should not be hard-coded at all.


- Replace non-obvious numeric literals with clearly named constants and units, and cite their origin when relevant (datasheet, protocol, product requirement).
- C: prefer typed constants or `enum` for ordinary values; use `#define` for preprocessor configuration, register masks, conditional compilation, and cases requiring compile-time macro semantics. Use parentheses for function-like macros; avoid macro side effects.
- Python: use module-level `UPPER_SNAKE_CASE` constants or enums.
- JavaScript: use `const` and descriptive names; `UPPER_SNAKE_CASE` is suitable for shared immutable configuration constants.
- Shell: use named, preferably `readonly`, variables for configurable thresholds and timeouts.
- Exceptions: obvious mathematical identities (`0`, `1`), straightforward indexes/loop increments, and literals whose meaning is fixed and self-evident may remain literal. Protocol-defined numeric identifiers still need documentation and usually a symbolic constant.
- Do not arbitrarily change validated hardware or protocol values.

## 8. Clarification and decision policy — mandatory

**Examples — ask before implementing an unspecified contract:**

```text
BAD: "The EEG sample rate is probably 1000 Hz; I will hard-code it."
GOOD: "Which sample rate is required by the current ADC configuration,
       and where is the source of truth (register configuration or contract)?"

BAD: "I will retry MQTT publishing every second forever."
GOOD: "Should failed EEG packets be retried? If yes, what are the retry
       limit, backoff, ordering, expiry, and duplicate-handling requirements?"
```

**Codex response template when blocked:**

```text
Blocked decision: <specific unknown>
Impact: <what could break>
Question: <one concrete decision requested from developer>
Safe work completed: <only if applicable>
```

Do not ask about trivial formatting already settled by these rules; stop only the part whose correctness depends on the unanswered requirement.


- **Do not guess about material requirements.** If ambiguity affects correctness, hardware safety, data integrity, API compatibility, security, timing, protocol behavior, or test expectations, STOP the affected implementation and ask the developer specific, concise questions. Wait for clarification before proceeding with that decision.
- Examples: unknown EEG frame layout, register bit meanings, ADC sampling rate, MQTT topic/payload contract, storage schema, modem power sequence, or expected retry policy.
- Distinguish confirmed facts from assumptions and document sources. Do not invent registers, APIs, device capabilities, production values, or test results.
- For minor, reversible stylistic choices with no behavioral impact, follow existing project conventions without blocking work.
- If independent, unambiguous parts can be completed safely, complete those parts and clearly identify what remains blocked.

## 9. Tests and workflow verification — mandatory

**Examples — positive, negative, and boundary tests:**

```python
import unittest
from unittest.mock import Mock

class TestEegUploadWorkflow(unittest.TestCase):
    def test_valid_frame_publishes_once(self):
        eeg_transport = Mock()
        eeg_workflow = EegUploadWorkflow(eeg_transport)
        eeg_workflow.upload_eeg_frame(build_valid_test_frame())
        eeg_transport.publish.assert_called_once()

    def test_invalid_frame_is_not_published(self):
        eeg_transport = Mock()
        eeg_workflow = EegUploadWorkflow(eeg_transport)
        with self.assertRaises(EegFrameError):
            eeg_workflow.upload_eeg_frame(b"invalid")
        eeg_transport.publish.assert_not_called()
```

The snippet is a **test design illustration**, not executable standalone code; `build_valid_test_frame`, `validate_and_encode_eeg_frame`, and `EegFrameError` must be implemented using the **confirmed** EEG frame contract.

**Workflow test matrix (adapt to confirmed requirements):**

| Scenario | Expected assertion |
| --- | --- |
| Network becomes available | One check-connection event after activation, if contract requires it |
| Connected and timer reaches heartbeat deadline | Heartbeat emitted at configured cadence |
| EEG frame passes validation | Exactly the expected publish attempt/payload |
| Invalid EEG frame | Rejected; no publish |
| MQTT disconnects during upload | Explicit error or approved queue/retry path |
| Duplicate or reordered frame | Behavior matches the documented deduplication/order contract |
| Restart with pending data | Persistence/recovery follows confirmed requirements |

```bash
# Example commands; adjust module paths to the current repository.
python3 -m compileall src tests
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash -n scripts/check-modem.sh
# If installed:
shellcheck scripts/check-modem.sh
```

Report real outcomes separately from planned tests; never write “PASS” merely because a test example exists.


- For every functional change, add or update focused tests that demonstrate expected behavior, edge cases, invalid inputs, error paths, timeouts, and recovery where applicable.
- Test at appropriate levels: unit tests for pure logic, mocks/fakes for hardware or network interfaces, integration tests for module interactions, and end-to-end/workflow tests for critical paths.
- For SignalNED workflows, cover applicable paths such as connectivity initialization, MQTT check-connection, periodic heartbeat, EEG capture/frame validation, data upload, reconnection, duplicate handling, queue/buffer behavior, and shutdown/restart. Confirm expected contracts before encoding them as tests.
- Include negative-path tests: missing hardware, malformed frames, network loss, partial writes, invalid configuration, boundary values, and resource cleanup as relevant.
- Prefer deterministic tests with controlled clocks, seeded inputs, and mocked external services. Hardware-in-the-loop tests must be clearly identified and must not be claimed as run unless real hardware was used.
- Run the relevant existing tests and linters when the environment supports them. Never claim tests passed without actually executing them.
- Report exact test commands and outcomes. If tests cannot run, state the blocker and what remains unverified.

## 10. Language-specific safeguards

**Examples — language-specific hazards:**

**Python — no mutable default state:**

```python
# BAD
# def append_eeg_frame(eeg_frame, frame_buffer=[]): ...

# GOOD
def append_eeg_frame(eeg_frame: bytes, frame_buffer: list[bytes] | None = None):
    if frame_buffer is None:
        frame_buffer = []
    frame_buffer.append(eeg_frame)
    return frame_buffer
```

**C — `volatile` is for MMIO, not a concurrency lock:**

```c
/* Illustration only: address and bit definitions MUST come from the SoC manual. */
#define ADC_STATUS_REGISTER_ADDR (0x00000000UL) /* PLACEHOLDER: never deploy */
/* BAD: Do not deploy a fabricated hardware address. */
/* GOOD pattern once verified: volatile-qualified MMIO register pointer. */
/* volatile const uint32_t *adc_status = (volatile const uint32_t *)VERIFIED_ADC_STATUS_ADDR; */
```

For real driver code, use the platform's verified register map and synchronization primitives; never copy the placeholder as an actual address.

**JavaScript — handle rejected promises:**

```javascript
// BAD
// mqttClient.publish(packet);

// GOOD (when publish returns a Promise in the selected library)
try {
  await mqttClient.publish(packet);
} catch (transportError) {
  reportMqttPublishFailure(transportError);
  throw transportError;
}
```

**Shell — quote paths and stop on failed file operations:**

```bash
# BAD: Splits paths containing spaces.
# rm -rf $output_dir

# GOOD: Validate the target and quote the expansion.
if [[ -z "${output_dir:-}" || "$output_dir" == "/" ]]; then
    printf '%s\n' 'Invalid output directory' >&2
    exit 1
fi
rm -rf -- "$output_dir"
```

Even this guard is not sufficient for arbitrary untrusted paths; restrict destructive operations to known, project-owned build directories and verify canonical paths where needed.


### Python
- Follow PEP 8 and PEP 257. Prefer type hints for new/modified public interfaces. Use context managers for resources; avoid mutable default arguments.
- Catch specific exceptions; preserve traceback/context; apply clear timeout and retry policies.
- Use `pytest` or `unittest` consistent with the repository. Do not introduce a new framework without reason.

### C / embedded and Linux interfaces
- Follow the compiler/toolchain settings and existing C standard. Prefer `stdint.h` types for protocol and register widths.
- Apply `volatile` to memory-mapped I/O as required, not as a replacement for synchronization or atomicity.
- Validate pointer, buffer size, index, endian, alignment, ownership, and lifetime assumptions.
- Check return codes and consider ISR constraints, data races, undefined behavior, and memory/resource bounds.
- Where applicable, follow project-selected MISRA C rules; do not claim compliance without an actual check.

### JavaScript
- Follow the repository's lint rules and established module system. Prefer `const`, use `let` when reassignment is necessary, avoid `var`.
- Handle rejected promises and async errors; validate inbound messages and distinguish network errors from data errors.
- Use the repository's test framework (for example, Jest or Vitest if already configured).

### Bash / POSIX shell
- Match the actual interpreter in the shebang; do not assume Bash-only syntax in `/bin/sh` scripts.
- Quote expansions and paths, check exit statuses, and avoid dangerous unguarded `rm`, `sudo`, or broad file operations.
- Use `set -euo pipefail` only where Bash semantics and the script's error-handling design make it appropriate; do not apply it blindly to POSIX `sh`.
- Use ShellCheck and `bash -n` / `sh -n` when available; test successful and failing command paths.

## 11. Import and dependency organization — mandatory

**Default rule:** Declare dependencies at the top of the source file, before constants, functions, classes, and executable application logic. Do not insert imports inside functions, methods, loops, exception handlers, or conditionals merely for convenience. Keep imports explicit, minimal, and deterministic. Preserve import-time behavior and existing initialization contracts.

- **Python:** Follow PEP 8: standard-library imports, blank line, third-party imports, blank line, local application imports. Prefer absolute imports where practical. Do not use wildcard imports. If import order matters because paths or environments are initialized dynamically, do not move imports blindly.
- **C:** Put required `#include` directives at file scope near the top; group related system, vendor/BSP, and local headers consistently. Use include guards or `#pragma once` according to project convention in headers. Never place `#include` inside a function to hide dependencies.
- **JavaScript:** Put static `import` declarations at module top; group external packages before local modules. Use dynamic `import()` only for documented code splitting, optional/runtime-dependent loading, or other verified requirements.
- **Bash/POSIX shell:** Keep required `source` / `.` statements near the top, after the shebang and initial safety/configuration setup. Source within a function only when intentional runtime context is required; document the reason. POSIX `sh` uses `.`, not `source`.
- Remove unused imports. Do not add a dependency that is not available in the target Yocto image or declared application environment.
- **Exceptions:** A function-local or conditional import is allowed only when a demonstrable technical constraint requires it (e.g., optional dependency, circular-import mitigation, lazy loading with a justified resource/performance goal, or runtime `sys.path` initialization). Add a short English comment immediately above the exceptional import explaining **why** it must be local. Prefer improving dependency boundaries over normalizing circular imports.
- **Clarification gate:** If an import depends on runtime setup or an unclear Yocto packaging/runtime contract, ask the developer before changing the import location or dependency resolution behavior.

**Example — Python (BAD: unnecessary local import):**

```python
def publish_heartbeat(device_id: str) -> str:
    import json

    return json.dumps({"device_id": device_id, "status": "online"})
```

**Example — Python (GOOD: module-level import):**

```python
import json


def publish_heartbeat(device_id: str) -> str:
    return json.dumps({"device_id": device_id, "status": "online"})
```

**Example — Python (GOOD: justified exception, SignalNED/Yocto):**

```python
from pathlib import Path
import sys


def configure_eeglib(eeglib_checkout: Path) -> Path:
    eeglib_checkout = eeglib_checkout.resolve()
    expected_package = eeglib_checkout / "eeglib" / "__init__.py"
    if not expected_package.is_file():
        raise FileNotFoundError(f"Missing EEG package: {expected_package}")

    sys.path.insert(0, str(eeglib_checkout))

    # Import after configuring the runtime checkout search path.
    import eeglib

    imported_package = Path(eeglib.__file__).resolve()
    if imported_package != expected_package.resolve():
        raise RuntimeError("Incorrect eeglib installation was imported")

    return eeglib_checkout
```

The example above illustrates an **exception**, not an unconditional recommended implementation. In production, prefer installing or packaging `eeglib` properly within Yocto. Check existing interpreter state (including a previously cached `sys.modules['eeglib']`), paths, and project requirements before changing the loader. Do not assume moving the import to module scope is safe.

**Example — C (BAD → GOOD):**

```c
/* BAD: dependency hidden inside a function. */
void update_adc(void)
{
    #include "adc_driver.h"
    adc_read_status();
}

/* GOOD: place #include "adc_driver.h" at the file top instead. */
```

**Example — JavaScript (BAD → GOOD):**

```javascript
// BAD: unnecessary runtime import for a fixed dependency.
async function sendHeartbeat(payload) {
    const { publishMessage } = await import('./mqttClient.js');
    return publishMessage(payload);
}

// GOOD: in the actual file, keep this import at the top.
import { publishMessage } from './mqttClient.js';

async function sendHeartbeat(payload) {
    return publishMessage(payload);
}
```

**Example — shell (BAD → GOOD):**

```bash
# BAD: hidden setup dependency.
start_signalned() {
    source "./signalned-env.sh"
    run_signalned
}

# GOOD: source during script initialization (when valid for this project).
# Place this line at the top, after the shebang and initial setup:
source "./signalned-env.sh"

start_signalned() {
    run_signalned
}
```

**Review requirement:** Confirm that imports/includes are top-level by default, organized by source, used, available in the target environment, and tested for import-time errors. Treat any local import as an explicit exception that the reviewer can understand.

---

## 12. Codex delivery checklist

**Example — concise final Codex handoff:**

```text
Changed:
- mqtt/heartbeat.py: added interval validation and publish error reporting
- tests/test_heartbeat.py: added deadline, invalid interval, and disconnect cases

Design: kept timing logic separate from transport adapter.
Validation run:
- python3 -m compileall mqtt tests: PASS (only if actually executed)
- python3 -m unittest discover -s tests -v: PASS (only if actually executed)
Not verified: hardware-in-the-loop timing on the SignalNED board.
Open question: required reconnect backoff policy, if not provided.
```

Never fabricate changed paths or validation results; the example is a reporting format only.


Before considering a task complete:

1. Verify the requested behavior and any unanswered requirements.
2. Ensure names follow the language convention and S_V semantics where applicable.
3. Update concise technical documentation and meaningful comments.
4. Review module boundaries, import placement/dependency availability, error handling, constants, and readable formatting.
5. Add tests for logic, edge cases, failure paths, and affected workflows.
6. Run available relevant formatters, static checks, tests, and build commands.
7. Summarize changed files, design decisions, actual commands/results, and any remaining risks or hardware-only verification.

**Priority:** correctness and hardware/data safety first; explicit developer requirements and interface contracts next; readability, testability, and maintainability throughout. Ask rather than invent.