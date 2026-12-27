"""Mutable robot status records owned by the simulation thread."""

from dataclasses import dataclass


@dataclass
class RobotStatus:
    """Expose task/navigation state without granting reservation ownership.

    Attributes:
        robot_id: Stable scene/API identifier.
        home: Parking node ID used for task return and clearance checks.
        state: Existing agent lifecycle label, independent of receipt status.
        task_id: Active task ID, or None when idle.
        heartbeat_s: Last accepted sender timestamp in simulation seconds.
        safety_stop: Stop/fault reason, or None when unrestricted.
    """

    robot_id: str
    home: str
    state: str = 'IDLE'
    task_id: str | None = None
    heartbeat_s: float = 0.
    safety_stop: str | None = None
