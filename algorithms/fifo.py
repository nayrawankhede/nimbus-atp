from __future__ import annotations

import bisect
import itertools
from typing import Optional

from algorithms.base import QueueAlgorithm
from engine.models import Agent, Ticket


class FIFO(QueueAlgorithm):
    name = "FIFO"
    description = "First in, first out: the oldest eligible ticket is served first."

    def __init__(self, sla: dict, **params):
        super().__init__(sla, **params)
        self._q = []  # sorted (arrival_time, ticket_id, seq, ticket)
        self._seq = itertools.count()  # unique, so equal keys never compare Ticket objects

    def add_ticket(self, ticket: Ticket, now: float) -> None:
        bisect.insort(self._q, (ticket.arrival_time, ticket.ticket_id, next(self._seq), ticket))

    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]:
        for i, (_, _, _, t) in enumerate(self._q):
            if agent.can_handle(t.category):
                del self._q[i]
                return t
        return None

    def queue_snapshot(self, now: float) -> list:
        return [t for _, _, _, t in self._q]
