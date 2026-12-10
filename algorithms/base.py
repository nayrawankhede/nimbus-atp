from __future__ import annotations

import bisect
import heapq
import itertools
import math
import numbers
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from engine.models import Agent, Ticket


@dataclass
class ParamSpec:
    name: str
    type: str  # "float" or "int"
    default: float
    min: float
    max: float
    help: str = ""


class PluginContractError(Exception):
    pass


class QueueAlgorithm(ABC):
    name: str = ""
    description: str = ""
    params: tuple = ()  # immutable default: a shared mutable list would leak between subclasses

    def __init__(self, sla: dict, **params):
        self.sla = sla
        self.p = self._resolve_params(params)

    @classmethod
    def _resolve_params(cls, given: dict) -> dict:
        """Defaults overlaid with `given`, checked against the declared ParamSpecs.

        Unknown names, non-numbers (bool, str, None), NaN/inf, fractional ints and
        out-of-range values raise PluginContractError instead of silently corrupting
        every later scoring decision.
        """
        specs = {spec.name: spec for spec in cls.params}
        resolved = {name: spec.default for name, spec in specs.items()}
        for name, value in given.items():
            spec = specs.get(name)
            if spec is None:
                known = ", ".join(sorted(specs)) or "none"
                raise PluginContractError(
                    "%s: unknown parameter %r (declared parameters: %s)" % (cls.__name__, name, known))
            if isinstance(value, bool) or not isinstance(value, numbers.Real):
                raise PluginContractError(
                    "%s: parameter %r must be a number, got %r" % (cls.__name__, name, value))
            if not math.isfinite(value):
                raise PluginContractError(
                    "%s: parameter %r must be finite, got %r" % (cls.__name__, name, value))
            if spec.type == "int":
                if value != int(value):
                    raise PluginContractError(
                        "%s: parameter %r must be a whole number, got %r" % (cls.__name__, name, value))
                value = int(value)
            else:
                value = float(value)
            if not spec.min <= value <= spec.max:
                raise PluginContractError(
                    "%s: parameter %r = %r is outside its allowed range [%r, %r]"
                    % (cls.__name__, name, value, spec.min, spec.max))
            resolved[name] = value
        return resolved

    @abstractmethod
    def add_ticket(self, ticket: Ticket, now: float) -> None:
        ...

    @abstractmethod
    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]:
        ...

    @abstractmethod
    def queue_snapshot(self, now: float) -> list:
        ...


class HeapQueueAlgorithm(QueueAlgorithm):
    """Shared heap logic for algorithms whose sort key never changes over time.

    Subclasses implement _key(ticket) returning a tuple that ends in the
    ticket id. Heap items are (key, seq, ticket): `seq` is a unique insertion
    counter, so two items with equal keys never fall through to comparing the
    (unorderable) Ticket objects.

    The heap picks the next ticket. A second list holds the same items in
    sorted order, only so queue_snapshot (called by the engine after every
    event time) is a plain O(n) copy instead of an O(n log n) sort.
    """

    def __init__(self, sla: dict, **params):
        super().__init__(sla, **params)
        self._h = []
        self._seq = itertools.count()
        self._sorted = []  # the heap's items in (key, seq) order, for queue_snapshot

    @abstractmethod
    def _key(self, ticket: Ticket) -> tuple:
        ...

    def add_ticket(self, ticket: Ticket, now: float) -> None:
        item = (self._key(ticket), next(self._seq), ticket)
        heapq.heappush(self._h, item)
        bisect.insort(self._sorted, item)

    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]:
        skipped = []
        found = None
        try:
            while self._h:
                item = heapq.heappop(self._h)
                try:
                    ok = agent.can_handle(item[2].category)
                except BaseException:
                    skipped.append(item)  # never lose a ticket if the check itself fails
                    raise
                if ok:
                    found = item
                    break
                skipped.append(item)
        finally:
            for item in skipped:
                heapq.heappush(self._h, item)
        if found is None:
            return None
        # (key, seq) is unique, so the search never compares Ticket objects
        del self._sorted[bisect.bisect_left(self._sorted, found)]
        return found[2]

    def queue_snapshot(self, now: float) -> list:
        return [item[2] for item in self._sorted]
