"""Save a Dataset to an Excel workbook, and load and validate one (spec section 5.1)."""
from __future__ import annotations

import datetime as dt
import json
import math
import numbers
import re
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from engine.models import CATEGORIES, URGENCIES, Agent, AgentEvent, Dataset, Ticket

TICKET_COLUMNS = ("ticket_id", "arrival_time", "urgency", "category", "handle_time", "source", "description")
AGENT_COLUMNS = ("agent_id", "name", "skills", "shift_start", "shift_end")
EVENT_COLUMNS = ("agent_id", "event_type", "start_time", "end_time")
CONFIG_COLUMNS = ("key", "value")

REQUIRED_TICKET_COLUMNS = ("ticket_id", "arrival_time", "urgency", "category", "handle_time")
REQUIRED_AGENT_COLUMNS = ("agent_id", "name", "skills", "shift_start", "shift_end")
REQUIRED_EVENT_COLUMNS = ("agent_id", "event_type", "start_time")

EVENT_TYPES = ("break", "logoff")
CONFIG_SETTINGS_KEYS = ("sla", "skill_routing", "weights", "max_breach")
WEIGHT_KEYS = ("critical_response", "sla_compliance", "starvation", "fairness", "throughput", "utilisation")

_CLOCK = re.compile(r"^(\d+):(\d{1,2})(?::(\d{1,2}))?$")
# Excel serial 1 is 1900-01-01 (openpyxl); serials 1..59 sit before Excel's phantom 1900-02-29.
_EXCEL_EPOCH = dt.datetime(1899, 12, 31)
_EXCEL_DURATION_LIMIT = dt.datetime(1900, 3, 1)


@dataclass
class ValidationReport:
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


# --------------------------------------------------------------------------- time parsing


def _is_number(v) -> bool:
    return isinstance(v, numbers.Real) and not isinstance(v, bool)


def parse_time(value) -> float:
    """Minutes as a float rounded to 0.1, from any of the forms an Excel cell can hold."""
    if value is None:
        raise ValueError("missing time")
    if isinstance(value, dt.timedelta):
        minutes = value.total_seconds() / 60
    elif isinstance(value, dt.datetime):
        if value < _EXCEL_DURATION_LIMIT:
            # A time cell of 24:00 or more (e.g. a shift ending at 24:00) is read back as a date
            # in Excel's 1900 epoch; count its whole days instead of dropping them.
            minutes = (value - _EXCEL_EPOCH).total_seconds() / 60
        else:
            minutes = value.hour * 60 + value.minute + (value.second + value.microsecond / 1e6) / 60
    elif isinstance(value, dt.time):
        minutes = value.hour * 60 + value.minute + (value.second + value.microsecond / 1e6) / 60
    elif _is_number(value):
        minutes = float(value)
        if not math.isfinite(minutes):
            raise ValueError("missing time")
    elif isinstance(value, str):
        text = value.strip()
        match = _CLOCK.match(text)
        if match:
            h, m, s = int(match.group(1)), int(match.group(2)), int(match.group(3) or 0)
            if m >= 60 or s >= 60:
                raise ValueError(f"invalid time {value!r}")
            minutes = h * 60 + m + s / 60
        else:
            try:
                minutes = float(text)
            except ValueError:
                raise ValueError(f"invalid time {value!r}") from None
            if not math.isfinite(minutes):
                raise ValueError("missing time")
    else:
        raise ValueError(f"invalid time {value!r}")
    return round(minutes, 1)


# --------------------------------------------------------------------------- save


def _config_cell(value):
    if isinstance(value, (dict, list, tuple, bool)):
        return json.dumps(value)
    return value


