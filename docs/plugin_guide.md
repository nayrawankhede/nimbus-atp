# Writing a Queue Algorithm Plugin

A plugin is one Python file in `algorithms/` that decides **which waiting ticket a free agent works on next**. The simulator does everything else: arrivals, shifts, breaks, timing and metrics. Your file only has to look after its own waiting queue.

## 1. Five-minute quick start

1. Copy the template:
   ```
   cp algorithms/_template.py algorithms/my_team_algo.py
   ```
   The new name must **not** start with `_`. Files starting with `_` are never loaded (that is why the template itself is hidden).
2. In your copy, rename the class (`MyAlgorithm`) and change `name = "My Algorithm"` to a name no other plugin uses. Write a one-sentence `description`.
3. Use **absolute imports only**:
   ```python
   from algorithms.base import ParamSpec, QueueAlgorithm
   from engine.models import Agent, Ticket
   ```
   Relative imports such as `from .base import QueueAlgorithm` will fail to load.
4. Fill in `add_ticket`, `next_ticket` and `queue_snapshot` (replace each `# TODO` and `raise NotImplementedError`).
5. Run the contract tests:
   ```
   .venv/bin/python -m pytest tests/test_plugin_contract.py
   ```
   These tests run automatically against every plugin in `algorithms/`, yours included. Fix your plugin until they all pass.
6. In the app, press **Reload algorithms**. Your algorithm appears in the picker. If the file has a problem (syntax error, missing method, duplicate name), the app lists the file and the error message instead.

## 2. What your algorithm sees

Times are always **minutes as floats**, counted from the start of the simulation.

### `Ticket` (from `engine.models`, read-only)

| Field | Type | Meaning |
|---|---|---|
| `ticket_id` | str | Unique id. Use it as the last tie-breaker. |
| `arrival_time` | float | Minute the ticket arrived. |
| `urgency` | str | One of `Critical`, `High`, `Medium`, `Low` (in that rank order). |
| `category` | str | One of `how_to`, `account_access`, `performance`, `feature_request`, `bug`, `billing_problem`, `security_concern`, `other`. |
| `handle_time` | float | Minutes the work takes once started. |
| `source` | str | Where the ticket came from (for example `generated`). |
| `description` | str | Free text; may be empty. |

`engine.models.URGENCY_RANK` maps urgency to a number (`Critical` 0 ... `Low` 3), handy for sorting.

### `Agent` (from `engine.models`, read-only)

| Field | Type | Meaning |
|---|---|---|
| `agent_id` | str | Unique id. |
| `name` | str | Display name. |
| `skills` | frozenset | Categories the agent can handle; `"*"` means all. |
| `shift_start`, `shift_end` | float | Shift window in minutes. |

Use **`agent.can_handle(category)`** rather than reading `skills` yourself. When skill routing is switched off in the app, the engine hands you an agent that can handle everything, so `can_handle` always gives the right answer.

## 3. The four methods and their contract

```python
class MyAlgorithm(QueueAlgorithm):
    name = "My Algorithm"
    description = "..."

    def __init__(self, sla: dict, **params): ...
    def add_ticket(self, ticket: Ticket, now: float) -> None: ...
    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]: ...
    def queue_snapshot(self, now: float) -> list: ...
```

| Method | Called when | Must |
|---|---|---|
| `__init__(sla, **params)` | Once, before the run starts. | Call `super().__init__(sla, **params)` first, then create your empty queue. |
| `add_ticket(ticket, now)` | A ticket arrives. | Store it. Return nothing. |
| `next_ticket(agent, now)` | An agent is free. | Return one waiting ticket that `agent.can_handle(t.category)`, **and remove it from your queue**. Return `None` if none fits (leave the queue unchanged). |
| `queue_snapshot(now)` | The engine logs or shows the queue. | Return a list of every waiting ticket, best first. Do not change the queue. |

Rules every plugin must follow (the contract tests check each one):

- **Eligible only.** Never return a ticket the agent cannot handle.
- **Remove what you return.** The same ticket must never be returned twice.
- **`None` when empty**, and `None` when nothing in the queue suits this agent (the ticket stays in the queue for someone else).
- **Snapshot = contents.** `queue_snapshot` holds exactly the tickets still waiting.
- **Deterministic.** Same input, same output. Break ties by `arrival_time`, then `ticket_id`. Do not use `random` or the clock; if you really need randomness use `numpy.random.default_rng(seed)` with a fixed seed.
- **Metadata.** `name` and `description` are non-empty strings; every `params` entry is a `ParamSpec` with `min <= default <= max`.
- **Serve everything given enough agents.** With plenty of capacity, every ticket gets finished.

The contract suite is `tests/test_plugin_contract.py`; its test names match the rules above, so a failing test tells you which rule you broke.

## 4. What the engine enforces (R8)

The engine checks every ticket you return from `next_ticket`. If it is **not a waiting ticket** (unknown, already served, or returned twice) or the **agent cannot handle its category**, the run **fails**: it stops, is marked failed, and the app shows the error, for example:

```
PluginContractError: next_ticket returned 'T17' for agent 'A2', which is not a waiting ticket this agent can handle
```

Any exception raised inside your methods also fails the run, with its type and message shown. A failed run never crashes the app, but it cannot be scored, so test with the contract suite first.

## 5. Tunable parameters (`params`)

Declare parameters as a class attribute and each becomes a number input in the app:

```python
params = [
    ParamSpec("aging_rate", "float", 2.0, 0.0, 50.0, "points per waiting minute"),
    ParamSpec("lookahead", "int", 5, 1, 20, "tickets to compare"),
]
```

`ParamSpec(name, type, default, min, max, help)`: `type` is `"float"` or `"int"`; keep `min <= default <= max`; `help` is shown next to the input.

