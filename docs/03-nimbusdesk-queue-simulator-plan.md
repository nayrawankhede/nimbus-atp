# NimbusDesk Queue Simulator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Streamlit test bench that generates or imports NimbusDesk ticket data in Excel, simulates pluggable queue algorithms with an animated queue and agent view, scores them, compares them, and finds the minimum team size.

**Architecture:** A pure-Python discrete-event engine (`engine/`) asks a pluggable `QueueAlgorithm` (`algorithms/`) which ticket each free agent takes next, and writes an event log. The event log feeds both the metrics and scoring (`metrics/`) and an HTML5/JS player embedded in Streamlit (`ui/`). Data comes from a seeded generator, a Kaggle day importer, or an Excel workbook (`data/`).

**Tech Stack:** Python 3.9+, streamlit, pandas, openpyxl, numpy, plotly, pytest; vanilla JavaScript (no libraries, no CDN) for the player.

**Spec:** `docs/superpowers/specs/2026-12-05-nimbusdesk-queue-simulator-design.md`. Rule numbers R1–R27 refer to section 6 of the spec.

## Global Constraints

- Python **3.9+** compatible: put `from __future__ import annotations` at the top of every module; use `Optional[X]` inside runtime-evaluated contexts; no `match` statements.
- Avoid Python 3.10+ APIs: no `X | Y` type unions in runtime contexts, no `bisect` `key=`, no `zip(strict=)`, no `itertools.pairwise`, no `dataclass(slots=..., kw_only=...)`. Mutable dataclass defaults use `field(default_factory=...)`.
- All commands run from the project root `"/Users/nayan/PROJECT ATP FINAL"`. They call the venv explicitly: `.venv/bin/python -m pytest …` and `.venv/bin/python …`. macOS has no bare `python`.
- Algorithm files (built-in and plugin) use **absolute imports only** (`from algorithms.base import …`, `from engine.models import …`).
- Every `max()` or `min()` over agents or tickets passes `default=`, so empty datasets never raise.
- Run: `pip install -r requirements.txt` then `streamlit run app.py`. The app must work offline (R22): no CDN, no network calls.
- Determinism: the same dataset, algorithm, parameters and settings give the same result. All randomness goes through `numpy.random.default_rng(seed)`.
- Time unit is **minutes as float**, rounded to 0.1 on generation or import (R1).
- Urgencies, in rank order: `Critical`, `High`, `Medium`, `Low`.
- Categories (exactly these 8): `how_to`, `account_access`, `performance`, `feature_request`, `bug`, `billing_problem`, `security_concern`, `other`.
- Default SLA (arrival to pickup, minutes): Critical 15, High 60, Medium 240, Low 480.
- Default Fitness weights: critical_response 0.30, sla_compliance 0.25, starvation 0.15, fairness 0.10, throughput 0.10, utilisation 0.10.
- Staffing target: every Critical picked up within the Critical SLA, and at most 5% of all tickets breaching.
- `data/raw/kaggle_it_support_tickets/synthetic_it_support_tickets.csv` is never modified, and is git-ignored (34 MB). Credit: "Synthetic IT Support Tickets" by Muhammad Ahsan, Kaggle, CC BY 4.0.
- Plugin files starting with `_` are not loaded.
- Commit after every task. Commits are authored as `nayan` (repo git config) with **no** `Co-Authored-By` or other AI attribution lines.

## Review Focus

1. **Excel times as real Excel time cells:** a hand-edited workbook where a time cell is a `datetime.time`, a `datetime.datetime`, or text `"09:30"` must load as minutes, not error. Test added in Task 8.
2. **A ticket arriving after every shift has ended:** it must stay unserved, get a censored wait, and the simulation must terminate (no infinite loop). Test added in Task 5.
3. **Empty or near-empty dataset** (0 tickets, or tickets but 0 agents): metrics, scoring, payload and sweep must not divide by zero. Tests added in Tasks 10, 11 and 12.
4. **A plugin file that imports `QueueAlgorithm`, or another plugin's class:** discovery must register only classes defined in that file, never the base class, and must report two plugins with the same `name`. Test added in Task 3.
5. **A staffing sweep on a workbook with no agents or no breaks:** the coverage window falls back to `0 … max(arrival) + 480`, breaks per agent fall back to 0, and the sweep still runs. Test added in Task 12.

---

## File Map

| File | Responsibility |
|---|---|
| `requirements.txt`, `pytest.ini`, `.gitignore` | Dependencies, test config, ignored files |
| `engine/models.py` | Constants and the `Ticket`, `Agent`, `AgentEvent`, `Dataset`, `SimSettings` dataclasses |
| `engine/event_log.py` | `Event`, `TicketOutcome`, `SimResult` dataclasses |
| `engine/simulator.py` | `simulate()`: the discrete-event loop |
| `algorithms/base.py` | `ParamSpec`, `QueueAlgorithm` abstract base class, `PluginContractError` |
| `algorithms/registry.py` | `discover_algorithms()`: plugin discovery |
| `algorithms/fifo.py`, `strict_priority.py`, `priority_aging.py`, `sla_edf.py`, `shortest_job_first.py` | The five built-in algorithms |
| `algorithms/_template.py` | Copy-and-edit template for the team's algorithms |
| `data/generator.py` | `GenParams`, `generate()`, roster and break helpers, `PRESETS` |
| `data/kaggle_import.py` | Kaggle CSV loading, day listing, `import_day()` |
| `data/excel_io.py` | `save_workbook()`, `load_workbook()`, `parse_time()`, `ValidationReport` |
| `data/samples/*.xlsx` | Committed demo workbooks |
| `metrics/metrics.py` | `Metrics` dataclass, `compute_metrics()`, `jain_index()` |
| `metrics/scoring.py` | `subscores()`, `fitness_score()`, `grade()` |
| `metrics/staffing.py` | `meets_target()`, `sweep()`, `erlang_c_agents()` |
| `ui/queue_view.py`, `ui/components/queue_view/player.html` | Payload builder and HTML5 player |
| `ui/dashboard.py` | Plotly figure builders |
| `app.py` | Streamlit app (tabs: Data, Simulate, Compare, Staffing) |
| `docs/…` | Assumptions, flowcharts, plugin guide, AI usage log |
| `tests/…` | pytest suites; `tests/conftest.py` holds shared builders |

---

### Task 1: Documentation first (git init + docs-only commit)

R24: the first commit contains only `docs/`, before any code exists.

**Files:**
- Create: `.gitignore`, `docs/assumptions.md`, `docs/flowcharts/event_loop.md`, `docs/algorithms/fifo.md`, `docs/algorithms/strict_priority.md`, `docs/algorithms/priority_aging.md`, `docs/algorithms/sla_edf.md`, `docs/algorithms/shortest_job_first.md`, `docs/algorithms/_flowchart_template.md`, `docs/ai_usage.md`

**Interfaces:**
- Produces: the documented rules every later task implements (the same content as spec §5.3 and R1–R27).

- [ ] **Step 1: `git init` and write `.gitignore`**

```
.venv/
__pycache__/
*.pyc
.pytest_cache/
data/raw/**/*.csv
.streamlit/secrets.toml
.DS_Store
*.zip
.superpowers/
```

- [ ] **Step 2: Write `docs/assumptions.md`.** A numbered list, A1–A16, in plain language. It must cover: 4 urgencies; the 8 categories; minutes as float; handle time known and exact (SJF sees it, R9); one agent and one ticket at a time; no preemption, delayed breaks keep their length (R3); log-off semantics (R4); end of run, stated as: "the run's end time is the later of the last event and the last shift end, so every algorithm is measured over the same window" (this refines spec R5); fixed roster; tickets never cancelled or merged; unfinished tickets censored (R6); utilisation definition (R7); default SLAs; skill routing on by default; same-time event order (R2); Kaggle handle times synthesised per category, and the Kaggle day staffed round the clock (R14).

- [ ] **Step 3: Write `docs/flowcharts/event_loop.md`.** A Mermaid `flowchart TD` of the engine loop, plus this pseudocode:

```
push all arrivals, shift starts/ends and agent events onto a heap keyed (time, order, seq)
   order: FINISH 0 · ABSENCE_END / SHIFT_START 1 · ABSENCE_START / SHIFT_END 2 · ARRIVE 3
while heap not empty:
    now = earliest time
    apply every event at `now` in heap order
        FINISH: agent free; if a break/log-off was pending, start it now with its full length (R3)
        ARRIVE: algorithm.add_ticket(ticket, now)
    for each free agent (on shift, not absent, not busy) in agent_id order:
        t = algorithm.next_ticket(agent, now)
        if t is None: continue
        if t is not waiting or agent cannot handle t.category: fail the run (PluginContractError)
        start t; push FINISH at now + t.handle_time
    if the queue order changed: log a QUEUE event
end_time = later of the last event and the last shift end
```

- [ ] **Step 4: Write one file per built-in algorithm in `docs/algorithms/`.** Each has the sections `## Idea`, `## Pseudocode`, `## Flowchart` (Mermaid), `## Complexity`, `## Strengths`, `## Weaknesses`. Every built-in skips to the first ticket the agent can handle in its own order. The ordering rules:
  - **FIFO:** `(arrival_time, ticket_id)`.
  - **Strict Priority:** `(urgency rank, arrival_time, ticket_id)`, using a heap.
  - **Priority with Aging:** score = weight (Critical 1000 / High 300 / Medium 100 / Low 0) + waiting minutes × aging_rate (default 2.0). The highest score wins; ties go to urgency rank, then arrival, then id.
  - **SLA / EDF:** deadline = arrival + SLA[urgency]. The earliest deadline wins; ties go to urgency rank, then arrival, then id.
  - **Shortest Job First:** `(handle_time, arrival_time, ticket_id)`.

  These refine spec §5.3's tie rule: Aging and EDF break ties on urgency rank before arrival. `_flowchart_template.md` has the same headings, with `TODO` under each, for the team's own algorithms.

- [ ] **Step 5: Write `docs/ai_usage.md`.** A table with columns Date, Task, What Claude did, What the team did. Add the first row: "2026-12-05 | Requirements and design | Claude drafted user_req.md, the design spec and all flowcharts and pseudocode in docs/ | Team set the requirements, made the decisions and reviewed them".

- [ ] **Step 6: Commit only docs**

```bash
git add docs/
git commit -m "docs: assumptions, event-loop and algorithm flowcharts before any code"
```

Expected: `git show --stat HEAD` lists only `docs/…` files (including the existing spec and plan). `.gitignore` is committed in Task 2.

---

### Task 2: Project setup, models, algorithm base and the five built-ins

**Files:**
- Create: `requirements.txt`, `pytest.ini`, `engine/__init__.py`, `engine/models.py`, `algorithms/__init__.py`, `algorithms/base.py`, `algorithms/fifo.py`, `algorithms/strict_priority.py`, `algorithms/priority_aging.py`, `algorithms/sla_edf.py`, `algorithms/shortest_job_first.py`, `tests/__init__.py`, `tests/conftest.py`
- Test: `tests/test_models.py`, `tests/test_algorithms.py`

**Interfaces:**
- Produces (`engine/models.py`):
  - `URGENCIES: tuple[str, ...] = ("Critical", "High", "Medium", "Low")`, `URGENCY_RANK: dict[str, int]` (Critical 0 … Low 3)
  - `CATEGORIES: tuple[str, ...]` (the 8, in Global Constraints order)
  - `DEFAULT_SLA: dict[str, float] = {"Critical": 15, "High": 60, "Medium": 240, "Low": 480}`
  - `@dataclass(frozen=True) Ticket(ticket_id: str, arrival_time: float, urgency: str, category: str, handle_time: float, source: str = "generated", description: str = "")`
  - `@dataclass(frozen=True) Agent(agent_id: str, name: str, skills: frozenset, shift_start: float, shift_end: float)` with `can_handle(category: str) -> bool` (True if `"*"` is in skills or the category is)
  - `@dataclass(frozen=True) AgentEvent(agent_id: str, event_type: str, start_time: float, end_time: Optional[float])`, where `event_type` is `"break"` or `"logoff"`
  - `@dataclass Dataset(tickets: list, agents: list, events: list, config: dict)`
  - `@dataclass SimSettings(skill_routing: bool = True, sla: dict = field(default_factory=lambda: dict(DEFAULT_SLA)))`
