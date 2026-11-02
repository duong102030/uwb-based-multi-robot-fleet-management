"""Payload-aware limits. Values are simulation assumptions, not certified brake data."""

import math

from config.validation import require_number, validate_motion_config

GRAVITY_MPS2 = 9.81


def limits(config: dict, payload_kg: float = 0.) -> dict:
    """Calculate payload-aware kinematic limits from the configured force model.

    Args:
        config: Complete effective SI robot configuration, including motion.
        payload_kg: Finite load mass in [0, max_payload_kg].

    Returns:
        mass_kg plus speed (m/s), acceleration/brake/emergency_brake (m/s²) and
        jerk (m/s³). Force/mass and friction caps are simulation assumptions.

    Raises:
        ValueError: If required values or payload are invalid.
    """

    validate_motion_config(config)
    require_number(payload_kg, "payload_kg")
    motion = config["motion"]

    if payload_kg > motion["max_payload_kg"]:
        raise ValueError("Payload outside configured capacity")

    # Payload changes force-to-acceleration limits; friction imposes an additional acceleration cap.
    mass_kg = motion["empty_mass_kg"] + payload_kg
    traction_mps2 = motion["friction_coefficient"] * GRAVITY_MPS2

    return {
        "mass_kg": mass_kg,
        "speed": (
            min(config['max_speed_mps'], motion['loaded_max_speed_mps'])
            if payload_kg
            else config['max_speed_mps']
        ),
        "acceleration": min(config["acceleration_mps2"], motion["drive_force_n"] / mass_kg, traction_mps2),
        "brake": min(motion["service_deceleration_mps2"], motion["brake_force_n"] / mass_kg, traction_mps2),
        "emergency_brake": min(
            motion['emergency_deceleration_mps2'],
            motion['emergency_brake_force_n'] / mass_kg,
            traction_mps2,
        ),
        "jerk": motion["max_jerk_mps3"],
    }


def stopping_distance(speed: float, brake: float, reaction: float, margin: float) -> float:
    """Evaluate stationary-obstacle stopping clearance.

    Args:
        speed: Nonnegative robot speed in m/s.
        brake: Positive deceleration magnitude in m/s².
        reaction: Nonnegative reaction time in seconds.
        margin: Nonnegative fixed clearance in meters.

    Returns:
        margin + speed * reaction + speed² / (2 * brake), in meters.

    Raises:
        ValueError: For nonfinite, negative or zero-divisor inputs.
    """

    require_number(speed, "speed")
    require_number(brake, "brake", positive=True)
    require_number(reaction, "reaction")
    require_number(margin, "margin")
    return margin + speed * reaction + speed * speed / (2 * brake)


def safe_speed(gap: float, brake: float, reaction: float, margin: float) -> float:
    """Invert the stationary-obstacle stopping envelope.

    Args:
        gap: Finite available clearance in meters; negative gaps yield zero speed.
        brake: Positive deceleration magnitude in m/s².
        reaction: Nonnegative reaction time in seconds.
        margin: Nonnegative clearance reserve in meters.

    Returns:
        Maximum nonnegative speed in m/s under the same stopping formula.

    Raises:
        ValueError: For nonfinite or invalid braking/reaction/margin inputs.
    """

    require_number(gap, "gap", -math.inf)
    require_number(brake, "brake", positive=True)
    require_number(reaction, "reaction")
    require_number(margin, "margin")
    return max(
        0.0,
        math.sqrt((brake * reaction) ** 2 + 2 * brake * max(0.0, gap - margin)) - brake * reaction,
    )
