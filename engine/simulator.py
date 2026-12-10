"""Discrete-event simulation engine. Rules: docs/02-nimbusdesk-queue-simulator-design.md, sections 5.3 and 6."""
from __future__ import annotations

import dataclasses
import heapq
from dataclasses import dataclass, field
from time import perf_counter
from typing import Optional

from algorithms.base import PluginContractError, QueueAlgorithm
from engine.event_log import (
    ABSENCE_END,
    ABSENCE_START,
    ARRIVE,
    FINISH,
    QUEUE,
    SHIFT_END,
    SHIFT_START,
    START,
    Event,
    SimResult,
    TicketOutcome,
)
from engine.models import Agent, Dataset, SimSettings, Ticket

# Same-time ordering (assumption A15 / R2): lower runs first.
ORDER = {
    FINISH: 0,
    ABSENCE_END: 1,
    SHIFT_START: 1,
    ABSENCE_START: 2,
    SHIFT_END: 2,
    ARRIVE: 3,
}


@dataclass
class AgentState:
    """Mutable per-agent state during a run."""

    agent: Agent
    view: Agent  # what the algorithm sees (skills widened when routing is off)
    on_shift: bool = False
    absent: bool = False
    ticket: Optional[Ticket] = None
    busy_since: Optional[float] = None
    absent_until: float = float("-inf")
    pending: list = field(default_factory=list)  # FIFO of (duration, detail), held while busy
    leaving: bool = False  # shift ended while busy; goes off shift at the next FINISH

    @property
    def available(self) -> bool:
        return self.on_shift and not self.absent and self.ticket is None


