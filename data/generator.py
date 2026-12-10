"""Seeded synthetic data generator, roster helpers and the demo presets."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

import numpy as np

from engine.models import CATEGORIES, URGENCIES, Agent, AgentEvent, Dataset, Ticket

HANDLE_TIME_MEAN: dict = {
    "how_to": 10,
    "account_access": 15,
    "performance": 35,
    "feature_request": 12,
    "bug": 45,
    "billing_problem": 20,
    "security_concern": 30,
    "other": 15,
}
HANDLE_SIGMA = 0.35
ARRIVAL_PATTERNS = ("steady", "bursty", "peak")


def draw_handle_time(category: str, rng) -> float:
    """Lognormal with the category mean, clipped to [2, 3 x mean], rounded to 0.1."""
    mean = HANDLE_TIME_MEAN[category]
    mu = np.log(mean) - HANDLE_SIGMA ** 2 / 2  # so the distribution's mean is `mean`
    value = float(rng.lognormal(mu, HANDLE_SIGMA))
    return round(min(max(value, 2.0), 3.0 * mean), 1)


def make_breaks(agents: list, breaks_per_agent: int, break_len: float) -> list:
    """Staggered breaks: agent i's break j starts at s + L*(j+1) + (i - (n-1)/2) * break_len."""
    n = len(agents)
    events = []
    for i, a in enumerate(agents):
        s, e = a.shift_start, a.shift_end
        gap = (e - s) / (breaks_per_agent + 1)
        for j in range(breaks_per_agent):
            start = s + gap * (j + 1) + (i - (n - 1) / 2) * break_len
            start = min(max(start, s), e)
            end = min(start + break_len, e)
            start, end = round(start, 1), round(end, 1)
            if end <= start:
                # With many agents the stagger can push a break past the shift end. A zero-length
                # break does nothing in the simulation, and the workbook loader rejects it.
                continue
            events.append(AgentEvent(a.agent_id, "break", start, end))
    return events


def make_roster(
    n_agents: int, start: float, end: float, breaks_per_agent: int = 0, break_len: float = 15.0
) -> tuple:
    agents = [
        Agent(f"A{i + 1}", f"Agent {i + 1}", frozenset({"*"}), float(start), float(end))
        for i in range(n_agents)
    ]
    return agents, make_breaks(agents, breaks_per_agent, break_len)


def _default_urgency_mix() -> dict:
    return {"Critical": 0.05, "High": 0.20, "Medium": 0.35, "Low": 0.40}


@dataclass
class GenParams:
    n_tickets: int = 60
    day_length: float = 480
    n_agents: int = 3
    arrival_pattern: str = "steady"  # "steady", "bursty" or "peak"
    urgency_mix: dict = field(default_factory=_default_urgency_mix)
    category_mix: Optional[dict] = None
    breaks_per_agent: int = 0
    break_len: float = 15.0
    partial_skills: bool = False
    seed: int = 42


def _weights(keys: tuple, mix: Optional[dict]) -> np.ndarray:
    """Normalised weights over `keys`; a key missing from `mix` gets weight 0."""
    if mix is None:
        return np.full(len(keys), 1.0 / len(keys))
    w = np.array([float(mix.get(k, 0.0)) for k in keys])
    if w.sum() <= 0:
        raise ValueError("mix weights must sum to more than 0")
    return w / w.sum()


