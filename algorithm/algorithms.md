# Fleet Planning, Localization and Control

Both coordination modes route robots through ordered stops and back to parking. Atomic mode reserves resources for the round trip. Timed mode reserves positions along a trajectory and controls progress with a shared clock.

[Quick start](../README.md#quick-start) · [Runtime architecture](../REFERENCE.md#system-architecture) · [Test commands](../REFERENCE.md#testing-and-validation)

## System workflow

```mermaid
flowchart TD
    Task[Validate robot and stops] --> Route[A-star through stops and home]
    Route --> Mode{Coordination}
    Mode -->|Atomic| Bundle[Request route bundle]
    Bundle --> Grant{Valid token?}
    Grant -->|Pending| Wait[Keep request priority]
    Wait --> Grant
    Grant -->|Owner timeout| Block[Retain blocked resources]
    Grant -->|Yes| Nav[Waypoint navigation and local stop checks]
    Mode -->|Timed| Search[Search departure slots]
    Search --> Fit{Clear trajectory?}
    Fit -->|No| Later[Try a later slot or wait for a plan change]
    Later --> Search
    Fit -->|Yes| Track[Advance common phase and track reference]
    Nav --> Home[Check return to parking]
    Track --> Home
    Home --> Finish[Apply mode-specific completion checks]
```

## Routing and atomic reservations

[Graph](../planning/graph.py) resolves station aliases, stores directed connections and adds reverse links for bidirectional edges. [A*](../planning/astar.py) minimizes cumulative edge length in metres with straight-line distance to the goal as its heuristic. Speed limits affect execution. Unreachable goals raise an error.

The [atomic manager](../fleet/fleet_manager.py) requests non-parking nodes, direction-independent edge keys and applicable zones as a bundle. The [traffic manager](../fleet/traffic_manager.py) orders requests by first receipt time and then by robot ID. An older request keeps priority on intersecting resources. Disjoint bundles may proceed concurrently.

The [reservation table](../fleet/reservation_table.py) retains ownership after a heartbeat timeout. A release requires the current token, a completed trip and a fresh, valid pose. The estimated distance to home must be within the arrival tolerance plus pose uncertainty. Every non-parking node must be farther away than the sum of the robot radius, safety margin and uncertainty.

The [atomic stop check](../robot/safety_controller.py) considers pose validity, age and grant validity before obstacle clearance. For speed $v$, acceleration setting $a$, step $\Delta t$ and margin $m$, its clearance threshold in metres is

$$
d_{atomic}=v^2/(2a)+v\Delta t+m.
$$

## Motion limits

[Motion profiles](../robot/motion_profile.py) use total mass $M$ in kg, friction coefficient $\mu$ and gravitational acceleration $g=9.81$ m/s². Each acceleration or braking magnitude is the minimum of its configured cap, force divided by mass and $\mu g$. A positive load also activates the loaded speed cap.

| [Demo](../config/scenarios/demo.json) payload | Total mass | Speed cap | Drive acceleration | Service brake | Emergency brake |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 kg | 250 kg | 2.0 m/s | 0.80 m/s² | 0.60 m/s² | 1.00 m/s² |
| 600 kg | 850 kg | 1.5 m/s | 0.80 m/s² | 0.60 m/s² | 1.00 m/s² |
| 1000 kg | 1250 kg | 1.5 m/s | 0.64 m/s² | 0.56 m/s² | 0.96 m/s² |

For an edge of length $L$ and duration $T$, normalize elapsed phase time to $u$ in $[0,1]$. The rest-to-rest position interpolates between world points $p_0$ and $p_1$.

$$
q(u)=10u^3-15u^4+6u^5,\qquad p(u)=p_0+(p_1-p_0)q(u).
$$

Velocity and acceleration vanish at both ends. With speed limit $v$, acceleration limit $a$ and jerk limit $j$, the planner reserves half the acceleration and jerk capacity for tracking.

$$
T=\max\left(\frac{1.875L}{v},\sqrt{\frac{10L}{\sqrt{3}\,(0.5a)}},\sqrt[3]{\frac{60L}{0.5j}}\right).
$$

The speed bound uses the lower of the profile cap and the scenario edge override when provided, otherwise the graph edge limit. Station service inserts a stationary segment.

## Timed reservations

[TimedReservations](../planning/timed_trajectory.py) tries later departures along the selected route. Unplanned robots occupy home. Planned robots also occupy home outside their trip intervals.

1. Start a search 0.5 phase seconds ahead. The default slot is 0.5 s and the search horizon is 900 s.
2. Check the route against stationary unplanned robots. Delaying departure cannot clear a permanently obstructed route.
3. Sample the candidate and committed plans on a common grid with spacing at most `reservation_sample_s`.
4. Minimize relative distance along each pair of sample chords. Reject conflicts and try the next slot.
5. Commit the first feasible plan for the current schedule version. Restart if the version changes or the requested departure has passed.

For relative start vector $r$ and relative displacement $d$ over a sample interval, the closest fraction is

$$
\lambda=\operatorname{clip}\left(-\frac{r\cdot d}{d\cdot d},0,1\right),\qquad D=\lVert r+\lambda d\rVert.
$$

For zero relative displacement use the initial distance. The test rejects $D < 2(R+E)+a_c h^2/4$, where $R$ is the body radius, $E$ the tracking envelope, $a_c$ the configured acceleration and $h$ the configured sampling interval. The demo threshold is $2(0.40+0.08)+0.8(0.1)^2/4=0.962$ m.

The [timed fleet](../fleet/parallel_fleet.py) advances up to four search steps per robot per tick by default. `PLANNING` can span ticks. `PLANNING_WAIT` indicates that the current plan set could not yield a usable schedule. The search budget limits candidate count, leaving the cost of each candidate dependent on route length and fleet size.

## Shared phase and adaptive cruise control

Let $t$ be simulation time and $\phi$ phase time. Every plan uses the same scale $s$ in $[0,1]$.

$$
\phi_{k+1}=\phi_k+s_{k+1}\Delta t.
$$

A pause, active planning, unavailable measurements or an approaching unconfirmed grant can request zero scale. With slew bound $k=0.15$ per second, ordinary scale changes are limited to $k\Delta t$ per tick. The grant check anticipates a stopping distance of $s^2/(2k)$ in phase seconds plus one step. Simulation time continues during an operational pause.

[Adaptive cruise control](../robot/adaptive_cruise.py) starts with the local directional gap. For a peer ahead, project relative position onto travel and lateral axes to obtain $x$ and $y$. With combined radius $C=2R+U_i+U_j$ and peer sample age $A$, a peer inside the corridor contributes

$$
d_{peer}=x-\sqrt{C^2-y^2}-v_i A.
$$

Use the smallest gap $d$. For margin $m$ including ego uncertainty, reaction time $\tau$ and positive coordination deceleration $b$, the stationary-obstacle model gives

$$
d_{stop}=m+v\tau+\frac{v^2}{2b},\qquad
v_{safe}=\sqrt{(b\tau)^2+2b\max(0,d-m)}-b\tau.
$$

Timed cruise uses `coordination_deceleration_mps2` (0.12 by default). A leading peer adds a headway cap of $\max(0,d-m)/T_h$. The smallest applicable safe-to-reference speed ratio limits the fleet's desired scale. This preserves relative timing during slowdown.

## Localization and tracking

| Mode | Measurement | Interpretation |
| --- | --- | --- |
| L0 | [Ground truth](../localization/ground_truth.py) | Explicit reference mode |
| L1 | Gaussian noise on world X and Y | Uncertainty of three noise standard deviations |
| L2 | Noisy 3D anchor ranges | Estimate planar position with known tag height |
| L3 | Range model with configurable first-anchor bias and outliers | Stress estimator validity |

[UWB simulation](../localization/uwb_simulator.py) models update intervals, dropout and delivery delay. Yaw comes from the simulation. For anchor $i$ at height $z_i$, tag height $z_t$ and measured range $\rho_i$, the squared horizontal range is $\rho_i^2-(z_i-z_t)^2$. Subtract the first anchor equation to obtain a linear least-squares estimate. Five iterative least-squares updates refine it against 3D ranges.

With range Jacobian $J$, noise standard deviation $\sigma$ and RMS range residual $e$, the estimator uses the following uncertainty indicator in metres.

$$
U=3\sigma\sqrt{\operatorname{tr}((J^T J)^+)}+e.
$$

[Pose validation](../localization/validation.py) checks finite components and measurement, receipt and current simulation timestamps. The timed predictor integrates previous velocity, projects each new measurement forward by its age and blends it with the prediction. The blend gain is 0.2 for an existing non-L0 prediction and 1 for L0 or an uninitialized prediction.

For predicted position $\hat p$, current reference $p_k$, next reference $p_{k+1}$ and tracking gain $K$, the desired world velocity is

$$
v_{des}=\frac{p_{k+1}-p_k}{\Delta t}+K(p_k-\hat p).
$$

The command is speed-limited, then its vector change is capped by acceleration or service braking times the step. Timed yaw rate is zero. Completion requires the plan to have ended, predicted position within the home tolerance and speed below 0.03 m/s.

## Frames and sensing

[Lua actuation](../simulation/scripts/fleet_bridge.lua) rotates world velocity by negative yaw to obtain body components $v_x,v_y$. With $w$ equal to yaw rate times the sum of half-length and half-width, divide each entry below by wheel radius to obtain rad/s.

| Front left | Front right | Rear left | Rear right |
| --- | --- | --- | --- |
| $v_x-v_y-w$ | $v_x+v_y+w$ | $v_x+v_y-w$ | $v_x-v_y+w$ |

[Directional sensing](../adapters/geometry.py) samples the enclosing disc along the travel direction in 0.04 m steps out to 8 m. The simulator adapter also considers aligned proximity detections. Geometry generates synthetic readings. Evaluator truth never corrects L1–L3 navigation.

## Error handling

A timed fault latches across the fleet, freezes phase and reduces commanded speed by the emergency braking limit per step while retaining plans. Resume leaves the fault latched. Inspect `events.jsonl` for localization age, uncertainty, heartbeat or tracking failures. The Lua watchdog separately zeros stale commands.

## Testing and validation

[RunLogger](../tools/run_logger.py) counts collision and violation onsets. Atomic evaluation checks zone ownership. Timed evaluation compares actual position with the plan at the observed pre-step phase. The measures differ.

- Position RMSE uses one error per robot and measurement timestamp against truth at measurement time.
- Concurrent motion counts commands above 0.05 m/s. The accumulated duration requires at least two such robots.
- Throughput equals completed tasks times 3,600 divided by elapsed simulation seconds.
- Nominal acceptance requires all tasks complete, no faults, no geometric or native collisions and no reservation violations.
- Expected-fault acceptance requires a fault and blocked resources with the same collision and violation checks.

See [test commands and recorded results](../REFERENCE.md#testing-and-validation). The sampled model and configured braking limits provide simulation evidence only. They do not establish worst-case latency, physical traction or certified stopping distances.