- Produces (`algorithms/base.py`):
  - `@dataclass ParamSpec(name: str, type: str, default: float, min: float, max: float, help: str = "")`, where `type` is `"float"` or `"int"`
  - `class PluginContractError(Exception)`
  - `class QueueAlgorithm(ABC)` with class attributes `name: str`, `description: str`, `params: list = []`, plus:
    - `__init__(self, sla: dict, **params)`: stores `self.sla` and `self.p` (the `params` defaults overridden by kwargs)
    - abstract `add_ticket(self, ticket: Ticket, now: float) -> None`
    - abstract `next_ticket(self, agent: Agent, now: float) -> Optional[Ticket]`: returns an eligible ticket (`agent.can_handle(t.category)`) and **removes it** from its own structure, or returns `None`
    - abstract `queue_snapshot(self, now: float) -> list`: tickets in the order this algorithm would serve them, ignoring skills
  - Built-in class names and `name` values: `FIFO` ("FIFO"), `StrictPriority` ("Strict Priority"), `PriorityAging` ("Priority with Aging"), `SlaEdf` ("SLA / Earliest Deadline First"), `ShortestJobFirst` ("Shortest Job First")
- Produces (`tests/conftest.py`): `make_ticket(tid, arrival=0.0, urgency="Low", category="how_to", handle=10.0) -> Ticket`, `make_agent(aid="A1", skills=("*",), start=0.0, end=480.0) -> Agent`

- [ ] **Step 1: Write `requirements.txt` and `pytest.ini`, create `.venv`, install**

```
streamlit>=1.32,<2
pandas>=2.0,<3
openpyxl>=3.1,<4
numpy>=1.24,<3
plotly>=5.18,<7
pytest>=8,<9
```

`pytest.ini`: `[pytest]`, `testpaths = tests`, `pythonpath = .`
Run: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
Expected: it installs without errors.

- [ ] **Step 2: Write the failing tests** in `tests/test_models.py` and `tests/test_algorithms.py`

```python
# tests/test_models.py
from engine.models import Agent, CATEGORIES, DEFAULT_SLA, URGENCY_RANK
def test_constants():
    assert len(CATEGORIES) == 8 and "security_concern" in CATEGORIES
    assert DEFAULT_SLA == {"Critical": 15, "High": 60, "Medium": 240, "Low": 480}
    assert URGENCY_RANK["Critical"] < URGENCY_RANK["Low"]
def test_agent_can_handle():
    assert Agent("A", "A", frozenset({"*"}), 0, 480).can_handle("bug")
    a = Agent("B", "B", frozenset({"bug"}), 0, 480)
    assert a.can_handle("bug") and not a.can_handle("how_to")
```

```python
# tests/test_algorithms.py
import pytest
from engine.models import DEFAULT_SLA
from algorithms.fifo import FIFO
from algorithms.strict_priority import StrictPriority
from algorithms.priority_aging import PriorityAging
from algorithms.sla_edf import SlaEdf
from algorithms.shortest_job_first import ShortestJobFirst
from tests.conftest import make_ticket, make_agent

def load(algo, tickets, now=0.0):
    for t in tickets: algo.add_ticket(t, now)
    return algo

def test_fifo_order_and_removal():
    a = load(FIFO(DEFAULT_SLA), [make_ticket("T2", 5), make_ticket("T1", 1)])
    assert a.next_ticket(make_agent(), 10).ticket_id == "T1"
    assert a.next_ticket(make_agent(), 10).ticket_id == "T2"
    assert a.next_ticket(make_agent(), 10) is None

def test_strict_priority_urgency_then_arrival():
    a = load(StrictPriority(DEFAULT_SLA), [make_ticket("L", 0, "Low"), make_ticket("C2", 9, "Critical"), make_ticket("C1", 3, "Critical")])
    assert [a.next_ticket(make_agent(), 10).ticket_id for _ in range(3)] == ["C1", "C2", "L"]

def test_aging_low_overtakes_high_after_long_wait():
    # weights: High 300, Low 0; rate 2/min. At now=200: Low(arr 0) = 400, High(arr 190) = 320
    a = load(PriorityAging(DEFAULT_SLA), [make_ticket("L", 0, "Low"), make_ticket("H", 190, "High")])
    assert a.next_ticket(make_agent(), 200).ticket_id == "L"

def test_aging_param_override():
    a = PriorityAging(DEFAULT_SLA, aging_rate=0.0)
    load(a, [make_ticket("L", 0, "Low"), make_ticket("H", 190, "High")])
    assert a.next_ticket(make_agent(), 200).ticket_id == "H"

def test_edf_nearest_deadline():
    # deadlines: Low arr 0 -> 480 ; Medium arr 100 -> 340 ; High arr 300 -> 360
    a = load(SlaEdf(DEFAULT_SLA), [make_ticket("L", 0, "Low"), make_ticket("M", 100, "Medium"), make_ticket("H", 300, "High")])
    assert [a.next_ticket(make_agent(), 300).ticket_id for _ in range(3)] == ["M", "H", "L"]

def test_sjf_shortest_then_arrival():
    a = load(ShortestJobFirst(DEFAULT_SLA), [make_ticket("A", 0, handle=30), make_ticket("B", 5, handle=5), make_ticket("C", 1, handle=5)])
    assert [a.next_ticket(make_agent(), 10).ticket_id for _ in range(3)] == ["C", "B", "A"]

@pytest.mark.parametrize("cls", [FIFO, StrictPriority, PriorityAging, SlaEdf, ShortestJobFirst])
def test_skips_ineligible_and_keeps_it(cls):
    a = load(cls(DEFAULT_SLA), [make_ticket("S", 0, "Critical", "security_concern", 1), make_ticket("B", 50, "Low", "bug", 99)])
    billing_only = make_agent(skills=("bug",))
    assert a.next_ticket(billing_only, 60).ticket_id == "B"
    assert a.next_ticket(billing_only, 60) is None
    assert [t.ticket_id for t in a.queue_snapshot(60)] == ["S"]
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `.venv/bin/python -m pytest tests/test_models.py tests/test_algorithms.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 4: Implement models, base and the five algorithms.** Ordering rules (final tie-breakers are always `arrival_time` then `ticket_id`):
  - **FIFO:** a list of `(arrival_time, ticket_id, ticket)` tuples kept sorted with `bisect.insort(self._q, (t.arrival_time, t.ticket_id, t))` (no `key=`; ids are unique, so the Ticket itself is never compared). `next_ticket` takes the first eligible ticket.
  - **StrictPriority:** a `heapq` of `(URGENCY_RANK, arrival_time, ticket_id, ticket)`. `next_ticket` pops until it finds an eligible ticket and pushes the skipped ones back.
  - **PriorityAging:** class constant `WEIGHTS = {"Critical": 1000, "High": 300, "Medium": 100, "Low": 0}`; `params = [ParamSpec("aging_rate", "float", 2.0, 0.0, 50.0, "points per waiting minute")]`. Score = `WEIGHTS[u] + (now - arrival) * aging_rate`. Picks the highest score among eligible tickets; ties go to the lower `URGENCY_RANK`, then arrival, then id.
  - **SlaEdf:** deadline = `arrival_time + self.sla[urgency]`. Picks the lowest deadline; ties go to `URGENCY_RANK`, then arrival, then id.
  - **ShortestJobFirst:** lowest `handle_time`, then arrival, then id.
  - `queue_snapshot(now)` returns all held tickets in that same order (computed at `now` for Aging).

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_models.py tests/test_algorithms.py -v`
Expected: all PASS.

- [ ] **Step 6: Commit** — `git add .gitignore user_req.md "atp-problem-requirements.docx" requirements.txt pytest.ini engine algorithms tests && git commit -m "feat: models, QueueAlgorithm base and five built-in algorithms"`

---

### Task 3: Plugin discovery

**Files:**
- Create: `algorithms/registry.py`
- Test: `tests/test_registry.py`

**Interfaces:**
- Consumes: `QueueAlgorithm` (Task 2).
- Produces: `@dataclass PluginError(file: str, message: str)`; `discover_algorithms(folder: Path = Path("algorithms")) -> tuple[dict, list]`, which returns (`{algo.name: cls}` sorted by name, `[PluginError]`).

- [ ] **Step 1: Write the failing tests** (they write plugin files into `tmp_path`)

```python
# tests/test_registry.py
from pathlib import Path
from algorithms.registry import discover_algorithms

GOOD = '''
from algorithms.base import QueueAlgorithm
from algorithms.fifo import FIFO          # imported class: must NOT be registered from this file
class Mine(QueueAlgorithm):
    name = "Mine"; description = "d"
    def add_ticket(self, t, now): pass
    def next_ticket(self, a, now): return None
    def queue_snapshot(self, now): return []
'''
def test_builtins_discovered():
    algos, errors = discover_algorithms(Path("algorithms"))
    assert {"FIFO", "Strict Priority", "Priority with Aging", "SLA / Earliest Deadline First", "Shortest Job First"} <= set(algos)
    assert errors == []
def test_only_classes_defined_in_file(tmp_path):
    (tmp_path / "mine.py").write_text(GOOD)
    algos, errors = discover_algorithms(tmp_path)
    assert list(algos) == ["Mine"] and errors == []
def test_underscore_files_skipped(tmp_path):
    (tmp_path / "_template.py").write_text(GOOD)
    assert discover_algorithms(tmp_path) == ({}, [])
def test_syntax_error_reported_not_raised(tmp_path):
    (tmp_path / "broken.py").write_text("def oops(:\n")
    algos, errors = discover_algorithms(tmp_path)
    assert algos == {} and errors[0].file == "broken.py"
def test_missing_method_reported(tmp_path):
    (tmp_path / "half.py").write_text("from algorithms.base import QueueAlgorithm\nclass Half(QueueAlgorithm):\n    name='Half'; description='x'\n")
    algos, errors = discover_algorithms(tmp_path)
    assert "Half" not in algos and "abstract" in errors[0].message.lower()
def test_duplicate_names_reported(tmp_path):
    (tmp_path / "a.py").write_text(GOOD); (tmp_path / "b.py").write_text(GOOD)
    algos, errors = discover_algorithms(tmp_path)
    assert list(algos) == ["Mine"] and any("duplicate" in e.message.lower() for e in errors)
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_registry.py -v`. Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement `discover_algorithms`.** Load each non-underscore `*.py` (excluding `base.py`, `registry.py`, `__init__.py`) with `importlib.util.spec_from_file_location` under a unique module name `nimbus_plugin_<stem>`: `module = importlib.util.module_from_spec(spec); sys.modules[name] = module; spec.loader.exec_module(module)`, and `sys.modules.pop(name, None)` if that raises. Registering in `sys.modules` first keeps `@dataclass` working inside plugins. Register classes where `inspect.isclass(c) and issubclass(c, QueueAlgorithm) and c is not QueueAlgorithm and c.__module__ == module.__name__`. Abstract classes become a `PluginError` saying "missing abstract methods: …". Catch every `Exception` (and `SyntaxError`) per file. Files are processed in sorted order; the first file to claim a name wins, and later ones get a `PluginError` "duplicate algorithm name 'X' (already defined in a.py)".

- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_registry.py -v`. Expected: PASS.

- [ ] **Step 5: Commit** — `git commit -am "feat: plugin discovery with error reporting"` (after `git add algorithms/registry.py tests/test_registry.py`).

---

### Task 4: Simulation engine — core loop

**Files:**
- Create: `engine/event_log.py`, `engine/simulator.py`
- Test: `tests/test_simulator.py`

**Interfaces:**
- Consumes: models and `QueueAlgorithm`, `PluginContractError` (Task 2).
- Produces (`engine/event_log.py`):
  - Event kinds (string constants): `ARRIVE`, `START`, `FINISH`, `ABSENCE_START`, `ABSENCE_END`, `SHIFT_START`, `SHIFT_END`, `QUEUE`
  - `@dataclass Event(time: float, kind: str, ticket_id: Optional[str] = None, agent_id: Optional[str] = None, detail: Optional[str] = None, queue: Optional[list] = None)`. `detail` is `"break"` or `"logoff"` on absence events; `queue` is a list of ticket ids, only on QUEUE events.
  - `@dataclass TicketOutcome(ticket: Ticket, start_time: Optional[float] = None, finish_time: Optional[float] = None, agent_id: Optional[str] = None)`
  - `@dataclass SimResult(algorithm: str, dataset: Dataset, settings: SimSettings, events: list, outcomes: dict, busy: dict, absences: dict, end_time: float, decision_seconds: list, run_seconds: float, failed: bool = False, error: Optional[str] = None)`. `outcomes` maps ticket_id → TicketOutcome; `busy[agent_id]` is a list of `(start, end, ticket_id)`; `absences[agent_id]` is a list of `(start, end, detail)`.