def save_workbook(ds: Dataset, path, settings: Optional[dict] = None) -> None:
    """Write `ds` (plus optional run settings in Config) to `path`, a path or binary file-like."""
    tickets = pd.DataFrame(
        [[t.ticket_id, t.arrival_time, t.urgency, t.category, t.handle_time, t.source, t.description]
         for t in ds.tickets],
        columns=list(TICKET_COLUMNS),
    )
    agents = pd.DataFrame(
        [[a.agent_id, a.name, ",".join(sorted(a.skills)), a.shift_start, a.shift_end] for a in ds.agents],
        columns=list(AGENT_COLUMNS),
    )
    events = pd.DataFrame(
        [[e.agent_id, e.event_type, e.start_time, e.end_time] for e in ds.events],
        columns=list(EVENT_COLUMNS),
    )
    config_items = {**ds.config, **(settings or {})}
    config = pd.DataFrame(
        [[str(k), _config_cell(v)] for k, v in config_items.items()], columns=list(CONFIG_COLUMNS), dtype=object
    )
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        tickets.to_excel(writer, sheet_name="Tickets", index=False)
        agents.to_excel(writer, sheet_name="Agents", index=False)
        events.to_excel(writer, sheet_name="AgentEvents", index=False)
        config.to_excel(writer, sheet_name="Config", index=False)


# --------------------------------------------------------------------------- load helpers


def _blank_to_none(v):
    if isinstance(v, str):
        return None if not v.strip() else v
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):  # list-like cells
        pass
    return v.item() if hasattr(v, "item") and not isinstance(v, (dt.datetime, dt.timedelta)) else v


def _as_id(v) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _sheet_rows(df: pd.DataFrame) -> list:
    """(excel_row_number, {column: value}) for each non-blank row; headers trimmed and lower-cased."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    rows = []
    for idx, raw in zip(df.index, df.to_dict("records")):
        row = {k: _blank_to_none(v) for k, v in raw.items()}
        if all(v is None for v in row.values()):
            continue
        rows.append((int(idx) + 2, row))
    return rows


def _columns(df: pd.DataFrame) -> set:
    return {str(c).strip().lower() for c in df.columns}


class _RowReader:
    """Reads one row's cells, appending errors that name the sheet, row and column."""

    def __init__(self, sheet: str, row_no: int, row: dict, report: ValidationReport):
        self.sheet, self.row_no, self.row, self.report = sheet, row_no, row, report
        self.failed = False

    def error(self, column: str, message: str) -> None:
        self.report.errors.append(f"{self.sheet} row {self.row_no}, column '{column}': {message}")
        self.failed = True

    def required(self, column: str):
        v = self.row.get(column)
        if v is None:
            self.error(column, "missing value")
        return v

    def time(self, column: str, allow_blank: bool = False) -> Optional[float]:
        v = self.row.get(column)
        if v is None:
            if not allow_blank:
                self.error(column, "missing value")
            return None
        try:
            minutes = parse_time(v)
        except ValueError:
            self.error(column, f"could not parse time {v!r}")
            return None
        if minutes < 0:
            self.error(column, f"negative time {minutes}")
            return None
        return minutes


def _parse_tickets(df: pd.DataFrame, report: ValidationReport) -> list:
    tickets, seen = [], set()
    for row_no, row in _sheet_rows(df):
        r = _RowReader("Tickets", row_no, row, report)
        raw_id = r.required("ticket_id")
        tid = _as_id(raw_id) if raw_id is not None else None
        if tid is not None:
            if tid in seen:
                r.error("ticket_id", f"duplicate ticket_id {tid!r}")
            seen.add(tid)
        arrival = r.time("arrival_time")
        urgency = r.required("urgency")
        if urgency is not None:
            urgency = str(urgency).strip().title()
            if urgency not in URGENCIES:
                r.error("urgency", f"unknown urgency {row['urgency']!r} (expected one of {', '.join(URGENCIES)})")
        category = r.required("category")
        if category is not None:
            category = str(category).strip().lower()
            if category not in CATEGORIES:
                r.error("category", f"unknown category {row['category']!r} (expected one of {', '.join(CATEGORIES)})")
        handle = r.required("handle_time")
        if handle is not None:
            try:
                handle = parse_time(handle)
            except ValueError:
                r.error("handle_time", f"could not parse handle time {row['handle_time']!r}")
            else:
                if handle <= 0:
                    r.error("handle_time", f"handle_time must be greater than 0 (got {handle})")
        if r.failed:
            continue
        source = row.get("source")
        description = row.get("description")
        tickets.append(
            Ticket(
                tid, arrival, urgency, category, handle,
                source=str(source).strip() if source is not None else "generated",
                description=str(description) if description is not None else "",
            )
        )
    return tickets


