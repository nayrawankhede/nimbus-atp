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

def test_critical_burst_priority_beats_fifo_on_the_burst():   # final review Fix 10
    from data.generator import preset_edge_critical_burst
    from algorithms.strict_priority import StrictPriority
    ds = preset_edge_critical_burst()
    def burst_wait(algo):
        r = simulate(ds, algo, SimSettings())
        waits = [r.outcomes[t.ticket_id].start_time - t.arrival_time for t in ds.tickets if t.ticket_id.startswith("TB")]
        return sum(waits) / len(waits)
    assert burst_wait(StrictPriority(DEFAULT_SLA)) <= burst_wait(FIFO(DEFAULT_SLA)) - 5
    backlog = [t for t in ds.tickets if t.ticket_id.startswith("TP")]
    assert 6 <= len(backlog) <= 8 and all(t.urgency in ("Low", "Medium") for t in backlog)
def test_preset_config_counts_match_contents():
    for name, fn in PRESETS.items():
        ds = fn()
        assert ds.config["n_tickets"] == len(ds.tickets) and ds.config["n_agents"] == len(ds.agents), name


def test_breaks_never_zero_length():   # the stagger can push a break past the shift end
    from data.generator import make_roster
    for n in (1, 3, 10, 50):
        _, events = make_roster(n, 0.0, 480.0, 2, 15.0)
        assert all(e.end_time > e.start_time for e in events)
