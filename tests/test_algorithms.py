from __future__ import annotations

import pytest

from engine.models import DEFAULT_SLA
from algorithms.fifo import FIFO
from algorithms.strict_priority import StrictPriority
from algorithms.priority_aging import PriorityAging
from algorithms.sla_edf import SlaEdf
from algorithms.shortest_job_first import ShortestJobFirst
from tests.conftest import make_ticket, make_agent


def load(algo, tickets, now=0.0):
    for t in tickets:
        algo.add_ticket(t, now)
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
    bug_only = make_agent(skills=("bug",))
    assert a.next_ticket(bug_only, 60).ticket_id == "B"
    assert a.next_ticket(bug_only, 60) is None
    assert [t.ticket_id for t in a.queue_snapshot(60)] == ["S"]


# ---- regression tests for bugs found in the algorithm review -----------------------------

import subprocess
import sys
from pathlib import Path

from algorithms.base import PluginContractError
from algorithms.registry import discover_algorithms


@pytest.mark.parametrize("cls", [FIFO, StrictPriority, SlaEdf, ShortestJobFirst])
def test_equal_keys_do_not_crash_on_unorderable_tickets(cls):
    # Two different tickets whose sort keys tie exactly used to raise
    # "TypeError: '<' not supported between instances of 'Ticket' and 'Ticket'".
    a = cls(DEFAULT_SLA)
    a.add_ticket(make_ticket("X", 1, "Low", "bug", 5), 1)
    a.add_ticket(make_ticket("X", 1, "Low", "other", 5), 1)
    assert [t.category for t in a.queue_snapshot(1)] == ["bug", "other"]  # insertion order breaks the tie
    assert a.next_ticket(make_agent(), 1).category == "bug"


def test_heap_keeps_every_ticket_if_can_handle_raises():
    class Exploding:
        calls = 0

        def can_handle(self, category):
            Exploding.calls += 1
            if Exploding.calls == 2:
                raise RuntimeError("boom")
            return False

    a = load(ShortestJobFirst(DEFAULT_SLA), [make_ticket("T%d" % i, i, "Low", "bug", i + 1) for i in range(4)])
    with pytest.raises(RuntimeError):
        a.next_ticket(Exploding(), 10)
    assert sorted(t.ticket_id for t in a.queue_snapshot(10)) == ["T0", "T1", "T2", "T3"]


def test_aging_exact_tie_goes_to_higher_urgency_despite_float_noise():
    # rate 0.1: a Low that arrived at 0 and a High that arrived at 3000 have exactly equal
    # scores on paper at every later `now` (High = 300 + 0.1*(now-3000), Low = 0.1*now).
    # Raw floats differ by ~1e-13 (e.g. 300.66 vs 300.65999999999997) and used to hand
    # the tie to the Low ticket instead of the documented higher-urgency tie-break.
    for now in (3006.6, 3008.8, 3016.5, 3024.2):
        a = PriorityAging(DEFAULT_SLA, aging_rate=0.1)
        a.add_ticket(make_ticket("L", 0.0, "Low"), now)
        a.add_ticket(make_ticket("H", 3000.0, "High"), now)
        assert a.queue_snapshot(now)[0].ticket_id == "H", now
        assert a.next_ticket(make_agent(), now).ticket_id == "H", now


@pytest.mark.parametrize("bad", [-5, 999, None, "2", float("nan"), float("inf"), True])
def test_aging_rate_rejects_invalid_values(bad):
    with pytest.raises(PluginContractError):
        PriorityAging(DEFAULT_SLA, aging_rate=bad)


def test_unknown_parameter_name_rejected():
    with pytest.raises(PluginContractError):
        PriorityAging(DEFAULT_SLA, agingrate=9)  # typo must not be silently ignored
    with pytest.raises(PluginContractError):
        FIFO(DEFAULT_SLA, anything=1)


def test_valid_parameters_still_accepted_and_coerced():
    assert PriorityAging(DEFAULT_SLA, aging_rate=0).p["aging_rate"] == 0.0
    assert PriorityAging(DEFAULT_SLA, aging_rate=50).p["aging_rate"] == 50.0
    assert PriorityAging(DEFAULT_SLA).p == {"aging_rate": 2.0}


def test_discovery_does_not_depend_on_current_directory(tmp_path):
    root = Path(__file__).resolve().parents[1]
    code = ("import sys; sys.path.insert(0, %r); "
            "from algorithms.registry import discover_algorithms; "
            "a, e = discover_algorithms(); print(len(a), len(e))" % str(root))
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True)
    assert out.stdout.split() == ["5", "0"], out.stdout + out.stderr


@pytest.mark.parametrize("cls", [StrictPriority, SlaEdf, ShortestJobFirst])
def test_heap_snapshot_stays_sorted_through_adds_and_picks(cls):   # review fix: snapshot no longer re-sorts
    import random
    from engine.models import CATEGORIES, URGENCIES
    rnd = random.Random(1)
    a = cls(DEFAULT_SLA)
    for i in range(300):
        if rnd.random() < 0.6:
            a.add_ticket(make_ticket("T%03d" % i, rnd.randint(0, 50), rnd.choice(URGENCIES),
                                     rnd.choice(CATEGORIES), rnd.randint(1, 30)), i)
        else:
            a.next_ticket(make_agent(skills=rnd.sample(CATEGORIES, 2)), i)
        snap = a.queue_snapshot(i)
        assert snap == [item[2] for item in sorted(a._h, key=lambda item: (item[0], item[1]))]