def _arrivals(p: GenParams, rng) -> np.ndarray:
    n, day = p.n_tickets, float(p.day_length)
    if p.arrival_pattern == "steady":
        times = rng.uniform(0, 0.9 * day, n)
    elif p.arrival_pattern == "peak":
        centres = np.where(rng.random(n) < 0.5, 0.25 * day, 0.65 * day)
        times = rng.normal(centres, 0.08 * day)
    elif p.arrival_pattern == "bursty":
        centres = np.sort(rng.uniform(0, 0.9 * day, 4))
        sizes = [n // 4 + (1 if k < n % 4 else 0) for k in range(4)]
        times = np.concatenate(
            [c + np.cumsum(rng.exponential(2.0, size)) for c, size in zip(centres, sizes)]
        )
    else:
        raise ValueError(f"unknown arrival_pattern {p.arrival_pattern!r}; use one of {ARRIVAL_PATTERNS}")
    times = np.round(np.clip(times, 0.0, day), 1)
    return np.sort(np.minimum(times, day - 0.1))


def _partial_skills(i: int) -> frozenset:
    """5 of the 8 categories: how_to and other, plus 3 of the rest in rotation."""
    rest = [c for c in CATEGORIES if c not in ("how_to", "other")]
    picked = {rest[(3 * i + k) % len(rest)] for k in range(3)}
    return frozenset({"how_to", "other"} | picked)


def generate(p: GenParams) -> Dataset:
    rng = np.random.default_rng(p.seed)
    arrivals = _arrivals(p, rng)
    urgencies = rng.choice(len(URGENCIES), size=p.n_tickets, p=_weights(URGENCIES, p.urgency_mix))
    categories = rng.choice(len(CATEGORIES), size=p.n_tickets, p=_weights(CATEGORIES, p.category_mix))
    tickets = []
    for k in range(p.n_tickets):
        cat = CATEGORIES[int(categories[k])]
        tickets.append(
            Ticket(f"T{k + 1:03d}", float(arrivals[k]), URGENCIES[int(urgencies[k])], cat, draw_handle_time(cat, rng))
        )
    agents, events = make_roster(p.n_agents, 0.0, float(p.day_length), p.breaks_per_agent, p.break_len)
    if p.partial_skills:
        agents = [dataclasses.replace(a, skills=_partial_skills(i)) for i, a in enumerate(agents)]
    config = dataclasses.asdict(p)
    config["source"] = "generated"
    return Dataset(tickets, agents, events, config)


# --------------------------------------------------------------------------- presets

NORMAL_1_TICKETS = 52
NORMAL_1_SEED = 120


def _with_preset(ds: Dataset, name: str, **extra) -> Dataset:
    ds.config = {**ds.config, **extra, "preset": name,
                 "n_tickets": len(ds.tickets), "n_agents": len(ds.agents)}
    return ds


def _by_arrival(tickets: list) -> list:
    return sorted(tickets, key=lambda t: (t.arrival_time, t.ticket_id))


def preset_normal_1() -> Dataset:
    ds = generate(GenParams(n_tickets=NORMAL_1_TICKETS, n_agents=3, seed=NORMAL_1_SEED))
    return _with_preset(ds, "Normal 1 — steady load")


def preset_normal_2() -> Dataset:
    ds = preset_normal_1()
    ds.events = make_breaks(ds.agents, 2, 15.0)
    return _with_preset(ds, "Normal 2 — with breaks", breaks_per_agent=2, break_len=15.0)


def preset_edge_all_on_break() -> Dataset:
    base = preset_normal_1()
    calm = [t for t in base.tickets if t.urgency != "Critical"][:40]
    tc01 = Ticket("TC01", 120.0, "Critical", "how_to", 10.0)
    events = [AgentEvent(a.agent_id, "break", 110.0, 140.0) for a in base.agents]
    ds = Dataset(_by_arrival(calm + [tc01]), base.agents, events, base.config)
    return _with_preset(ds, "Edge — all agents on break", breaks_per_agent=1, break_len=30.0)


def preset_edge_critical_burst() -> Dataset:
    base = generate(GenParams(n_tickets=30, n_agents=3, seed=202))
    rng = np.random.default_rng(203)
    burst = []
    for k in range(8):
        cat = CATEGORIES[int(rng.integers(len(CATEGORIES)))]
        burst.append(Ticket(f"TB{k + 1:02d}", 100.0 + k, "Critical", cat, draw_handle_time(cat, rng)))
    # A backlog of long Low/Medium tickets just before the burst, so some are still waiting at
    # t=100: FIFO serves them first, urgency-aware algorithms jump the Criticals ahead.
    rng_pre = np.random.default_rng(204)
    backlog = []
    for k in range(7):
        cat = CATEGORIES[int(rng_pre.integers(len(CATEGORIES)))]
        urgency = "Medium" if rng_pre.random() < 0.5 else "Low"
        arrival = round(float(rng_pre.uniform(94.0, 99.0)), 1)
        backlog.append(Ticket(f"TP{k + 1:02d}", arrival, urgency, cat, round(float(rng_pre.uniform(20.0, 30.0)), 1)))
    ds = Dataset(_by_arrival(base.tickets + backlog + burst), base.agents, base.events, base.config)
    return _with_preset(ds, "Edge — Critical burst")


def preset_edge_starvation() -> Dataset:
    rng = np.random.default_rng(303)
    tickets = []
    for k in range(15):
        tickets.append(Ticket(f"TL{k + 1:02d}", float(k), "Low", "how_to", round(float(rng.uniform(8, 12)), 1)))
    for k, t in enumerate(range(15, 401, 9)):
        urgency = "Critical" if rng.random() < 0.3 else "High"
        cat = CATEGORIES[int(rng.integers(len(CATEGORIES)))]
        tickets.append(Ticket(f"TH{k + 1:02d}", float(t), urgency, cat, round(float(rng.uniform(12, 18)), 1)))
    agents, events = make_roster(2, 0.0, 480.0)
    config = {"source": "generated", "seed": 303, "n_agents": 2, "day_length": 480}
    return _with_preset(Dataset(_by_arrival(tickets), agents, events, config), "Edge — starvation flood")


def preset_edge_no_skill() -> Dataset:
    mix = {c: 1 / 7 for c in CATEGORIES if c != "security_concern"}
    base = generate(GenParams(n_tickets=40, n_agents=3, category_mix=mix, seed=404))
    skills = frozenset(CATEGORIES) - {"security_concern"}
    agents = [dataclasses.replace(a, skills=skills) for a in base.agents]
    ts01 = Ticket("TS01", 60.0, "High", "security_concern", draw_handle_time("security_concern", np.random.default_rng(405)))
    ds = Dataset(_by_arrival(base.tickets + [ts01]), agents, base.events, base.config)
    return _with_preset(ds, "Edge — no agent has the skill")


def preset_edge_quiet() -> Dataset:
    ds = generate(GenParams(n_tickets=5, n_agents=3, seed=505))
    return _with_preset(ds, "Edge — quiet day")


PRESETS: Dict[str, Callable[[], Dataset]] = {
    "Normal 1 — steady load": preset_normal_1,
    "Normal 2 — with breaks": preset_normal_2,
    "Edge — all agents on break": preset_edge_all_on_break,
    "Edge — Critical burst": preset_edge_critical_burst,
    "Edge — starvation flood": preset_edge_starvation,
    "Edge — no agent has the skill": preset_edge_no_skill,
    "Edge — quiet day": preset_edge_quiet,
}
