"""Seeded simulation-time protocol delivery with delay, loss and duplicate packets."""

import heapq
import random

from communication.message import Message
from config.validation import validate_transport_config

# Simulated duplicate copies arrive this many simulation seconds after originals.
DUPLICATE_DELAY_S = 0.1


class Transport:
    """Own a seeded impairment queue on the simulation clock.

    heap entries are (delivery_sim_s, sender_sequence, tie_break_counter, Message).
    Loss is sampled before enqueue; duplicates retain the original sequence and
    creation timestamp. Delivery is ordered by this tuple, not wall-clock time.
    """

    def __init__(self, config, seed):
        """Initialize deterministic packet impairment and delivery state.

        Args:
            config: delay_s plus loss/duplicate probabilities in [0, 1].
            seed: Pseudorandom seed, independent of the wall clock.

        Raises:
            ValueError: For invalid impairment settings.
        """

        validate_transport_config(config)
        self.rng = random.Random(seed)
        self.delay = config.get('delay_s', 0)
        self.loss = config.get('loss', 0)
        self.duplicate = config.get('duplicate', 0)

        self.heap = []
        self.seq = 0
        self.counter = 0

        if self.delay < 0 or not 0 <= self.loss <= 1 or (not 0 <= self.duplicate <= 1):
            raise ValueError('Invalid transport impairment')

    def send(self, kind, robot, now, **payload):
        """Schedule a packet and optional duplicate without delivering it immediately.

        Args:
            kind: Protocol event name.
            robot: Robot ID associated with the event.
            now: Packet creation time in simulation seconds.
            **payload: Event-specific protocol fields; passed through unchanged.

        Loss may discard the packet. Retries and token fencing belong to callers.
        """

        self.seq += 1
        message = Message(kind, robot, self.seq, now, payload)

        if self.rng.random() < self.loss:
            return

        self._enqueue(message, now + self.delay)

        if self.rng.random() < self.duplicate:
            # Reuse the original sequence; receiver logic handles duplicate/stale delivery.
            self._enqueue(message, now + self.delay + DUPLICATE_DELAY_S)

    def _enqueue(self, m, at):
        """Push one packet using a counter to break equal-time/sequence ties.

        Args:
            m: Immutable Message; duplicate copies may share its sequence.
            at: Delivery timestamp in simulation seconds.
        """

        self.counter += 1
        heapq.heappush(self.heap, (at, m.sequence, self.counter, m))

    def receive(self, now):
        """Remove packets whose delivery simulation timestamp has arrived.

        Args:
            now: Current simulation time in seconds.

        Returns:
            Message list ordered by delivery time, sequence and enqueue counter.
        """

        result = []

        while self.heap and self.heap[0][0] <= now + 1e-08:
            result.append(heapq.heappop(self.heap)[3])

        return result
