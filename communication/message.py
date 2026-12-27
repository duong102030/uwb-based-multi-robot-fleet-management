"""Immutable messages for the seeded simulation-time transport protocol."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Message:
    """Carry one packet; duplicates retain sequence and sender simulation timestamp.

    Attributes:
        type: Existing protocol event name, such as HEARTBEAT or RELEASE.
        robot_id: Sender/recipient robot identifier according to the event type.
        sequence: Nonnegative sender sequence; delivery order is owned by Transport.
        timestamp_sim_s: Packet creation time in simulation seconds.
        payload: Event-specific fields; token/request IDs fence stale messages.
    """

    type: str
    robot_id: str
    sequence: int
    timestamp_sim_s: float
    payload: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Reject negative sequence/time under the existing message contract.

        Raises:
            ValueError: If either protocol counter or creation time is negative.
        """

        if self.sequence < 0 or self.timestamp_sim_s < 0:
            raise ValueError('Invalid sequence/time')