class _Run:
    def __init__(self, dataset: Dataset, algorithm: QueueAlgorithm, settings: SimSettings):
        self.dataset = dataset
        self.algorithm = algorithm
        self.settings = settings
        self.heap = []
        self.seq = 0
        self.events = []
        self.outcomes = {t.ticket_id: TicketOutcome(t) for t in dataset.tickets}
        self.busy = {a.agent_id: [] for a in dataset.agents}
        self.absences = {a.agent_id: [] for a in dataset.agents}
        self.decision_seconds = []
        self.waiting = {}
        self.last_queue = []
        self.last_applied_time = 0.0
        self.states = {}
        for a in dataset.agents:
            view = a if settings.skill_routing else dataclasses.replace(a, skills=frozenset({"*"}))
            self.states[a.agent_id] = AgentState(a, view)
        self.dispatch_order = [self.states[aid] for aid in sorted(self.states)]  # R2: agent_id order
        self.apply = {
            FINISH: self._apply_finish,
            ABSENCE_END: self._apply_absence_end,
            SHIFT_START: self._apply_shift_start,
            ABSENCE_START: self._apply_absence_start,
            SHIFT_END: self._apply_shift_end,
            ARRIVE: self._apply_arrive,
        }

    # -- heap -------------------------------------------------------------
    def push(self, time: float, kind: str, payload) -> None:
        heapq.heappush(self.heap, (time, ORDER[kind], self.seq, kind, payload))
        self.seq += 1

    def seed(self) -> None:
        for t in self.dataset.tickets:
            self.push(t.arrival_time, ARRIVE, t)
        for a in self.dataset.agents:
            self.push(a.shift_start, SHIFT_START, a.agent_id)
            self.push(a.shift_end, SHIFT_END, a.agent_id)
        for ev in self.dataset.events:
            st = self.states.get(ev.agent_id)
            if st is None:
                continue
            # Clip to the shift (R4). A blank end means "rest of the shift".
            start = max(ev.start_time, st.agent.shift_start)
            end = st.agent.shift_end if ev.end_time is None else min(ev.end_time, st.agent.shift_end)
            if start >= end:
                continue
            self.push(start, ABSENCE_START, (ev.agent_id, ev.event_type, end - start))

    # -- event handlers ---------------------------------------------------
    def _apply_arrive(self, now: float, ticket: Ticket) -> None:
        self.waiting[ticket.ticket_id] = ticket
        self.algorithm.add_ticket(ticket, now)
        self.events.append(Event(now, ARRIVE, ticket_id=ticket.ticket_id))

    def _apply_finish(self, now: float, agent_id: str) -> None:
        st = self.states[agent_id]
        ticket = st.ticket
        self.busy[agent_id].append((st.busy_since, now, ticket.ticket_id))
        self.outcomes[ticket.ticket_id].finish_time = now
        st.ticket = None
        st.busy_since = None
        self.events.append(Event(now, FINISH, ticket_id=ticket.ticket_id, agent_id=agent_id))
        if st.leaving or now >= st.agent.shift_end:
            st.pending.clear()
            self._go_off_shift(now, st)
            return
        # Held absences start now, back to back, each with its full length (R3).
        start = now
        for duration, detail in st.pending:
            start = self._begin_absence(start, st, duration, detail)
        st.pending.clear()

    def _apply_shift_start(self, now: float, agent_id: str) -> None:
        self.states[agent_id].on_shift = True
        self.events.append(Event(now, SHIFT_START, agent_id=agent_id))

    def _apply_shift_end(self, now: float, agent_id: str) -> None:
        st = self.states[agent_id]
        if st.ticket is not None:
            st.leaving = True  # finish the current ticket first (R5)
        else:
            self._go_off_shift(now, st)

    def _go_off_shift(self, now: float, st: AgentState) -> None:
        if not st.on_shift:
            return  # already off (e.g. FINISH at exactly shift_end ran first)
        st.on_shift = False
        st.leaving = False
        self.events.append(Event(now, SHIFT_END, agent_id=st.agent.agent_id))

    def _apply_absence_start(self, now: float, payload) -> None:
        agent_id, detail, duration = payload
        st = self.states[agent_id]
        if st.ticket is not None:
            st.pending.append((duration, detail))
        else:
            self._begin_absence(now, st, duration, detail)

    def _begin_absence(self, start: float, st: AgentState, duration: float, detail: str) -> float:
        """Start an absence at `start`, clipped to shift_end. Returns when it ends."""
        end = min(start + duration, st.agent.shift_end)
        if end <= start:
            return start
        agent_id = st.agent.agent_id
        if not st.absent:  # log transitions only; an overlapping absence just extends
            self.events.append(Event(start, ABSENCE_START, agent_id=agent_id, detail=detail))
        st.absent = True
        st.absent_until = max(st.absent_until, end)
        self._record_absence(agent_id, start, end, detail)
        self.push(end, ABSENCE_END, (agent_id, detail))
        return end

    def _record_absence(self, agent_id: str, start: float, end: float, detail: str) -> None:
        """Keep absences as a union of intervals, so R7 never subtracts time twice."""
        spans = self.absences[agent_id]
        if spans and start <= spans[-1][1]:
            s0, e0, d0 = spans[-1]
            spans[-1] = (s0, max(e0, end), d0)
        else:
            spans.append((start, end, detail))

    def _apply_absence_end(self, now: float, payload) -> None:
        agent_id, detail = payload
        st = self.states[agent_id]
        if not st.absent or now < st.absent_until:
            return  # stale: a later absence extended this one
        if now >= st.agent.shift_end:
            return  # still away when the shift ends: the same-time SHIFT_END logs the exit
        st.absent = False
        self.events.append(Event(now, ABSENCE_END, agent_id=agent_id, detail=detail))

    # -- dispatch ---------------------------------------------------------
    def dispatch(self, now: float) -> None:
        for st in self.dispatch_order:
            if not st.available:
                continue
            agent_id = st.agent.agent_id
            t0 = perf_counter()
            t = self.algorithm.next_ticket(st.view, now)
            self.decision_seconds.append(perf_counter() - t0)
            if t is None:
                continue
            if t.ticket_id not in self.waiting or not st.view.can_handle(t.category):
                raise PluginContractError(
                    f"next_ticket returned {t.ticket_id!r} for agent {agent_id!r}, "
                    "which is not a waiting ticket this agent can handle"
                )
            del self.waiting[t.ticket_id]
            st.ticket = t
            st.busy_since = now
            out = self.outcomes[t.ticket_id]
            out.start_time = now
            out.agent_id = agent_id
            self.events.append(Event(now, START, ticket_id=t.ticket_id, agent_id=agent_id))
            self.push(now + t.handle_time, FINISH, agent_id)

    def log_queue(self, now: float) -> None:
        ids = [t.ticket_id for t in self.algorithm.queue_snapshot(now)]
        if ids != self.last_queue:
            self.events.append(Event(now, QUEUE, queue=ids))
            self.last_queue = ids

    # -- main loop --------------------------------------------------------
    def loop(self) -> None:
        while self.heap:
            now = self.heap[0][0]
            while self.heap and self.heap[0][0] == now:
                _, _, _, kind, payload = heapq.heappop(self.heap)
                self.apply[kind](now, payload)
            self.last_applied_time = now
            self.dispatch(now)
            self.log_queue(now)

    def end_time(self) -> float:
        last_shift_end = max((a.shift_end for a in self.dataset.agents), default=0)
        return max(self.last_applied_time, last_shift_end, 0)


def simulate(dataset: Dataset, algorithm: QueueAlgorithm, settings: SimSettings) -> SimResult:
    started = perf_counter()
    run = _Run(dataset, algorithm, settings)
    failed = False
    error = None
    try:
        run.seed()
        run.loop()
    except (Exception, SystemExit) as exc:
        failed = True
        error = f"{type(exc).__name__}: {exc}"
    return SimResult(
        algorithm=algorithm.name,
        dataset=dataset,
        settings=settings,
        events=run.events,
        outcomes=run.outcomes,
        busy=run.busy,
        absences=run.absences,
        end_time=run.end_time(),
        decision_seconds=run.decision_seconds,
        run_seconds=perf_counter() - started,
        failed=failed,
        error=error,
    )