- Produces (`engine/simulator.py`): `simulate(dataset: Dataset, algorithm: QueueAlgorithm, settings: SimSettings) -> SimResult`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_simulator.py
from engine.models import Dataset, SimSettings, DEFAULT_SLA
from engine.simulator import simulate
from algorithms.fifo import FIFO
from algorithms.strict_priority import StrictPriority
from tests.conftest import make_ticket, make_agent

def run(tickets, agents, events=(), algo=FIFO, **s):
    return simulate(Dataset(list(tickets), list(agents), list(events), {}), algo(DEFAULT_SLA), SimSettings(**s))

def test_single_ticket_lifecycle():
    r = run([make_ticket("T1", 5, handle=10)], [make_agent()])
    o = r.outcomes["T1"]
    assert (o.start_time, o.finish_time, o.agent_id) == (5, 15, "A1")
    assert [e.kind for e in r.events if e.ticket_id == "T1"] == ["ARRIVE", "START", "FINISH"]

def test_waits_when_busy():
    r = run([make_ticket("T1", 0, handle=10), make_ticket("T2", 1, handle=10)], [make_agent()])
    assert r.outcomes["T2"].start_time == 10

def test_priority_used_on_dispatch():
    ts = [make_ticket("X", 0, handle=10), make_ticket("L", 1, "Low"), make_ticket("C", 2, "Critical")]
    r = run(ts, [make_agent()], algo=StrictPriority)
    assert r.outcomes["C"].start_time == 10 and r.outcomes["L"].start_time == 20

def test_free_agents_offered_in_agent_id_order():
    r = run([make_ticket("T1", 0)], [make_agent("B"), make_agent("A")])
    assert r.outcomes["T1"].agent_id == "A"

def test_skill_routing_and_switch_off():
    ts = [make_ticket("S", 0, category="security_concern")]
    on = run(ts, [make_agent(skills=("bug",))])
    assert on.outcomes["S"].start_time is None
    off = run(ts, [make_agent(skills=("bug",))], skill_routing=False)
    assert off.outcomes["S"].start_time == 0

def test_same_time_finish_then_arrival_then_dispatch():
    # finish at 10 and an arrival at 10: R2 order -> agent is free and takes the new ticket at 10
    r = run([make_ticket("T1", 0, handle=10), make_ticket("T2", 10)], [make_agent()])
    assert r.outcomes["T2"].start_time == 10

def test_queue_events_logged_on_change():
    r = run([make_ticket("T1", 0, handle=10), make_ticket("T2", 1)], [make_agent()])
    qs = [e.queue for e in r.events if e.kind == "QUEUE"]
    assert ["T2"] in qs and qs[-1] == []

def test_deterministic():
    ts = [make_ticket(f"T{i}", i * 0.5, ["Low", "High", "Critical"][i % 3], handle=7) for i in range(30)]
    a = run(ts, [make_agent("A"), make_agent("B")], algo=StrictPriority)
    b = run(ts, [make_agent("A"), make_agent("B")], algo=StrictPriority)
    assert [(e.time, e.kind, e.ticket_id, e.agent_id) for e in a.events] == [(e.time, e.kind, e.ticket_id, e.agent_id) for e in b.events]
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_simulator.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `simulate`.** The heap holds `(time, order, seq, kind, payload)` with `order`: FINISH 0; ABSENCE_END / SHIFT_START 1; ABSENCE_START / SHIFT_END 2; ARRIVE 3. `seq` is an insertion counter. Pre-push the arrivals, every agent's SHIFT_START and SHIFT_END, and every AgentEvent (clipped to the shift, R4). The loop:

```
while heap:
    now = heap[0].time
    pop and apply every entry with time == now, in heap order (R2)
    dispatch(now): for agent in sorted(available agents, key=agent_id):
        t = algorithm.next_ticket(view(agent), now)   # timed with perf_counter -> decision_seconds
        if t is None: continue
        if t.ticket_id not in waiting or not view(agent).can_handle(t.category): raise PluginContractError
        start t on agent; push FINISH at now + t.handle_time
    if [ids of algorithm.queue_snapshot(now)] != last logged queue: log QUEUE event
end_time = max(last_applied_time, max((a.shift_end for a in agents), default=0), 0)   # last_applied_time starts at 0
```

The clock does not stop early when every ticket is done. Every algorithm is measured over the same window (this refines R5, as Task 1 documents).

`view(agent)` is the agent itself when `skill_routing` is on, and `dataclasses.replace(agent, skills=frozenset({"*"}))` when it's off. An agent is "available" when on shift, not absent, and not busy. Wrap the run in `try/except Exception as exc`: on any exception, return the partial result with `failed=True` and `error=f"{type(exc).__name__}: {exc}"`. Record `busy` intervals on FINISH and `run_seconds` with `perf_counter`. (Absences and shifts are completed in Task 5. For this task, SHIFT_START and SHIFT_END only toggle `on_shift`.)

- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_simulator.py -v`. Expected: PASS.

- [ ] **Step 5: Commit** — `git add engine tests/test_simulator.py && git commit -m "feat: discrete-event simulation core"`

---

### Task 5: Simulation engine — availability, end of run, plugin failure

**Files:**
- Modify: `engine/simulator.py`
- Test: `tests/test_simulator_availability.py`

**Interfaces:**
- Consumes and produces: the same `simulate` signature as Task 4. `absences` is now filled in.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_simulator_availability.py
from engine.models import AgentEvent, Dataset, SimSettings, DEFAULT_SLA
from engine.simulator import simulate
from algorithms.base import QueueAlgorithm
from algorithms.fifo import FIFO
from tests.conftest import make_ticket, make_agent

def run(tickets, agents, events=(), algo=None):
    return simulate(Dataset(list(tickets), list(agents), list(events), {}), algo or FIFO(DEFAULT_SLA), SimSettings())

def test_no_pickup_during_break():
    r = run([make_ticket("T", 12)], [make_agent()], [AgentEvent("A1", "break", 10, 25)])
    assert r.outcomes["T"].start_time == 25
    assert r.absences["A1"] == [(10, 25, "break")]

def test_delayed_break_keeps_full_length():   # R3
    r = run([make_ticket("T1", 0, handle=20), make_ticket("T2", 21)], [make_agent()], [AgentEvent("A1", "break", 10, 25)])
    assert r.absences["A1"] == [(20, 35, "break")]
    assert r.outcomes["T2"].start_time == 35

def test_logoff_temporary_and_permanent():   # R4
    r = run([make_ticket("T", 50)], [make_agent()], [AgentEvent("A1", "logoff", 40, 60)])
    assert r.outcomes["T"].start_time == 60
    r2 = run([make_ticket("T", 50)], [make_agent()], [AgentEvent("A1", "logoff", 40, None)])
    assert r2.outcomes["T"].start_time is None and r2.absences["A1"] == [(40, 480, "logoff")]

def test_finishes_ticket_after_shift_end():   # R5
    r = run([make_ticket("T", 470, handle=30)], [make_agent(end=480)])
    assert r.outcomes["T"].finish_time == 500 and r.end_time == 500

def test_ticket_after_all_shifts_terminates_unserved():   # Review Focus 2
    r = run([make_ticket("Late", 600)], [make_agent(end=480)])
    assert r.outcomes["Late"].start_time is None and not r.failed and r.end_time == 600

def test_no_agents_dataset_runs():   # Review Focus 3
    r = run([make_ticket("T", 5)], [])
    assert r.outcomes["T"].start_time is None and not r.failed

class Cheater(QueueAlgorithm):
    name = "Cheater"; description = "returns a ticket the agent cannot handle"
    def __init__(self, sla, **p): super().__init__(sla, **p); self.q = []
    def add_ticket(self, t, now): self.q.append(t)
    def next_ticket(self, agent, now): return self.q[0] if self.q else None
    def queue_snapshot(self, now): return list(self.q)

def test_contract_violation_marks_run_failed():
    r = run([make_ticket("S", 0, category="security_concern")], [make_agent(skills=("bug",))], algo=Cheater(DEFAULT_SLA))
    assert r.failed and "PluginContractError" in r.error

def test_overlapping_breaks_merge():
    r = run([make_ticket("T", 25)], [make_agent()], [AgentEvent("A1", "break", 10, 30), AgentEvent("A1", "break", 20, 40)])
    assert r.outcomes["T"].start_time == 40 and r.absences["A1"] == [(10, 40, "break")]

def test_two_absences_pending_during_one_ticket():
    r = run([make_ticket("T1", 0, handle=50), make_ticket("T2", 51)], [make_agent()],
            [AgentEvent("A1", "break", 10, 20), AgentEvent("A1", "break", 30, 35)])
    assert r.absences["A1"] == [(50, 65, "break")] and r.outcomes["T2"].start_time == 65

def test_delayed_permanent_logoff_ends_at_shift_end():
    r = run([make_ticket("T", 390, handle=20)], [make_agent()], [AgentEvent("A1", "logoff", 400, None)])
    assert r.absences["A1"] == [(410, 480, "logoff")] and r.end_time == 480
```

