"""Atomic route-bundle ownership and token-fenced release; no timed semantics."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass
class Reservation:
    """Record one resource's owner/token and RESERVED, OCCUPIED or BLOCKED state."""

    owner: str
    token: str
    state: str = 'RESERVED'


class ReservationTable:
    """Own atomic resources on the simulation thread; timeout never releases locks.

    resources maps canonical resource IDs to Reservation records. generation
    creates unique tokens within this table, fencing stale or duplicate releases.
    """

    def __init__(self) -> None:
        """Initialize an empty ownership table and token generation counter."""

        self.resources = {}
        self.generation = 0

    def acquire(self, robot: str, resources: Iterable[str]) -> str | None:
        """Acquire the complete resource bundle or leave all ownership unchanged.

        Args:
            robot: Requesting robot ID.
            resources: Reiterable collection of canonical node/edge/zone IDs.

        Returns:
            A new token if every resource is free; None on any conflict.
        """

        # All-or-nothing acquisition prevents partial ownership while waiting.
        if any(resource in self.resources for resource in resources):
            return None

        self.generation += 1
        token = f'{robot}:{self.generation}'

        for resource in resources:
            self.resources[resource] = Reservation(robot, token)

        return token

    def enter(self, robot: str, token: str, resource: str) -> bool:
        """Mark one matching, unblocked resource occupied.

        Args:
            robot: Expected owner ID.
            token: Current bundle generation token.
            resource: Canonical resource to enter.

        Returns:
            False for absent, mismatched or blocked ownership; True on update.
        """

        reservation = self.resources.get(resource)

        if (
            not reservation
            or (reservation.owner, reservation.token) != (robot, token)
            or reservation.state == 'BLOCKED'
        ):
            return False

        reservation.state = 'OCCUPIED'

        return True

    def release(self, robot: str, token: str, clear: bool) -> bool:
        """Release matching ownership only after the fleet confirms clearance.

        Args:
            robot: Expected bundle owner ID.
            token: Current token; stale/duplicate tokens do not free other bundles.
            clear: Confirmed fresh-pose body-clear/home condition from the fleet.

        Returns:
            True when a nonblocked matching bundle is removed; otherwise False.
        """

        # Match both owner and generation token; an old release cannot free a later bundle.
        owned_resources = [resource for resource, reservation in self.resources.items()
                           if (reservation.owner, reservation.token) == (robot, token)]

        if (
            not owned_resources
            or not clear
            or any((self.resources[resource].state == 'BLOCKED' for resource in owned_resources))
        ):
            return False

        for resource in owned_resources:
            del self.resources[resource]

        return True

    def block(self, robot: str) -> None:
        """Latch all resources owned by robot as BLOCKED without releasing them."""

        for reservation in self.resources.values():
            if reservation.owner == robot:
                # Retain ownership after a fault; freeing these locks would invite another robot
                # into the stopped body.
                reservation.state = 'BLOCKED'

    def valid(self, robot: str, token: str) -> bool:
        """Return whether a matching bundle exists and has no blocked resources."""

        owned_reservations = [reservation for reservation in self.resources.values()
                              if (reservation.owner, reservation.token) == (robot, token)]

        return (
            bool(owned_reservations)
            and all((reservation.state != 'BLOCKED' for reservation in owned_reservations))
        )
