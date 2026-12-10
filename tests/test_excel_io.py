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


def test_time_cells_at_or_past_24h(tmp_path):   # review fix: 24:00 was read as 0, 25:30 as 90
    import openpyxl
    assert parse_time(dt.datetime(1900, 1, 1, 0, 0)) == 1440        # Excel serial 1.0 = 24:00
    assert parse_time(dt.datetime(1900, 1, 1, 1, 30)) == 1530       # 25:30
    assert parse_time(dt.datetime(2024, 1, 31, 5, 14)) == 314        # a real timestamp keeps its time of day
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Tickets"
    ws.append(["ticket_id", "arrival_time", "urgency", "category", "handle_time"]); ws.append(["T1", 0.5, "Low", "how_to", 10])
    ag = wb.create_sheet("Agents"); ag.append(["agent_id", "name", "skills", "shift_start", "shift_end"])
    ag.append(["A1", "Ann", "*", 0.75, 1.0])                           # 18:00 to 24:00, typed as time cells
    for cell in ("B2",):
        ws[cell].number_format = "h:mm"
    for cell in ("D2", "E2"):
        ag[cell].number_format = "h:mm"
    p = tmp_path / "t.xlsx"; wb.save(p)
    ds, rep = load_workbook(p)
    assert rep.ok, rep.errors
    assert (ds.agents[0].shift_start, ds.agents[0].shift_end) == (1080, 1440) and ds.tickets[0].arrival_time == 720


def test_unknown_skill_warned(tmp_path):   # review fix: a typo such as "billing" was accepted silently
    p = tmp_path / "w.xlsx"
    write(p, [dict(ticket_id="T1", arrival_time=0, urgency="Low", category="billing_problem", handle_time=5)],
          [dict(agent_id="A1", name="Ann", skills="billing, bug", shift_start=0, shift_end=480)])
    ds, rep = load_workbook(p)
    assert rep.ok and any("unknown skill(s) 'billing'" in w for w in rep.warnings)
    assert ds.agents[0].skills == frozenset({"billing", "bug"})   # still loads, as before


def test_generated_day_with_many_agents_round_trips(tmp_path):   # review fix: zero-length breaks were rejected
    ds = generate(GenParams(n_tickets=50, n_agents=50, breaks_per_agent=1))
    p = tmp_path / "many.xlsx"; save_workbook(ds, p)
    back, rep = load_workbook(p)
    assert rep.ok, rep.errors[:3]
    assert back.events == ds.events