def _parse_agents(df: pd.DataFrame, report: ValidationReport) -> list:
    agents, seen = [], set()
    for row_no, row in _sheet_rows(df):
        r = _RowReader("Agents", row_no, row, report)
        raw_id = r.required("agent_id")
        aid = _as_id(raw_id) if raw_id is not None else None
        if aid is not None:
            if aid in seen:
                r.error("agent_id", f"duplicate agent_id {aid!r}")
            seen.add(aid)
        raw_skills = r.required("skills")
        skills = frozenset()
        if raw_skills is not None:
            skills = frozenset(s.strip().lower() for s in str(raw_skills).split(",") if s.strip())
            if not skills:
                r.error("skills", "missing value")
            unknown = sorted(skills - set(CATEGORIES) - {"*"})
            if unknown:  # a typo such as "billing" would silently leave the agent unable to help
                report.warnings.append(
                    f"Agents row {row_no}: unknown skill(s) {', '.join(repr(s) for s in unknown)} "
                    f"(expected '*' or any of {', '.join(CATEGORIES)})")
        start = r.time("shift_start")
        end = r.time("shift_end")
        if start is not None and end is not None and end <= start:
            r.error("shift_end", f"shift_end ({end}) must be after shift_start ({start})")
        if r.failed:
            continue
        name = row.get("name")
        agents.append(Agent(aid, _as_id(name) if name is not None else aid, skills, start, end))
    return agents


def _parse_events(df: pd.DataFrame, agent_ids: set, report: ValidationReport) -> list:
    events = []
    for row_no, row in _sheet_rows(df):
        r = _RowReader("AgentEvents", row_no, row, report)
        raw_id = r.required("agent_id")
        aid = _as_id(raw_id) if raw_id is not None else None
        if aid is not None and aid not in agent_ids:
            r.error("agent_id", f"event names unknown agent {aid!r}")
        etype = r.required("event_type")
        if etype is not None:
            etype = str(etype).strip().lower()
            if etype not in EVENT_TYPES:
                r.error("event_type", f"unknown event_type {row['event_type']!r} (expected break or logoff)")
        start = r.time("start_time")
        end = r.time("end_time", allow_blank=(etype == "logoff"))
        if start is not None and end is not None and end <= start:
            r.error("end_time", f"end_time ({end}) must be after start_time ({start})")
        if r.failed:
            continue
        events.append(AgentEvent(aid, etype, start, end))
    return events


def _event_warnings(agents: list, events: list, report: ValidationReport) -> None:
    by_agent = {a.agent_id: a for a in agents}
    for aid, agent in by_agent.items():
        mine = sorted((e for e in events if e.agent_id == aid), key=lambda e: e.start_time)
        for prev, nxt in zip(mine, mine[1:]):
            prev_end = math.inf if prev.end_time is None else prev.end_time
            if nxt.start_time < prev_end:
                report.warnings.append(
                    f"Agent {aid}: {nxt.event_type} at {nxt.start_time} overlaps "
                    f"{prev.event_type} at {prev.start_time}"
                )
        for e in mine:
            last = e.start_time if e.end_time is None else e.end_time
            if e.start_time < agent.shift_start or last > agent.shift_end:
                report.warnings.append(
                    f"Agent {aid}: {e.event_type} {e.start_time}-{e.end_time} is outside the shift "
                    f"{agent.shift_start}-{agent.shift_end}"
                )


