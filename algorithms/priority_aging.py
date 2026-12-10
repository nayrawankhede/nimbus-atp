from __future__ import annotations

from typing import Optional

from algorithms.base import ParamSpec, QueueAlgorithm
from engine.models import URGENCY_RANK, Agent, Ticket


class PriorityAging(QueueAlgorithm):
    name = "Priority with Aging"
    description = "Urgency weight plus waiting time x aging rate; the highest score is served first."
    WEIGHTS = {"Critical": 1000, "High": 300, "Medium": 100, "Low": 0}
    params = [ParamSpec("aging_rate", "float", 2.0, 0.0, 50.0, "points per waiting minute")]

    def __init__(self, sla: dict, **params):
        super().__init__(sla, **params)
        self._q = []

    # Scores are floats, so two scores that are equal on paper can differ by ~1e-13
    # and skip the documented tie-break (urgency rank, arrival, id). Rounding well
    # above that noise and well below any real score gap restores the exact ties.
    SCORE_DECIMALS = 9

    def _key(self, t: Ticket, now: float) -> tuple:
        score = self.WEIGHTS[t.urgency] + (now - t.arrival_time) * self.p["aging_rate"]
        return (-round(score, self.SCORE_DECIMALS), URGENCY_RANK[t.urgency], t.arrival_time, t.ticket_id)

    def add_ticket(self, ticket: Ticket, now: float) -> None:
        self._q.append(ticket)

    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]:
        eligible = [t for t in self._q if agent.can_handle(t.category)]
        best = min(eligible, key=lambda t: self._key(t, now), default=None)
        if best is not None:
            self._q.remove(best)
        return best

    def queue_snapshot(self, now: float) -> list:
        return sorted(self._q, key=lambda t: self._key(t, now))
