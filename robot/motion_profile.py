"""Payload-aware limits. Values are simulation assumptions, not certified brake data."""
import math


def limits(config, payload_kg=0.):
    p = config.get('motion', {})
    mass = p.get('empty_mass_kg', 250.) + payload_kg
    if not math.isfinite(payload_kg) or not 0 <= payload_kg <= p.get('max_payload_kg', 1500.):
        raise ValueError('Payload outside configured capacity')
    grip = p.get('friction_coefficient', .6) * 9.81
    return {
        'mass_kg': mass,
        'speed': min(config['max_speed_mps'],p.get('loaded_max_speed_mps',1.5)) if payload_kg else config['max_speed_mps'],
        'acceleration': min(config['acceleration_mps2'], p.get('drive_force_n', 800.) / mass, grip),
        'brake': min(p.get('service_deceleration_mps2', .6), p.get('brake_force_n', 1200.) / mass, grip),
        'emergency_brake': min(p.get('emergency_deceleration_mps2', 1.), p.get('emergency_brake_force_n', 1800.) / mass, grip),
        'jerk': p.get('max_jerk_mps3', 1.2),
    }


def stopping_distance(speed, brake, reaction, margin):
    return margin + speed * reaction + speed * speed / (2 * brake)


def safe_speed(gap, brake, reaction, margin):
    """Inverse stopping envelope, treating the obstacle as stationary."""
    return max(0., math.sqrt((brake * reaction)**2 + 2 * brake * max(0., gap-margin)) - brake*reaction)