def _decode_config_value(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _valid_sla(v) -> bool:
    return (
        isinstance(v, dict)
        and set(v) == set(URGENCIES)
        and all(_is_number(x) and math.isfinite(x) and x >= 0 for x in v.values())
    )


def _valid_weights(v) -> bool:
    return (
        isinstance(v, dict)
        and set(v) == set(WEIGHT_KEYS)
        and all(_is_number(x) and math.isfinite(x) for x in v.values())
    )


def _parse_config(df: pd.DataFrame, report: ValidationReport) -> dict:
    missing = [c for c in CONFIG_COLUMNS if c not in _columns(df)]
    if missing:
        report.warnings.append(f"Config sheet ignored: missing column(s) {', '.join(missing)}")
        return {}
    config = {}
    for _, row in _sheet_rows(df):
        if row.get("key") is None:
            continue
        config[str(row["key"]).strip()] = _decode_config_value(row.get("value"))
    for key, check, what in (("sla", _valid_sla, "the 4 urgencies mapped to non-negative numbers"),
                             ("weights", _valid_weights, f"exactly the keys {', '.join(WEIGHT_KEYS)} mapped to numbers")):
        if key in config and not check(config[key]):
            report.warnings.append(f"Config '{key}' ignored: expected {what}")
            del config[key]
    return config


def _find_sheet(sheets: dict, name: str):
    for sheet_name, df in sheets.items():
        if str(sheet_name).strip().lower() == name.lower():
            return df
    return None


def _check_columns(df: pd.DataFrame, sheet: str, required: tuple, report: ValidationReport) -> bool:
    present = _columns(df)
    missing = [c for c in required if c not in present]
    for c in missing:
        report.errors.append(f"{sheet} sheet: missing required column '{c}'")
    return not missing


# --------------------------------------------------------------------------- load


def _load(path, report: ValidationReport) -> Optional[Dataset]:
    sheets = pd.read_excel(path, sheet_name=None, dtype=object)
    tickets_df = _find_sheet(sheets, "Tickets")
    agents_df = _find_sheet(sheets, "Agents")
    events_df = _find_sheet(sheets, "AgentEvents")
    config_df = _find_sheet(sheets, "Config")
    if tickets_df is None:
        report.errors.append("Missing required sheet 'Tickets'")
    if agents_df is None:
        report.errors.append("Missing required sheet 'Agents'")

    tickets = agents = None
    agents_complete = False
    if tickets_df is not None and _check_columns(tickets_df, "Tickets", REQUIRED_TICKET_COLUMNS, report):
        tickets = _parse_tickets(tickets_df, report)
    if agents_df is not None and _check_columns(agents_df, "Agents", REQUIRED_AGENT_COLUMNS, report):
        errors_before = len(report.errors)
        agents = _parse_agents(agents_df, report)
        agents_complete = len(report.errors) == errors_before
    events = []
    if events_df is not None and _check_columns(events_df, "AgentEvents", REQUIRED_EVENT_COLUMNS, report):
        known = {a.agent_id for a in agents} if agents is not None else set()
        if agents is None:  # agents could not be read; do not report every event as unknown
            known = {_as_id(r["agent_id"]) for _, r in _sheet_rows(events_df) if r.get("agent_id") is not None}
        events = _parse_events(events_df, known, report)
    config = _parse_config(config_df, report) if config_df is not None else {}

    if agents is not None:
        _event_warnings(agents, events, report)
        if tickets is not None and agents_complete:  # a rejected agent row would give false alarms
            for cat in sorted({t.category for t in tickets}):
                if not any(a.can_handle(cat) for a in agents):
                    report.warnings.append(f"No agent has the skill for category '{cat}'")

    if not report.ok:
        return None
    return Dataset(tickets, agents, events, config)


def load_workbook(path) -> tuple:
    """Read and validate a workbook. Returns (Dataset or None, ValidationReport); never raises."""
    report = ValidationReport()
    try:
        ds = _load(path, report)
    except Exception as exc:  # noqa: BLE001 - any failure must become an error message, not a crash
        report.errors.append(f"Could not read workbook: {exc}")
        return None, report
    return ds, report