The base class validates what it is given: an unknown parameter name, a non-number (including `None`, a string or a bool), NaN/inf, a fractional `int`, or a value outside `[min, max]` raises `PluginContractError` when the algorithm is constructed, instead of being accepted silently.

Read the chosen values from `self.p`, which the base class fills with the defaults and then any values the user picked:

```python
weight = self.p["aging_rate"]
```

## 6. Using `self.sla`

`self.sla` is a dict of urgency to the minutes allowed from arrival to pickup. The defaults are Critical 15, High 60, Medium 240, Low 480, but the user can change them in the app, so always read `self.sla` instead of hard-coding numbers. For example, a ticket's deadline and remaining slack are:

```python
deadline = ticket.arrival_time + self.sla[ticket.urgency]
slack = deadline - now   # negative means it has already breached
```

## 7. Shortcut for algorithms with a fixed sort key: `HeapQueueAlgorithm`

If a ticket's priority **never changes while it waits** (for example "urgency, then arrival"), subclass `HeapQueueAlgorithm` from `algorithms.base` and write only one method, `_key(ticket)`, returning a tuple that **ends in `ticket.ticket_id`**:

```python
from algorithms.base import HeapQueueAlgorithm
from engine.models import URGENCY_RANK, Ticket


class UrgencyThenShortest(HeapQueueAlgorithm):
    name = "Urgency then Shortest"
    description = "Most urgent first; among equals, the quickest job first."

    def _key(self, ticket: Ticket) -> tuple:
        return (URGENCY_RANK[ticket.urgency], ticket.handle_time, ticket.arrival_time, ticket.ticket_id)
```

`HeapQueueAlgorithm` already implements `add_ticket`, `next_ticket` (with the `can_handle` filter and removal) and `queue_snapshot`. Its `queue_snapshot` is a cheap copy of an ordered list it keeps up to date, which matters on busy days because the engine calls it after every event. If your priority depends on `now` (aging, slack to deadline), use plain `QueueAlgorithm` instead, like the worked example below.

## 8. Document your algorithm

Copy `docs/algorithms/_flowchart_template.md` to `docs/algorithms/<your_name>.md` and fill in its sections: Idea, Pseudocode, Flowchart (a Mermaid `flowchart TD` block), Complexity, Strengths and Weaknesses. `docs/algorithms/priority_aging.md` is a complete example.

## 9. Worked example: `algorithms/priority_aging.py`

Priority with Aging serves urgent tickets first but lets waiting tickets slowly gain importance, so a Low ticket cannot starve forever. Its score is `weight[urgency] + waiting minutes x aging_rate`.

```python
from __future__ import annotations

from typing import Optional

from algorithms.base import ParamSpec, QueueAlgorithm
from engine.models import URGENCY_RANK, Agent, Ticket
```
`from __future__ import annotations` keeps the file working on Python 3.9. All imports are absolute.

```python
class PriorityAging(QueueAlgorithm):
    name = "Priority with Aging"
    description = "Urgency weight plus waiting time x aging rate; the highest score is served first."
    WEIGHTS = {"Critical": 1000, "High": 300, "Medium": 100, "Low": 0}
    params = [ParamSpec("aging_rate", "float", 2.0, 0.0, 50.0, "points per waiting minute")]
```
`name` and `description` appear in the app. `aging_rate` becomes a number input from 0 to 50, default 2.

```python
    def __init__(self, sla: dict, **params):
        super().__init__(sla, **params)
        self._q = []
```
`super().__init__` sets `self.sla` and `self.p`; then the queue starts as an empty list.

```python
    def _key(self, t: Ticket, now: float) -> tuple:
        score = self.WEIGHTS[t.urgency] + (now - t.arrival_time) * self.p["aging_rate"]
        return (-score, URGENCY_RANK[t.urgency], t.arrival_time, t.ticket_id)
```
A helper that turns a ticket into a sort key: **smaller is better**. The score is negated so the highest score sorts first; ties fall back to urgency rank, then `arrival_time`, then `ticket_id`, so the order is always deterministic. The score depends on `now`, which is why this algorithm cannot use `HeapQueueAlgorithm`.

```python
    def add_ticket(self, ticket: Ticket, now: float) -> None:
        self._q.append(ticket)
```
Arrivals are simply stored; all the work happens when an agent asks.

```python
    def next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]:
        eligible = [t for t in self._q if agent.can_handle(t.category)]
        best = min(eligible, key=lambda t: self._key(t, now), default=None)
        if best is not None:
            self._q.remove(best)
        return best
```
The three contract rules in five lines: filter with `agent.can_handle`, pick the best key (`default=None` so an empty list returns `None` instead of raising), and remove the chosen ticket before returning it.

```python
    def queue_snapshot(self, now: float) -> list:
        return sorted(self._q, key=lambda t: self._key(t, now))
```
Every waiting ticket in serving order, using the same key. `sorted` makes a new list, so the queue itself is not changed.

Its write-up, with pseudocode and flowchart, is in `docs/algorithms/priority_aging.md`.

## 10. Troubleshooting

| Symptom | Likely cause |
|---|---|
| Algorithm not in the picker | File name starts with `_`, or you did not press **Reload algorithms**. |
| "missing abstract methods" | One of `add_ticket`, `next_ticket`, `queue_snapshot` is missing or misspelled. |
| "class has no 'name'" | Set `name = "..."` on the class. |
| "duplicate algorithm name" | Another plugin already uses that `name`; pick a different one. |
| `ImportError` / `ModuleNotFoundError` on load | A relative import; switch to `from algorithms.base import ...`. |
| Run fails with `PluginContractError` | `next_ticket` returned a ticket the agent cannot handle, or one it already returned (forgot to remove it). |