In `test_two_absences_pending_during_one_ticket`, the 10-minute and 5-minute breaks both fall due during T1 (which finishes at 50). Pending absences run back to back with full lengths: 50–60, then 60–65. The union is recorded as one interval, (50, 65).

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_simulator_availability.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement the availability rules.** Each agent tracks `absent_until` (float, initially −inf) and `pending` (a FIFO list of `(duration, detail)`).
  - **ABSENCE_START while busy:** append to `pending`.
  - **ABSENCE_START while free:** `absent_until = max(absent_until, now + duration)` (or `shift_end` for a logoff with `end_time=None`), then push ABSENCE_END at `absent_until`.
  - **FINISH:** if the agent is `leaving` or `now >= shift_end`, go off shift and discard `pending`. Otherwise apply each pending absence in order, each starting when the previous one ends, so each keeps its full length (R3).
  - **No absence runs past `shift_end`:** a delayed permanent logoff ends at `shift_end`.
  - **ABSENCE_END:** the agent becomes available only if `now >= absent_until` (stale end events are ignored).
  - **Recording:** `absences[agent]` holds the **union** of absence intervals (overlaps merged, keeping the first interval's detail), so R7 never subtracts the same time twice.
  - **SHIFT_END:** if busy, mark `leaving`; otherwise go off shift.
  - Clip events to `[shift_start, shift_end]`. Zero agents or zero tickets must not raise (`default=` on every max/min).
  - Log every transition as an `Event` (`ABSENCE_START`/`ABSENCE_END` with `detail`; `SHIFT_START`/`SHIFT_END`).

- [ ] **Step 4: Run all engine tests.** Run: `.venv/bin/python -m pytest tests/test_simulator.py tests/test_simulator_availability.py -v`. Expected: PASS.

- [ ] **Step 5: Commit** — `git add engine tests && git commit -m "feat: breaks, log-offs, shifts, end of run, plugin failure handling"`

---

### Task 6: Plugin kit (template, guide, contract tests)

**Files:**
- Create: `algorithms/_template.py`, `docs/plugin_guide.md`
- Test: `tests/test_plugin_contract.py`

**Interfaces:**
- Consumes: `discover_algorithms` (Task 3), `simulate` (Task 4), the conftest builders.
- Produces: a contract suite parametrised over **every** algorithm `discover_algorithms(Path("algorithms"))` finds, so team plugins are tested automatically.

- [ ] **Step 1: Write `tests/test_plugin_contract.py`.** Parametrise with `ALGOS = sorted(discover_algorithms(Path("algorithms"))[0].items())` and ids set to the algorithm names. Include a separate test `test_no_plugin_load_errors` that asserts the errors list is empty, showing each `PluginError` in the failure message. Per algorithm `cls`:

```python
def test_returns_only_eligible(cls):            # never hands a bug-only agent a security ticket
def test_removes_returned_ticket(cls):          # same ticket never returned twice across 5 calls
def test_none_on_empty(cls):                    # fresh instance -> next_ticket(...) is None
def test_none_when_nothing_eligible(cls):       # only security tickets, bug-only agent -> None, ticket still in snapshot
def test_snapshot_matches_contents(cls):        # after adding 6 and taking 2: ids in snapshot == the 4 left (as a set)
def test_serves_everything_with_capacity(cls):  # simulate 40 mixed tickets, 3 '*' agents, 480-min shifts, all finish, not failed
def test_deterministic(cls):                    # two simulate() runs -> identical (ticket_id, start_time, agent_id) lists
def test_declares_metadata(cls):                # name and description are non-empty str; each params item is ParamSpec with min <= default <= max
```

Each test body is 3–8 lines using `make_ticket` and `make_agent`. Instantiate with `cls(DEFAULT_SLA)`.

- [ ] **Step 2: Run it against the built-ins.** Run: `.venv/bin/python -m pytest tests/test_plugin_contract.py -v`. Expected: PASS for all 5 built-ins (they already meet the contract). If one fails, fix that algorithm, not the test.

- [ ] **Step 3: Write `algorithms/_template.py`.** A `class MyAlgorithm(QueueAlgorithm)` with `name = "My Algorithm"`, a description, a commented-out `params` example with one `ParamSpec`, and the four methods. Each method has a docstring stating what it receives, what it must return, "filter with `agent.can_handle(t.category)`", "remove the ticket you return", "ties: arrival_time then ticket_id", and a `# TODO` body that raises `NotImplementedError`. A header comment says: copy to `algorithms/<your_name>.py` (no leading underscore), rename the class and `name`, **use absolute imports only**, run `.venv/bin/python -m pytest tests/test_plugin_contract.py`, then press "Reload algorithms" in the app.

- [ ] **Step 4: Verify the template stays hidden but valid.** Run: `cp algorithms/_template.py /tmp/x_template_check.py && .venv/bin/python -c "import ast,sys; ast.parse(open('/tmp/x_template_check.py').read())" && .venv/bin/python -m pytest tests/test_registry.py -q`. Expected: parses; registry tests pass (the template is not listed).

- [ ] **Step 5: Write `docs/plugin_guide.md`.** It covers: the 5-minute quick start (copy the template, then the steps above); the fields of `Ticket` and `Agent`; the four methods and their contract; what the engine enforces (R8: an ineligible or unknown ticket fails the run, with the error shown); declaring `params` so they appear as UI inputs; using `self.sla`; the pseudocode and flowchart template at `docs/algorithms/_flowchart_template.md`; and a worked example walking through `priority_aging.py`.

- [ ] **Step 6: Commit** — `git add algorithms/_template.py docs/plugin_guide.md tests/test_plugin_contract.py && git commit -m "feat: plugin template, guide and contract test suite"`

---

### Task 7: Data generator, roster helpers and presets

**Files:**
- Create: `data/__init__.py`, `data/generator.py`
- Test: `tests/test_generator.py`

**Interfaces:**
- Consumes: models (Task 2); `simulate` and `FIFO` (for preset load checks).
- Produces:
  - `HANDLE_TIME_MEAN: dict[str, float] = {"how_to": 10, "account_access": 15, "performance": 35, "feature_request": 12, "bug": 45, "billing_problem": 20, "security_concern": 30, "other": 15}`
  - `draw_handle_time(category: str, rng) -> float`: lognormal around the mean (sigma 0.35), clipped to `[2, 3 × mean]`, rounded to 0.1
  - `make_breaks(agents: list, breaks_per_agent: int, break_len: float) -> list`: for each agent, break j starts at `s + L*(j+1) + (i - (n-1)/2) * break_len`, where `L = (shift_end - s)/(breaks_per_agent+1)` and `i` is the agent's index. Clipped to the shift and rounded to 0.1. Deterministic, staggered so they never line up.
  - `make_roster(n_agents: int, start: float, end: float, breaks_per_agent: int = 0, break_len: float = 15.0) -> tuple[list, list]`: agents `A1…An` named "Agent 1…n", skills `{"*"}`, all on `[start, end]`, plus `make_breaks`
  - `@dataclass GenParams(n_tickets: int = 60, day_length: float = 480, n_agents: int = 3, arrival_pattern: str = "steady", urgency_mix: dict = {Critical .05, High .20, Medium .35, Low .40}, category_mix: Optional[dict] = None, breaks_per_agent: int = 0, break_len: float = 15.0, partial_skills: bool = False, seed: int = 42)`, where `arrival_pattern` is `"steady"`, `"bursty"` or `"peak"`
  - `generate(p: GenParams) -> Dataset`: ticket ids `T001…` in arrival order; `config` holds every GenParams field plus `"source": "generated"`
  - Preset functions (no arguments, each returns a `Dataset` with `config["preset"]` set): `preset_normal_1`, `preset_normal_2`, `preset_edge_all_on_break`, `preset_edge_critical_burst`, `preset_edge_starvation`, `preset_edge_no_skill`, `preset_edge_quiet`
  - `PRESETS: dict[str, Callable[[], Dataset]]` with keys "Normal 1 — steady load", "Normal 2 — with breaks", "Edge — all agents on break", "Edge — Critical burst", "Edge — starvation flood", "Edge — no agent has the skill", "Edge — quiet day"

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_generator.py
from data.generator import GenParams, generate, make_roster, PRESETS, preset_edge_all_on_break, preset_edge_no_skill
from engine.models import CATEGORIES, URGENCIES, DEFAULT_SLA, SimSettings
from engine.simulator import simulate
from algorithms.fifo import FIFO

def test_generate_reproducible_and_valid():
    a, b = generate(GenParams(seed=7)), generate(GenParams(seed=7))
    assert a.tickets == b.tickets and len(a.tickets) == 60
    assert all(0 <= t.arrival_time < 480 and t.urgency in URGENCIES and t.category in CATEGORIES for t in a.tickets)
    assert [t.arrival_time for t in a.tickets] == sorted(t.arrival_time for t in a.tickets)
    assert generate(GenParams(seed=8)).tickets != a.tickets
def test_roster_breaks_staggered():
    agents, events = make_roster(3, 0, 480, breaks_per_agent=2, break_len=15)
    assert len(agents) == 3 and len(events) == 6
    firsts = sorted(e.start_time for e in events if e.start_time < 240)
    assert all(b - a >= 15 for a, b in zip(firsts, firsts[1:]))
def test_all_on_break_has_critical_during_shared_break():
    ds = preset_edge_all_on_break()
    assert [t.ticket_id for t in ds.tickets if t.urgency == "Critical"] == ["TC01"]
    crit = [t for t in ds.tickets if t.urgency == "Critical" and 110 < t.arrival_time < 140]
    assert crit and all(any(e.agent_id == a.agent_id and e.start_time <= 110 and e.end_time >= 140 for e in ds.events) for a in ds.agents)
def test_no_skill_preset_has_unservable_ticket():
    ds = preset_edge_no_skill()
    assert [t.ticket_id for t in ds.tickets if not any(a.can_handle(t.category) for a in ds.agents)] == ["TS01"]
def test_presets_all_build_and_run():
    for name, fn in PRESETS.items():
        r = simulate(fn(), FIFO(DEFAULT_SLA), SimSettings())
        assert not r.failed, name
```

The R13 load-level check lives in Task 10 (`test_normal_presets_load_level`), where utilisation exists.

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_generator.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement the generator.** Arrivals: `steady` is sorted uniform values on `[0, 0.9 × day_length)`; `peak` is a 50/50 mix of normals centred at 0.25 and 0.65 of the day (sd 0.08 × day), clipped; `bursty` is 4 cluster centres, each with exponential gaps (mean 2 min). Urgency and category are drawn from the mixes (uniform categories when `None`). With `partial_skills`, agent i gets 5 of the 8 categories in rotation, and `"how_to"` and `"other"` are always included. Presets (fixed seeds):
  - **Normal 1:** `GenParams(n_tickets=N1, n_agents=3, seed=101)`. Tune `N1` (and the seed only if needed) so that FIFO utilisation is **0.85–0.88** and Normal 2 (90 fewer available minutes, about 1.07× the utilisation) stays **≤ 0.95**. Expect `N1` around 50–56. Normal 1 must also have at least 3 Criticals, with at least one arriving while every agent is busy under FIFO.
  - **Normal 2:** the same tickets as Normal 1, with `make_breaks(agents, 2, 15)`.
  - **All on break:** Normal 1's tickets thinned to the first 40 **non-Critical** tickets, every agent with a break at 110–140, and an added ticket `TC01` (Critical, how_to, handle 10) at t=120. `TC01` is the only Critical.
  - **Critical burst:** 30 background tickets, plus 8 Critical tickets at t=100,101,…,107.
  - **Starvation flood:** 2 agents on 0–480; 15 Low tickets at t=0–14; then a High or Critical ticket every 9 minutes from t=15 to 400 (handle 12–18). Strict Priority keeps the agents busy with High and Critical work, so the Low tickets wait.
  - **No skill:** `generate(GenParams(n_tickets=40, n_agents=3, category_mix={c: 1/7 for c in CATEGORIES if c != "security_concern"}, seed=<fixed>))`. A category missing from `category_mix` has weight 0. Each agent's skills become `frozenset(CATEGORIES) - {"security_concern"}`, and `TS01` (security_concern, High) is added at t=60. Re-sort by arrival afterwards.
  - **Quiet day:** 5 tickets over 480 minutes, 3 agents.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_generator.py -v`. Expected: PASS.

- [ ] **Step 5: Commit** — `git add data tests/test_generator.py && git commit -m "feat: seeded data generator, roster helpers and demo presets"`

---

### Task 8: Excel save, load and validation

**Files:**
- Create: `data/excel_io.py`
- Test: `tests/test_excel_io.py`

**Interfaces:**
- Consumes: models (Task 2), `generate` (Task 7).
- Produces:
  - `parse_time(value) -> float`: accepts int/float, a numeric string, `"HH:MM"` or `"HH:MM:SS"`, `datetime.time`, `datetime.datetime` (its time of day) and `datetime.timedelta` (`total_seconds()/60`). It rounds to 0.1, and raises `ValueError("missing time")` for None, NaN or non-finite values, and `ValueError` for anything else.
  - Settings keys stored in Config (R16), matching Task 15's `settings` dict: `CONFIG_SETTINGS_KEYS = ("sla", "skill_routing", "weights", "max_breach")`. `sla` is a dict of the 4 urgencies; `weights` is a dict of the 6 weight keys; `skill_routing` is a bool; `max_breach` is a fraction.
  - `@dataclass ValidationReport(errors: list, warnings: list)` with property `ok -> bool` (no errors)
  - `save_workbook(ds: Dataset, path, settings: Optional[dict] = None) -> None`: sheets `Tickets`, `Agents`, `AgentEvents`, `Config`, with columns exactly as in spec §5.1. `skills` is written as a comma-joined, sorted string (`"*"` stays `"*"`). `Config` has `key`, `value` columns and holds `{**ds.config, **(settings or {})}`; dict, list and bool values are written with `json.dumps`. `path` may be a path or a binary file-like object (`BytesIO`).
  - `load_workbook(path) -> tuple[Optional[Dataset], ValidationReport]`: Config str values are `json.loads`-decoded where possible, falling back to the raw string. An invalid `sla` (not the 4 urgencies → non-negative numbers) or `weights` (not exactly the 6 keys → numbers) is dropped, with a warning.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_excel_io.py
import datetime as dt, pandas as pd, pytest
from data.excel_io import parse_time, save_workbook, load_workbook
from data.generator import generate, GenParams, preset_normal_2

def test_round_trip(tmp_path):
    ds = preset_normal_2(); p = tmp_path / "w.xlsx"
    save_workbook(ds, p); back, rep = load_workbook(p)
    assert rep.ok and back.tickets == ds.tickets and back.agents == ds.agents and back.events == ds.events
    assert back.config["preset"] == ds.config["preset"]
    assert back.tickets[0].description == "" and back.tickets[0].source == "generated"

def test_settings_round_trip(tmp_path):   # R16
    from engine.models import DEFAULT_SLA
    w = {"critical_response": 0.30, "sla_compliance": 0.25, "starvation": 0.15, "fairness": 0.10, "throughput": 0.10, "utilisation": 0.10}
    s = {"sla": dict(DEFAULT_SLA, Critical=20), "skill_routing": False, "weights": w, "max_breach": 0.1}
    p = tmp_path / "s.xlsx"; save_workbook(preset_normal_2(), p, settings=s)
    back, rep = load_workbook(p)
    assert rep.ok and all(back.config[k] == v for k, v in s.items()) and back.config["skill_routing"] is False
    assert back.config["preset"] == "Normal 2 — with breaks"

def test_parse_time_forms():   # Review Focus 1
    assert parse_time(90) == 90 and parse_time("01:30") == 90 and parse_time(dt.time(1, 30)) == 90
    assert parse_time(dt.datetime(2026, 1, 1, 9, 30)) == 570 and parse_time("12.5") == 12.5
    assert parse_time(dt.timedelta(hours=25)) == 1500
    with pytest.raises(ValueError): parse_time(float("nan"))

def write(p, tickets, agents=None, events=None):
    with pd.ExcelWriter(p) as w:
        pd.DataFrame(tickets).to_excel(w, sheet_name="Tickets", index=False)
        if agents is not None: pd.DataFrame(agents).to_excel(w, sheet_name="Agents", index=False)
        if events is not None: pd.DataFrame(events).to_excel(w, sheet_name="AgentEvents", index=False)

T = dict(ticket_id="T1", arrival_time="09:30", urgency=" critical ", category="BUG", handle_time=10)
A = dict(agent_id="A1", name="Ann", skills="bug, how_to", shift_start=0, shift_end=600)

def test_hand_edited_normalised(tmp_path):
    p = tmp_path / "h.xlsx"; write(p, [T], [A])
    ds, rep = load_workbook(p)
    assert rep.ok and ds.tickets[0].urgency == "Critical" and ds.tickets[0].category == "bug"
    assert ds.tickets[0].arrival_time == 570 and ds.events == [] and ds.agents[0].skills == frozenset({"bug", "how_to"})

def test_errors_collected_not_raised(tmp_path):
    p = tmp_path / "bad.xlsx"
    write(p, [T, dict(T, urgency="Urgentish"), dict(T, category="cooking", ticket_id="T2"), dict(T, ticket_id="T3", arrival_time=-1),
              dict(T, ticket_id="T4", handle_time=None)],
          [A], [dict(agent_id="ZZ", event_type="break", start_time=10, end_time=20),
                dict(agent_id="A1", event_type="break", start_time=30, end_time=None)])
    ds, rep = load_workbook(p)
    assert ds is None
    text = " ".join(rep.errors).lower()
    for needle in ["duplicate", "urgentish", "cooking", "negative", "zz", "missing"]:
        assert needle in text

def test_missing_sheet_or_column(tmp_path):
    p = tmp_path / "m.xlsx"; write(p, [{k: v for k, v in T.items() if k != "handle_time"}])
    ds, rep = load_workbook(p)
    assert ds is None and any("handle_time" in e for e in rep.errors) and any("agents" in e.lower() for e in rep.errors)

def test_warnings_for_overlap_and_outside_shift(tmp_path):
    p = tmp_path / "w.xlsx"
    write(p, [dict(T, ticket_id="T9")], [A], [dict(agent_id="A1", event_type="break", start_time=10, end_time=30),
                                       dict(agent_id="A1", event_type="break", start_time=20, end_time=40),
                                       dict(agent_id="A1", event_type="break", start_time=590, end_time=620)])
    ds, rep = load_workbook(p)
    assert rep.ok and len(rep.warnings) >= 2
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_excel_io.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement it.** Read with `pd.read_excel(path, sheet_name=None, dtype=object)`. Drop rows that are entirely blank. Before parsing, turn every cell where `pd.isna(v)` is true, or that holds a whitespace-only string, into `None`.
  - **Optional columns:** blank `source` becomes `"generated"`; blank `description` becomes `""`.
  - **Ids:** `ticket_id`, `agent_id` and `name` become str. An integral float such as `1.0` becomes `"1"`; anything else becomes `str(v).strip()`.
  - **Blank required cells:** a blank `ticket_id`, `arrival_time`, `urgency`, `category`, `handle_time`, `agent_id`, `shift_start`, `shift_end`, `skills`, `event_type`, `start_time`, or a blank `end_time` on a non-logoff event, is an error naming the sheet, row and column, and containing the word "missing". Only a logoff `end_time` may be blank (it becomes `None`).
  - **Ranges:** `handle_time` must be finite and > 0. Trim and case-normalise: urgency to title case, category to lowercase. **Errors (R15):** missing `Tickets` or `Agents` sheet; missing required column; duplicate `ticket_id` or `agent_id`; unknown urgency, category or `event_type`; unparseable or negative times; `shift_end <= shift_start`; an event naming an unknown agent. **Warnings:** overlapping events for one agent; an event outside the shift; a ticket category no agent can handle. `AgentEvents` and `Config` are optional. A blank `end_time` on a logoff becomes `None`. Never raise; any unexpected exception becomes an error string `"Could not read workbook: …"`.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_excel_io.py -v`. Expected: PASS.

- [ ] **Step 5: Commit** — `git add data/excel_io.py tests/test_excel_io.py && git commit -m "feat: Excel workbook save/load with validation"`

---

### Task 9: Kaggle day import

**Files:**
- Create: `data/kaggle_import.py`, `tests/fixtures/kaggle_sample.csv`
- Test: `tests/test_kaggle_import.py`

**Interfaces:**
- Consumes: `draw_handle_time`, `make_breaks` (Task 7); models.
- Produces:
  - `KAGGLE_CSV = Path("data/raw/kaggle_it_support_tickets/synthetic_it_support_tickets.csv")`
  - `PRIORITY_MAP = {"low": "Low", "medium": "Medium", "high": "High", "urgent": "Critical"}`
  - `load_kaggle_csv(path=KAGGLE_CSV) -> pd.DataFrame`: reads only `ticket_id, created_at, priority, issue_type, initial_message`, with `created_at` parsed as datetime
  - `list_days(df) -> pd.DataFrame`: columns `date`, `tickets`, sorted by date
  - `typical_day(df) -> datetime.date`: the earliest date whose count equals the median daily count (or is closest to it)
  - `kaggle_shifts(n_agents: int) -> list[tuple[float, float]]`: agent i covers `[i*1440/n, min(1440, i*1440/n + max(480, 1440/n) + 60)]`
  - `import_day(df, day: datetime.date, n_agents: int = 3, seed: int = 0, breaks_per_agent: int = 2, break_len: float = 15.0) -> Dataset`

- [ ] **Step 1: Create the fixture** `tests/fixtures/kaggle_sample.csv`: 12 rows with the five columns above (plus one extra column, `status`, to prove it's ignored). Use 10 rows dated 2024-03-05 at varied times (one at 00:00:30, one at 23:59:00; every priority and at least 4 issue types), 1 row on 2024-03-04 and 1 on 2024-03-06.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_kaggle_import.py
import datetime as dt, pytest
from pathlib import Path
from data.kaggle_import import load_kaggle_csv, list_days, typical_day, import_day, kaggle_shifts, KAGGLE_CSV
FIX = Path("tests/fixtures/kaggle_sample.csv")

def test_import_day_maps_fields():
    ds = import_day(load_kaggle_csv(FIX), dt.date(2024, 3, 5), n_agents=3, seed=1)
    assert len(ds.tickets) == 10 and {t.source for t in ds.tickets} == {"kaggle"}
    assert ds.tickets[0].arrival_time == 0.5 and ds.tickets[-1].arrival_time == 1439.0
    assert "Critical" in {t.urgency for t in ds.tickets} and "urgent" not in {t.urgency for t in ds.tickets}
    assert len(ds.agents) == 3 and ds.config["source"] == "kaggle" and ds.config["kaggle_date"] == "2024-03-05"
    assert ds.tickets == import_day(load_kaggle_csv(FIX), dt.date(2024, 3, 5), n_agents=3, seed=1).tickets

def test_shifts_cover_day():
    assert kaggle_shifts(3) == [(0, 540), (480, 1020), (960, 1440)]
    assert kaggle_shifts(1) == [(0, 1440)]

def test_list_and_typical_day():
    df = load_kaggle_csv(FIX)
    assert list(list_days(df)["tickets"]) == [1, 10, 1] and typical_day(df) == dt.date(2024, 3, 4)

@pytest.mark.skipif(not KAGGLE_CSV.exists(), reason="Kaggle CSV not downloaded")
def test_real_csv_typical_day_size():
    df = load_kaggle_csv()
    assert 43 <= len(import_day(df, typical_day(df)).tickets) <= 95
```

- [ ] **Step 3: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_kaggle_import.py -v`. Expected: FAIL.

- [ ] **Step 4: Implement it.** `arrival_time = round((created_at - midnight).total_seconds()/60, 1)`; `category = issue_type`; `handle_time = draw_handle_time(category, rng)` with `rng = default_rng(seed)`, drawn in arrival order; `description = initial_message`. Agents `A1…An` with `"*"` skills on `kaggle_shifts(n)`, plus `make_breaks`. `config` = `{"source": "kaggle", "kaggle_date": iso, "n_agents": n, "seed": seed, "credit": "Synthetic IT Support Tickets by Muhammad Ahsan (Kaggle, CC BY 4.0)"}`.

- [ ] **Step 5: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_kaggle_import.py -v`. Expected: PASS (the real-CSV test also passes when the file is present).

- [ ] **Step 6: Commit** — `git add data/kaggle_import.py tests/fixtures tests/test_kaggle_import.py && git commit -m "feat: Kaggle day importer"`

---

### Task 10: Metrics

**Files:**
- Create: `metrics/__init__.py`, `metrics/metrics.py`
- Test: `tests/test_metrics.py`

**Interfaces:**
- Consumes: `SimResult`, `TicketOutcome`, event kinds (Task 4); presets (Task 7).
- Produces:
  - `URGENCY_WAIT_WEIGHT = {"Critical": 8, "High": 4, "Medium": 2, "Low": 1}`
  - `jain_index(values: list) -> float`: `(Σx)² / (n·Σx²)`; returns 1.0 when n < 2 or every value is 0
  - `ticket_wait(o: TicketOutcome, end_time: float) -> float`: `start - arrival`, or the censored `end_time - arrival` if never started (R6)
  - `is_breach(o, sla, end_time) -> Optional[bool]`: started → `wait > sla[u]`; never started → True if `arrival + sla[u] <= end_time`, else `None` (unfinished, not breached)
  - `@dataclass Metrics` with the fields: `total, completed, unfinished, never_started: int`; `avg_wait, max_wait, avg_turnaround: float`; `wait_by_urgency: dict` (urgency → `{"count", "avg", "max"}`); `throughput_per_hour: float` (completed ÷ hours from first arrival to `end_time`; 0 if the span is 0); `utilisation: float`; `utilisation_by_agent: dict`; `max_queue_len: int`; `avg_queue_len: float` (time-weighted over QUEUE events); `breach_rate: float` (breaches ÷ tickets where `is_breach` is not None; 0 if none); `breach_rate_by_urgency: dict`; `critical_all_within_sla: bool` (every Critical started with wait ≤ SLA; True if there are no Criticals); `critical_within_sla_frac: float` (1.0 if none); `max_low_wait: float` (0 if no Low); `n_over_threshold: int`; `fairness_by_urgency: dict`; `urgency_weighted_wait: float`; `avg_decision_ms, run_seconds: float`; `per_ticket: list` (dicts with `ticket_id, urgency, category, arrival, start, finish, wait, breach, agent_id`)
  - `compute_metrics(result: SimResult, sla: dict, starvation_threshold: float = 240.0) -> Metrics`
  - **Censoring everywhere (R6):** every wait-based field (`avg_wait`, `max_wait`, `wait_by_urgency`, `max_low_wait`, `n_over_threshold`, `fairness_by_urgency`, `urgency_weighted_wait`, `per_ticket.wait`) uses `w = ticket_wait(o, result.end_time)` over **all** tickets, started or not. `avg_turnaround` covers completed tickets only (0 if none).
  - `max_low_wait` = max w over Low tickets; `n_over_threshold` = number of tickets with w > threshold (strictly greater); `fairness_by_urgency[u]` = `jain_index` of that urgency's waits; `urgency_weighted_wait` = Σ weight·w ÷ Σ weight over all tickets (0 if there are none).
  - **All four urgencies are always present** in `wait_by_urgency`, `breach_rate_by_urgency` and `fairness_by_urgency`. An urgency with no tickets gets `{"count": 0, "avg": 0.0, "max": 0.0}`, a breach rate of 0.0 and fairness 1.0.
  - Utilisation (R7): per agent, busy time clipped to `[shift_start, shift_end]` ÷ (shift length − absence time clipped to the shift). Overall = Σbusy ÷ Σavailable (0 if available is 0).

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_metrics.py
from engine.models import Dataset, SimSettings, AgentEvent, DEFAULT_SLA, URGENCIES
from engine.simulator import simulate
from algorithms.fifo import FIFO
from algorithms.strict_priority import StrictPriority
from metrics.metrics import compute_metrics, jain_index
from data.generator import preset_normal_1, preset_normal_2
from tests.conftest import make_ticket, make_agent

def m_for(tickets, agents, events=(), algo=FIFO):
    r = simulate(Dataset(list(tickets), list(agents), list(events), {}), algo(DEFAULT_SLA), SimSettings())
    return compute_metrics(r, DEFAULT_SLA)

def test_basic_waits_and_utilisation():
    m = m_for([make_ticket("T1", 0, "Low", handle=60), make_ticket("T2", 0, "Critical", handle=60)], [make_agent(end=240)])
    assert m.total == 2 and m.completed == 2 and m.avg_wait == 30 and m.max_wait == 60
    assert m.wait_by_urgency["Critical"]["max"] == 60 and m.critical_all_within_sla is False
    assert m.utilisation == 0.5 and m.breach_rate == 0.5

def test_censored_unfinished():   # R6
    m = m_for([make_ticket("Late", 600, "Critical")], [make_agent(end=480)])
    assert m.never_started == 1 and m.unfinished == 1 and m.critical_all_within_sla is False
    assert m.max_wait == 0 and m.breach_rate == 0   # deadline 615 > end_time 600 -> not breached

def test_breaks_reduce_available_time():
    m = m_for([make_ticket("T", 0, handle=60)], [make_agent(end=120)], [AgentEvent("A1", "break", 60, 80)])
    assert m.utilisation == 60 / 100

def test_jain():
    assert jain_index([5, 5, 5]) == 1.0 and jain_index([0, 0]) == 1.0 and round(jain_index([1, 0]), 2) == 0.5

def test_empty_dataset():   # Review Focus 3
    m = m_for([], [make_agent()])
    assert m.total == 0 and m.avg_wait == 0 and m.breach_rate == 0 and m.throughput_per_hour == 0
    assert set(m.wait_by_urgency) == set(URGENCIES) and m.wait_by_urgency["Critical"]["count"] == 0

def test_censored_wait_counts_everywhere():   # R6
    ds = Dataset([make_ticket("T1", 0, "Low", handle=100), make_ticket("T2", 10, "Low", handle=10)], [make_agent(end=100)], [], {})
    r = simulate(ds, FIFO(DEFAULT_SLA), SimSettings())
    m = compute_metrics(r, DEFAULT_SLA, starvation_threshold=50)
    assert r.end_time == 100 and m.never_started == 1
    assert m.max_low_wait == 90 and m.max_wait == 90 and m.avg_wait == 45
    assert m.wait_by_urgency["Low"]["avg"] == 45 and m.n_over_threshold == 1
    assert round(m.fairness_by_urgency["Low"], 2) == 0.5 and m.urgency_weighted_wait == 45

def test_normal_presets_load_level():   # R13
    for fn in (preset_normal_1, preset_normal_2):
        m = compute_metrics(simulate(fn(), FIFO(DEFAULT_SLA), SimSettings()), DEFAULT_SLA)
        assert 0.80 <= m.utilisation <= 0.95, (fn.__name__, m.utilisation)

def test_strict_beats_fifo_on_critical_wait():
    ds = preset_normal_1()
    f = compute_metrics(simulate(ds, FIFO(DEFAULT_SLA), SimSettings()), DEFAULT_SLA)
    s = compute_metrics(simulate(ds, StrictPriority(DEFAULT_SLA), SimSettings()), DEFAULT_SLA)
    assert s.wait_by_urgency["Critical"]["avg"] < f.wait_by_urgency["Critical"]["avg"]
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_metrics.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `compute_metrics`** to the definitions in the Interfaces block.

- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_metrics.py -v`. Expected: PASS. If `test_normal_presets_load_level` or `test_strict_beats_fifo_on_critical_wait` fails, adjust `N1` or the seed in `preset_normal_1` (Task 7), not the assertions.

- [ ] **Step 5: Commit** — `git add metrics tests/test_metrics.py data/generator.py && git commit -m "feat: performance and fitness metrics"`

---

### Task 11: Fitness score

**Files:**
- Create: `metrics/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: `Metrics` (Task 10).
- Produces:
  - `DEFAULT_WEIGHTS = {"critical_response": 0.30, "sla_compliance": 0.25, "starvation": 0.15, "fairness": 0.10, "throughput": 0.10, "utilisation": 0.10}`
  - `TARGET_UTILISATION = 0.85`
  - `subscores(m: Metrics, sla: dict) -> dict[str, float]` (each 0–100):
    - critical_response = 100 × `critical_within_sla_frac`
    - sla_compliance = 100 × (1 − `breach_rate`)
    - starvation = 100 × clamp(1 − `max_low_wait` / (2 × sla["Low"]), 0, 1)
    - fairness = 100 × mean of `fairness_by_urgency` values for urgencies with ≥ 2 tickets (100 if none)
    - throughput = 100 × `completed` / `total` (100 if total is 0)
    - utilisation = 100 × clamp(`utilisation` / 0.85, 0, 1)
  - `grade(score: float) -> str`: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, else F
  - `fitness_score(m: Metrics, sla: dict, weights: dict = DEFAULT_WEIGHTS) -> tuple[float, str, dict]`: the weighted mean (weights normalised by their sum; 0 if they sum to 0), rounded to 0.1, plus its grade and the subscores

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_scoring.py
import dataclasses
from metrics.scoring import fitness_score, subscores, grade, DEFAULT_WEIGHTS
from metrics.metrics import compute_metrics
from engine.models import Dataset, SimSettings, DEFAULT_SLA
from engine.simulator import simulate
from algorithms.fifo import FIFO
from tests.conftest import make_ticket, make_agent

def perfect():
    r = simulate(Dataset([make_ticket("T", 0, "Critical", handle=10)], [make_agent(end=11)], [], {}), FIFO(DEFAULT_SLA), SimSettings())   # utilisation 10/11 >= 0.85 -> subscore 100
    return compute_metrics(r, DEFAULT_SLA)

def test_grade_bands():
    assert [grade(x) for x in (95, 85, 75, 65, 10)] == ["A", "B", "C", "D", "F"]

def test_perfect_run_scores_100():
    score, g, sub = fitness_score(perfect(), DEFAULT_SLA)
    assert score == 100.0 and g == "A" and set(sub) == set(DEFAULT_WEIGHTS)

def test_starvation_subscore():
    m = dataclasses.replace(perfect(), max_low_wait=480)
    assert subscores(m, DEFAULT_SLA)["starvation"] == 50.0

def test_custom_weights_only_one_metric():
    m = dataclasses.replace(perfect(), breach_rate=0.4)
    w = {**{k: 0 for k in DEFAULT_WEIGHTS}, "sla_compliance": 1}
    assert fitness_score(m, DEFAULT_SLA, w)[0] == 60.0

def test_zero_weights():
    assert fitness_score(perfect(), DEFAULT_SLA, {k: 0 for k in DEFAULT_WEIGHTS})[0] == 0.0
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_scoring.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `metrics/scoring.py` to the definitions above.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_scoring.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** — `git add metrics/scoring.py tests/test_scoring.py && git commit -m "feat: weighted fitness score and grade"`

---

### Task 12: Staffing sweep and Erlang C

**Files:**
- Create: `metrics/staffing.py`
- Test: `tests/test_staffing.py`

**Interfaces:**
- Consumes: `simulate` (Task 4), `compute_metrics` (Task 10), `make_roster` (Task 7), `QueueAlgorithm`.
- Produces:
  - `meets_target(m: Metrics, max_breach: float = 0.05) -> bool`: `m.critical_all_within_sla and m.breach_rate <= max_breach` (R18: it uses the sidebar's Critical SLA through `compute_metrics(sla)`)
  - `sweep_roster(ds: Dataset, k: int) -> tuple[list, list]`: R17. Coverage window = `[min shift_start, max shift_end]` over `ds.agents`, falling back to `[0, max(arrival) + 480]` (or `[0, 480]` with no tickets) when there are no agents. `breaks_per_agent = round(break events / len(agents))` (0 if no agents); `break_len` = mean break duration (15 if none). Returns `make_roster(k, start, end, breaks_per_agent, break_len)`.
  - `@dataclass SweepResult(rows: list, min_agents: dict, best_k: dict, errors: dict = field(default_factory=dict))`. Each row: `{"algorithm", "agents", "breach_rate", "critical_ok", "avg_wait", "utilisation", "meets"}`. `min_agents[name]` is the smallest k that meets the target, or `None`; `best_k[name]` is the k with the lowest breach_rate (ties → smaller k). `errors[name]` is the first failure message.
  - `sweep(ds: Dataset, algorithms: dict, settings: SimSettings, max_agents: int = 10, max_breach: float = 0.05) -> SweepResult`, where `algorithms` is `{name: (cls, params_dict)}`. Sweep agents always have `*` skills. For each (algorithm, k), constructing `cls(settings.sla, **params)` and running `simulate` are wrapped together in try/except. An exception or `result.failed` stops that algorithm: its error goes in `errors[name]`, it adds no further rows, and `min_agents[name]` and `best_k[name]` are `None`.
  - `erlang_c_wait_prob(c: int, a: float) -> float` (Erlang C formula; 1.0 if c ≤ a)
  - `peak_arrival_rate(ds: Dataset) -> float`: the most tickets in any clock hour `floor(arrival/60)`, ÷ 60 (per minute); 0 if no tickets
  - `erlang_c_agents(arrival_rate: float, mean_handle: float, target_wait: float, target_level: float = 0.8, max_c: int = 50) -> Optional[int]`: the smallest c with `1 − P_wait(c, a) × exp(−(c − a) × target_wait / mean_handle) ≥ target_level`, where `a = arrival_rate × mean_handle`; returns 0 when `arrival_rate` is 0

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_staffing.py
from engine.models import Dataset, SimSettings, DEFAULT_SLA
from algorithms.fifo import FIFO
from algorithms.priority_aging import PriorityAging
from metrics.staffing import sweep, sweep_roster, erlang_c_agents, erlang_c_wait_prob, peak_arrival_rate
from data.generator import preset_normal_1
from tests.conftest import make_ticket

def test_erlang_c_known_values():
    assert round(erlang_c_wait_prob(2, 1.0), 4) == 0.3333
    assert erlang_c_agents(arrival_rate=1/6, mean_handle=20, target_wait=15) == 5   # a = 3.33 erlangs
    assert erlang_c_agents(0, 20, 15) == 0

def test_sweep_finds_min_and_is_monotonic():
    res = sweep(preset_normal_1(), {"FIFO": (FIFO, {}), "Priority with Aging": (PriorityAging, {})}, SimSettings(), max_agents=6)
    fifo = [r["breach_rate"] for r in res.rows if r["algorithm"] == "FIFO"]
    assert len(fifo) == 6 and all(b <= a + 1e-9 for a, b in zip(fifo, fifo[1:]))
    assert res.min_agents["FIFO"] is not None and 1 <= res.min_agents["FIFO"] <= 6

def test_sweep_no_agents_fallback():   # Review Focus 5
    ds = Dataset([make_ticket("T", 100)], [], [], {})
    agents, events = sweep_roster(ds, 2)
    assert [(a.shift_start, a.shift_end) for a in agents] == [(0, 580), (0, 580)] and events == []
    assert sweep(ds, {"FIFO": (FIFO, {})}, SimSettings(), max_agents=2).min_agents["FIFO"] == 1

def test_sweep_not_met_reports_none():
    ds = Dataset([make_ticket(f"T{i}", 0, "Critical", handle=60) for i in range(5)], [], [], {})
    res = sweep(ds, {"FIFO": (FIFO, {})}, SimSettings(), max_agents=2)
    assert res.min_agents["FIFO"] is None and res.best_k["FIFO"] == 2

def test_failing_algorithm_does_not_raise():
    class Boom(FIFO):
        name = "Boom"
        def __init__(self, sla, **p): raise RuntimeError("bad init")
    res = sweep(preset_normal_1(), {"Boom": (Boom, {}), "FIFO": (FIFO, {})}, SimSettings(), max_agents=2)
    assert res.min_agents["Boom"] is None and res.best_k["Boom"] is None and "bad init" in res.errors["Boom"]
    assert any(r["algorithm"] == "FIFO" for r in res.rows)

def test_peak_rate():
    ds = Dataset([make_ticket(f"T{i}", i) for i in range(30)] + [make_ticket("X", 200)], [], [], {})
    assert peak_arrival_rate(ds) == 0.5
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_staffing.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `metrics/staffing.py` to the definitions above. Erlang C: `P = (a^c/c! · c/(c−a)) / (Σ_{k<c} a^k/k! + a^c/c! · c/(c−a))`, computed with an iterative product to avoid overflow.
- [ ] **Step 4: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_staffing.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** — `git add metrics/staffing.py tests/test_staffing.py && git commit -m "feat: staffing sweep and Erlang C estimate"`

---

### Task 13: Animation payload and HTML5 player

**Files:**
- Create: `ui/__init__.py`, `ui/queue_view.py`, `ui/components/queue_view/player.html`
- Test: `tests/test_queue_view.py`

**Interfaces:**
- Consumes: `SimResult`, `Event` (Task 4); `ticket_wait` and `is_breach` (Task 10).
- Produces:
  - `build_payload(result: SimResult, sla: dict) -> dict`, with keys:
    - `meta`: `{algorithm, end_time, sla, failed, error}`
    - `agents`: `[{id, name}]` sorted by id
    - `tickets`: `{id: {arrival, urgency, category, handle, start, finish, agent, wait, breach}}`
    - `events`: `[{t, k, tid, aid, d, q}]`, in log order; `q` only on QUEUE events
  - `render_html(payload: dict) -> str`: reads `player.html` and replaces the single placeholder `/*__PAYLOAD__*/null` with `json.dumps(payload)`. `</` inside the JSON is escaped as `<\/`.
  - `render_queue_view(html: str, height: int = 620) -> None`: calls `streamlit.components.v1.html(html, height=height, scrolling=False)`. The app builds `html` once per run and caches it (R21).
  - `MAX_CARDS = 30`: queue cards drawn; the rest are shown as "+k more" (R20)

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_queue_view.py
import json, re
from engine.models import Dataset, SimSettings, DEFAULT_SLA
from engine.simulator import simulate
from algorithms.fifo import FIFO
from ui.queue_view import build_payload, render_html
from data.generator import preset_normal_2
from tests.conftest import make_ticket, make_agent

def test_payload_shape():
    r = simulate(preset_normal_2(), FIFO(DEFAULT_SLA), SimSettings())
    p = build_payload(r, DEFAULT_SLA)
    assert set(p) == {"meta", "agents", "tickets", "events"}
    assert len(p["tickets"]) == len(r.dataset.tickets) and p["events"][0]["t"] <= p["events"][-1]["t"]
    assert any(e["k"] == "QUEUE" and "q" in e for e in p["events"]) and any(e["k"] == "ABSENCE_START" for e in p["events"])

def test_render_injects_and_escapes():
    r = simulate(Dataset([make_ticket("</script>")], [make_agent()], [], {}), FIFO(DEFAULT_SLA), SimSettings())
    html = render_html(build_payload(r, DEFAULT_SLA))
    assert "/*__PAYLOAD__*/null" not in html and "<\\/script>" in html
    # offline (R22): nothing in the page fetches from the network
    assert not re.search(r'(src|href)\s*=\s*["\']?\s*(https?:)?//|url\(\s*["\']?\s*(https?:)?//|@import|fetch\(|XMLHttpRequest', html, re.I)

def test_empty_run_payload():
    r = simulate(Dataset([], [make_agent()], [], {}), FIFO(DEFAULT_SLA), SimSettings())
    assert build_payload(r, DEFAULT_SLA)["tickets"] == {}
```

- [ ] **Step 2: Run the tests to verify they fail.** Run: `.venv/bin/python -m pytest tests/test_queue_view.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement `ui/queue_view.py`.**

- [ ] **Step 4: Write `ui/components/queue_view/player.html`.** Self-contained HTML, CSS and vanilla JS, with no external URLs. It does the following:
  - **Initialise:** `const DATA = /*__PAYLOAD__*/null;`. Precompute a `states[]` array, one snapshot per event index: queue ids, each agent's status (idle/busy/break/logoff/off) and current ticket, the completed count, and the clock. Precomputing makes step-back O(1).
  - **Layout** (about 600 px tall, 1280 px wide or less): a header with the algorithm name, clock (`HH:MM`) and counters (waiting / in progress / done). On the left, a queue panel with cards in order: colour by urgency (Critical `#d62728`, High `#ff7f0e`, Medium `#1f77b4`, Low `#7f7f7f`), labelled with the id and category, with a red outline once a ticket is past its SLA, showing at most 30 cards plus "+k more". On the right, an agent desk grid: each desk shows the agent name, a status pill and the current ticket card with a progress bar. At the bottom, a "Done" tray count.
  - **Motion:** cards are absolutely positioned and keyed by ticket id; position changes animate with a CSS `transition: transform 300ms`. A card moving from the queue to a desk animates between their positions. Motion is turned off when speed is above 30 simulated min/s (R20).
  - **Controls:** ⏮ reset, ◀ step back, ▶/⏸ play, ▶| step forward, speed select (1, 5, 15, 30, 60 simulated min/s), and a range slider over event indices. Playback advances simulated time with `requestAnimationFrame` and applies the latest state whose `t` ≤ the clock.
  - **Tooltip:** hovering on a card shows id, urgency, category, arrival, wait, agent and breach.
  - **Failed runs:** if `DATA.meta.failed`, show a red banner with `DATA.meta.error` above the view.

- [ ] **Step 5: Run the tests to verify they pass.** Run: `.venv/bin/python -m pytest tests/test_queue_view.py -v`. Expected: PASS.

- [ ] **Step 6: Check the player in a browser.** Write a payload file: `.venv/bin/python -c "from engine.models import *; from engine.simulator import simulate; from algorithms.fifo import FIFO; from data.generator import preset_normal_2; from ui.queue_view import *; open('/tmp/nimbus_player.html','w').write(render_html(build_payload(simulate(preset_normal_2(), FIFO(DEFAULT_SLA), SimSettings()), DEFAULT_SLA)))"`. Open `file:///tmp/nimbus_player.html` in the built-in browser and check: play moves cards; step back restores the previous state; the slider jumps; breaks show "On break"; the console shows no errors.

- [ ] **Step 7: Commit** — `git add ui tests/test_queue_view.py && git commit -m "feat: HTML5 queue and agent player with event-log payload"`

---

### Task 14: Dashboard figures

**Files:**
- Create: `ui/dashboard.py`
- Test: `tests/test_dashboard.py`

**Interfaces:**
- Consumes: `SimResult` (Task 4), `Metrics` (Task 10), `SweepResult` (Task 12).
- Produces (each returns a `plotly.graph_objects.Figure`):
  - `fig_wait_by_urgency(m: Metrics)`: a box plot of `per_ticket` waits by urgency, in URGENCIES order, using the player's colours
  - `fig_queue_length(result: SimResult)`: a step line of queue length over time from QUEUE events
  - `fig_utilisation(m: Metrics)`: a bar per agent, plus a dashed line at 0.85
  - `fig_gantt(result: SimResult)`: a timeline per agent of busy bars (coloured by ticket urgency) and absence bars (grey, hatched)
  - `fig_compare_waits(rows: list)`: a grouped bar chart of average wait by urgency per algorithm. `rows` are `{"algorithm", "metrics": Metrics, "score", "grade"}`.
  - `fig_sweep(res: SweepResult, max_breach: float)`: a 3-row `plotly.subplots.make_subplots` with a shared x-axis (agents). Row 1 is breach rate, with a horizontal line at `max_breach` and markers at `min_agents`. Row 2 is average wait. Row 3 is utilisation. Each row has one trace per algorithm, so `len(fig.data) >= 3 × number of algorithms`.
  - `compare_table(rows: list) -> pandas.DataFrame`: one row per algorithm, sorted by score descending, with columns Algorithm, Score, Grade, Avg wait, Critical avg wait, Max Low wait, SLA breach %, Utilisation %, Unfinished, Avg decision ms

- [ ] **Step 1: Write the failing test** `tests/test_dashboard.py`. One test builds Normal 2 results for FIFO and Strict Priority, calls every function, and asserts each figure has `len(fig.data) >= 1`. It also asserts `compare_table(rows)` is sorted by Score descending and has exactly the 10 columns listed. A second test calls every figure function on an empty-dataset run and asserts that nothing raises.
- [ ] **Step 2: Run it to verify it fails.** Run: `.venv/bin/python -m pytest tests/test_dashboard.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `ui/dashboard.py`.
- [ ] **Step 4: Run it to verify it passes.** Run: `.venv/bin/python -m pytest tests/test_dashboard.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** — `git add ui/dashboard.py tests/test_dashboard.py && git commit -m "feat: plotly dashboard and comparison figures"`

---

### Task 15: Streamlit app

**Files:**
- Create: `app.py`, `.streamlit/config.toml` (`[server] headless = true`, `[browser] gatherUsageStats = false`)
- Test: `tests/test_app_smoke.py`

**Interfaces:**
- Consumes: everything above.
- Produces: the UI. `st.session_state` keys:
  - `dataset`: `Dataset` or `None`
  - `dataset_label`: str
  - `algos`, `plugin_errors`: from `discover_algorithms`
  - `params`: `{algo_name: {param: value}}`
  - `settings`: `{"skill_routing": bool, "sla": dict, "weights": dict, "max_breach": float}`. `max_breach` is a fraction (the UI shows %, default 5 → 0.05). These are the Config keys from Task 8.
  - `last_run`: `{"result", "metrics", "score", "grade", "subs", "html", "settings_key"}`. `settings_key` is a hash of (dataset_label, algorithm, params, skill_routing, sla, weights, max_breach).
  - `compare_rows`: the row shape from Task 14 (`{"algorithm", "metrics", "score", "grade"}`), successful runs only
  - `compare_errors`: `{algorithm: error}`
  - `sweep`: `SweepResult`
  - `pending_config`: a dict set by a loader and applied at the top of the next run
- Produces helper (in `app.py`): `run_algorithm(cls, params: dict, ds: Dataset, settings: dict) -> SimResult`. It constructs `cls(settings["sla"], **params)` and calls `simulate(ds, algo, SimSettings(settings["skill_routing"], dict(settings["sla"])))`. Any exception, including from the constructor, returns a `SimResult` with `failed=True`, `error="<Type>: <msg>"`, empty `outcomes`, `busy` and `absences`, and `end_time=0`.

- [ ] **Step 1: Write the failing smoke test** using `streamlit.testing.v1.AppTest`

```python
# tests/test_app_smoke.py
from streamlit.testing.v1 import AppTest
def test_app_loads_preset_and_runs():
    at = AppTest.from_file("app.py", default_timeout=60).run()
    assert not at.exception
    at.selectbox(key="preset_pick").select("Normal 1 — steady load").run()
    at.button(key="load_preset").click().run()
    at.button(key="run_sim").click().run()
    assert not at.exception and at.session_state["last_run"]["grade"] in "ABCDF"
    assert len(at.dataframe) >= 3          # performance, per-urgency, fitness tables
    at.button(key="run_compare").click().run()
    assert len(at.session_state["compare_rows"]) >= 5
    at.slider(key="max_agents").set_value(3).run()
    at.button(key="run_sweep").click().run()
    assert not at.exception and 0 < at.session_state["settings"]["max_breach"] < 1
```

- [ ] **Step 2: Run it to verify it fails.** Run: `.venv/bin/python -m pytest tests/test_app_smoke.py -v`. Expected: FAIL (no `app.py`).

- [ ] **Step 3: Implement `app.py`.** `st.set_page_config(page_title="NimbusDesk Queue Simulator", layout="wide")`.
  - **Sidebar:** "Reload algorithms" button (re-runs `discover_algorithms`, with `PluginError`s shown in `st.sidebar.error`); skill routing toggle; four SLA number inputs; six weight sliders; max breach % input (default 5).
  - **Data tab:** three sub-sections.
    - (1) Preset `selectbox(key="preset_pick")` + `button("Load preset", key="load_preset")`, plus a list of files in `data/samples/*.xlsx` with a load button each.
    - (2) Generate: a form with every `GenParams` field.
    - (3) Import Kaggle day: shown only if `KAGGLE_CSV` exists, otherwise an info line with the download command. It has a date picker limited to `list_days`, defaulting to `typical_day`, an agents number input and an Import button.
    - (4) Upload `.xlsx` with `file_uploader`, then `load_workbook`. The `ValidationReport` errors go in `st.error` as a bulleted list, warnings in `st.warning`.
    - Below: a dataset summary (ticket count per urgency, agents, events), a `st.dataframe` preview of each sheet, and a "Download as Excel" `st.download_button` (`save_workbook` to a `BytesIO`). Loading a dataset copies its `config` SLA, routing and weights into the sidebar settings (R16).
  - **Simulate tab:** algorithm selectbox (with its description shown); parameter inputs built from `params` (`number_input` with min, max, default); `button("Run", key="run_sim")`. After a run: if `failed`, `st.error(result.error)`. Otherwise show `render_queue_view(last_run["html"])`, then a metrics row (`st.metric`: Score/Grade, Avg wait, Critical avg wait, SLA breach %, Utilisation, Unfinished), a subscores bar, and the four figures in two columns. Show the R21 banner when `settings_key` ≠ the current settings hash.
  - **Compare tab:** multiselect algorithms (default all), `button("Run comparison", key="run_compare")`, then `compare_table` (highlight the top row), `fig_compare_waits`, and the score per algorithm.
  - **Staffing tab:** multiselect algorithms, max agents slider (2–10, default 8), `button("Run sweep", key="run_sweep")`. Then `fig_sweep`, a sentence per algorithm ("Priority with Aging needs **3** agents" / "not met up to 8 agents — best is 8"), and an Erlang C box with its inputs (peak rate per hour, mean handle, target 80% within the Critical SLA), result and the explanatory caption from R19.
  - With no dataset loaded, the Simulate, Compare and Staffing tabs show `st.info("Load or generate a dataset in the Data tab first.")`.
  - **R16, loading:** every loader (preset, sample file, Generate, Kaggle, upload) sets `st.session_state["pending_config"] = ds.config` and calls `st.rerun()`. At the very top of `app.py`, before any sidebar widget is created, pop `pending_config` and copy any present `sla`, `skill_routing`, `weights` and `max_breach` values into `settings` and the sidebar widget keys. Never assign a widget's key after that widget has rendered in the same run.
  - **R16, saving:** the Download button calls `save_workbook(ds, buf, settings=st.session_state["settings"])`.
  - **Failures:** Simulate, Compare and Staffing always go through `run_algorithm` or `sweep`.
    - Simulate shows `st.error(result.error)` for a failed run.
    - Compare puts failed algorithms in `compare_errors`, shows each with `st.error`, and leaves them out of `compare_table`, `fig_compare_waits` and the scores.
    - Staffing shows `SweepResult.errors` with `st.error`.
  - **R10:** Compare and Staffing use `st.session_state["params"].get(name, {})` for each algorithm and show the parameters used in an `st.caption`.
  - **Parameter inputs:** cast by `ParamSpec.type` (`conv = int if spec.type == "int" else float`) for `min_value`, `max_value` and `value`; `step=1` for int; `key=f"param_{name}_{spec.name}"`.
  - **Metric tables** (`st.dataframe`) under the metric row:
    - (a) Performance: avg wait, max wait, avg turnaround, throughput per hour, utilisation, max and avg queue length, unfinished, never started.
    - (b) Per urgency, one row per urgency: count, avg and max wait, breach rate, Jain fairness.
    - (c) Fitness and cost: max Low wait, tickets over 240 min, urgency-weighted wait, avg decision ms, run seconds.
  - **R21:** at Run time, store `last_run["html"] = render_html(build_payload(result, settings["sla"]))` and render it on every rerun with `render_queue_view(last_run["html"])`, so changing the sidebar doesn't rebuild or restart the player. Show the "out of date — press Run" banner when `settings_key` differs from the current hash.
  - **Staffing slider:** `key="max_agents"`.

- [ ] **Step 4: Run the smoke test.** Run: `.venv/bin/python -m pytest tests/test_app_smoke.py -v`. Expected: PASS.

- [ ] **Step 5: Run the full suite.** Run: `.venv/bin/python -m pytest -q`. Expected: all PASS.

- [ ] **Step 6: Commit** — `git add app.py .streamlit tests/test_app_smoke.py && git commit -m "feat: Streamlit app with data, simulate, compare and staffing tabs"`

---

### Task 16: Demo workbooks, golden results, README and docs

**Files:**
- Create: `scripts/build_samples.py`, `data/samples/*.xlsx`, `tests/golden/baselines.json`, `tests/test_golden.py`, `README.md`, `docs/results_summary.md`
- Modify: `docs/ai_usage.md`

**Interfaces:**
- Consumes: `PRESETS`, `import_day`, `save_workbook`, `simulate`, `compute_metrics`, `fitness_score`.
- Produces: `data/samples/` holds `normal_1.xlsx`, `normal_2.xlsx`, `edge_all_on_break.xlsx`, `edge_critical_burst.xlsx`, `edge_starvation.xlsx`, `edge_no_skill.xlsx`, `edge_quiet.xlsx`, and `kaggle_typical_day.xlsx` (only when the CSV exists).

- [ ] **Step 1: Write `scripts/build_samples.py`.** It saves every preset (and the Kaggle typical day) to `data/samples/`, then runs each of the 5 built-ins on each sample with default settings. It writes `tests/golden/baselines.json` as `{sample: {algorithm: {"score", "breach_rate", "max_low_wait", "critical_avg_wait", "tc01_wait"}}}`, with values rounded to 3 decimals. `tc01_wait` is the wait of ticket `TC01`, or `null` if it doesn't exist. Golden runs use default `SimSettings()` and `DEFAULT_SLA`. The script starts with `sys.path.insert(0, str(Path(__file__).resolve().parents[1]))`, so it can also run as a plain file.
  Run: `.venv/bin/python -m scripts.build_samples`. Expected: the 7 or 8 `.xlsx` files and the JSON exist.

- [ ] **Step 2: Write `tests/test_golden.py`**

```python
import json, pytest
from pathlib import Path
from data.excel_io import load_workbook
from engine.models import SimSettings, DEFAULT_SLA   # golden runs use default settings, ignoring any Config overrides
from engine.simulator import simulate
from metrics.metrics import compute_metrics
from metrics.scoring import fitness_score
from algorithms.registry import discover_algorithms

GOLD = json.loads(Path("tests/golden/baselines.json").read_text())
ALGOS = discover_algorithms()[0]

@pytest.mark.parametrize("sample", sorted(GOLD))
def test_baselines_unchanged(sample):
    ds, rep = load_workbook(Path("data/samples") / f"{sample}.xlsx"); assert rep.ok
    for name, exp in GOLD[sample].items():
        m = compute_metrics(simulate(ds, ALGOS[name](DEFAULT_SLA), SimSettings()), DEFAULT_SLA)
        assert round(fitness_score(m, DEFAULT_SLA)[0], 3) == exp["score"], (sample, name)

def test_story_starvation():   # R23: the starvation flood separates Strict Priority from Aging
    g = GOLD["edge_starvation"]
    assert g["Strict Priority"]["max_low_wait"] > g["Priority with Aging"]["max_low_wait"]

def test_story_all_on_break():   # TC01 arrives at 120 while every agent is on break until 140
    assert GOLD["edge_all_on_break"]["FIFO"]["tc01_wait"] >= 15
```

Run: `.venv/bin/python -m pytest tests/test_golden.py -v`. Expected: PASS. If `test_story_starvation` fails, the preset doesn't show starvation: retune `preset_edge_starvation` (Task 7), rebuild the samples, and re-run. Don't change the assertion.

- [ ] **Step 3: Write `README.md`.** Sections: What it is; Quick start (`python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -r requirements.txt`, `streamlit run app.py`); Getting the Kaggle CSV (the `curl -L -o archive.zip https://www.kaggle.com/api/v1/datasets/download/ahsanneural/synthetic-it-support-tickets` command plus unzip into `data/raw/kaggle_it_support_tickets/`); Using the app (the four tabs); Excel format (the sheets and columns table); Algorithms (the 5 built-ins, one line each, linked to `docs/algorithms/`); Writing your own algorithm (link to `docs/plugin_guide.md`); Metrics and score (definitions from Tasks 10–11, the default weights and grade bands); Staffing sweep and Erlang C; Assumptions (link); Running tests (`pytest`); Credits (Kaggle CC BY 4.0 credit, AI usage link).

- [ ] **Step 4: Write `docs/results_summary.md`.** A table of every sample × algorithm (score, grade, breach %, Critical avg wait, max Low wait) from `baselines.json`, plus the staffing sweep minimums for Normal 1 and Normal 2 (run `sweep` with `max_agents=8`) and the Erlang C estimate. Add 3 bullet takeaways.

- [ ] **Step 5: Add rows to `docs/ai_usage.md`** for each task Claude implemented (framework, built-ins, plugin kit, data, metrics, UI, samples, docs).

- [ ] **Step 6: Run the full suite.** Run: `.venv/bin/python -m pytest -q`. Expected: all PASS.

- [ ] **Step 7: Commit** — `git add scripts data/samples tests/golden tests/test_golden.py README.md docs && git commit -m "feat: demo workbooks, golden baseline results, README and results summary"`

---

### Task 17: End-to-end verification in the real app

**Files:**
- Create: `.claude/launch.json` (name `nimbusdesk`, runtimeExecutable `.venv/bin/streamlit`, runtimeArgs `["run", "app.py", "--server.port", "8501"]`, port 8501)
- Create: `docs/screenshots/*.png` (for the slides)

- [ ] **Step 1: Start the app** with the preview tool (`nimbusdesk`). Expected: the page loads with no exception in the server logs.
- [ ] **Step 2: Walk through the demo flow.** Data → load "Normal 1" → Simulate with FIFO → play the animation for about 10 seconds, step back twice, drag the slider → check that the dashboard renders. Then Normal 2 with Priority with Aging (agents show "On break"). Then "Edge — starvation flood" in Compare with all algorithms (Strict Priority has a high max Low wait). Then Staffing on Normal 1 (minimum agents shown, plus the Erlang C box). Then upload a deliberately broken workbook (validation errors listed, no crash). Then copy `_template.py` to `algorithms/zz_check.py` with methods that return `None`, press Reload (it appears in the list), and delete it afterwards.
- [ ] **Step 3: Check the console and the logs.** Use `read_console_messages` with onlyErrors and the server logs. Expected: no errors.
- [ ] **Step 4: Take screenshots** of the animation, dashboard, comparison and staffing views into `docs/screenshots/`. Also screenshot each Plotly chart (wait by urgency, queue length, utilisation, Gantt, compare waits, staffing sweep) into `docs/charts/*.png` (R25 static chart images). Use the preview tool's screenshot or zoom, not `fig.write_image`, which needs kaleido.
- [ ] **Step 5: Hand the recording over to the team (R26).** Add a "Backup recording" note to `docs/results_summary.md`: the team records the Step 2 demo flow with macOS Cmd+Shift+5 on day 3 and keeps it outside git. Add it as a team row in `docs/ai_usage.md`.
- [ ] **Step 6: Run the final full suite.** Run: `.venv/bin/python -m pytest -q`. Expected: all PASS.
- [ ] **Step 7: Commit** — `git add .claude/launch.json docs/screenshots docs/charts docs/results_summary.md docs/ai_usage.md && git commit -m "chore: launch config, demo screenshots and chart images"`
