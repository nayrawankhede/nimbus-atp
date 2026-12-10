"""NimbusDesk Queue Simulator: Streamlit app (Data, Simulate, Compare and Staffing tabs).

Run with: streamlit run app.py
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from algorithms.registry import discover_algorithms  # noqa: E402
from data.excel_io import WEIGHT_KEYS, load_workbook, save_workbook  # noqa: E402
from data.generator import ARRIVAL_PATTERNS, PRESETS, GenParams, generate  # noqa: E402
from data.kaggle_import import KAGGLE_CSV, KAGGLE_CREDIT, import_day, list_days, load_kaggle_csv, typical_day  # noqa: E402
from engine.event_log import SimResult  # noqa: E402
from engine.models import CATEGORIES, DEFAULT_SLA, URGENCIES, Dataset, SimSettings  # noqa: E402
from engine.simulator import simulate  # noqa: E402
from metrics.metrics import compute_metrics  # noqa: E402
from metrics.scoring import DEFAULT_WEIGHTS, fitness_score  # noqa: E402
from metrics.staffing import erlang_c_agents, peak_arrival_rate, sweep  # noqa: E402
from ui.dashboard import (  # noqa: E402
    compare_table,
    fig_compare_waits,
    fig_gantt,
    fig_queue_length,
    fig_sweep,
    fig_utilisation,
    fig_wait_by_urgency,
)
from ui.queue_view import build_payload, render_html, render_queue_view  # noqa: E402
from ui.themes import DEFAULT_THEME, THEMES, Theme, get_theme, streamlit_options, style_figure  # noqa: E402

ALGORITHMS_DIR = ROOT / "algorithms"
SAMPLES_DIR = ROOT / "data" / "samples"
KAGGLE_PATH = ROOT / KAGGLE_CSV
DEFAULT_MAX_BREACH_PCT = 5.0
NO_DATA_MSG = "Load or generate a dataset in the Data tab first."
WEIGHT_LABELS = {
    "critical_response": "Critical response",
    "sla_compliance": "SLA compliance",
    "starvation": "Starvation",
    "fairness": "Fairness",
    "throughput": "Throughput",
    "utilisation": "Utilisation",
}


# --------------------------------------------------------------------------- helpers (no Streamlit)


def run_algorithm(cls, params: dict, ds: Dataset, settings: dict) -> SimResult:
    """Build and run one algorithm; any exception (constructor included) becomes a failed SimResult."""
    sim_settings = SimSettings(bool(settings["skill_routing"]), dict(settings["sla"]))
    try:
        algo = cls(dict(settings["sla"]), **params)
        return simulate(ds, algo, sim_settings)
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - a broken algorithm must never crash the app
        return SimResult(
            algorithm=getattr(cls, "name", str(cls)),
            dataset=ds,
            settings=sim_settings,
            events=[],
            outcomes={},
            busy={},
            absences={},
            end_time=0,
            decision_seconds=[],
            run_seconds=0.0,
            failed=True,
            error=f"{type(exc).__name__}: {exc}",
        )


def settings_hash(dataset_label: str, algorithm: str, params: dict, settings: dict, *extra) -> str:
    """Stable hash of everything that changes a run's result (R21).

    `max_breach` only matters to the staffing sweep, which passes it in `extra`; leaving it out
    here keeps a Simulate or Compare result from being flagged stale when only that target moves.
    """
    blob = json.dumps(
        [dataset_label, algorithm, params, settings["skill_routing"], settings["sla"],
         settings["weights"], *extra],
        sort_keys=True, default=str,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _is_real_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def default_params(cls) -> dict:
    return {spec.name: spec.default for spec in getattr(cls, "params", [])}


def fit_params(cls, stored: Optional[dict]) -> dict:
    """Stored values for the parameters `cls` declares now, clamped to their range; defaults for the rest.

    Algorithms reject unknown or out-of-range parameters, so values kept from before a plugin
    was edited and reloaded (a renamed parameter, a narrower range) must not reach them.
    """
    stored = stored or {}
    fitted = {}
    for spec in getattr(cls, "params", []):
        v = stored.get(spec.name, spec.default)
        if not _is_real_number(v):
            v = spec.default
        v = min(max(v, spec.min), spec.max)
        fitted[spec.name] = int(round(v)) if spec.type == "int" else float(v)
    return fitted


def _sync_params() -> None:
    ss = st.session_state
    for name, cls in ss["algos"].items():
        ss["params"][name] = fit_params(cls, ss["params"].get(name))


# --------------------------------------------------------------------------- session state


def _init_state() -> None:
    ss = st.session_state
    ss.setdefault("dataset", None)
    ss.setdefault("dataset_label", "")
    if "algos" not in ss:
        ss["algos"], ss["plugin_errors"] = discover_algorithms(ALGORITHMS_DIR)
    ss.setdefault("params", {})
    _sync_params()
    ss.setdefault("settings", {
        "skill_routing": True,
        "sla": dict(DEFAULT_SLA),
        "weights": dict(DEFAULT_WEIGHTS),
        "max_breach": DEFAULT_MAX_BREACH_PCT / 100.0,
    })
    ss.setdefault("last_run", None)
    ss.setdefault("compare_rows", [])
    ss.setdefault("compare_errors", {})
    ss.setdefault("compare_key", None)
    ss.setdefault("sweep", None)
    ss.setdefault("sweep_meta", None)
    ss.setdefault("messages", [])
    # Sidebar widget keys, seeded once from settings.
    s = ss["settings"]
    ss.setdefault("sb_skill_routing", bool(s["skill_routing"]))
    for u in URGENCIES:
        ss.setdefault(f"sb_sla_{u}", float(s["sla"][u]))
    for k in WEIGHT_KEYS:
        ss.setdefault(f"sb_w_{k}", float(s["weights"][k]))
    ss.setdefault("sb_max_breach_pct", float(s["max_breach"]) * 100.0)
    if "sb_theme" not in ss:
        # A ?theme= link counts as a pick; otherwise follow the theme the app already has.
        requested = st.query_params.get("theme")
        ss["sb_theme"] = get_theme(requested).name if requested else _server_theme_name()
        ss["theme_seen"] = None if requested else ss["sb_theme"]


def _apply_pending_config() -> None:
    """R16: copy a just-loaded Config into the sidebar. Runs before any sidebar widget exists."""
    cfg = st.session_state.pop("pending_config", None)
    if not isinstance(cfg, dict):
        return
    ss = st.session_state
    warnings = []
    if "sla" in cfg:  # already validated by the loaders
        sla = cfg["sla"]
        if isinstance(sla, dict) and all(_is_real_number(sla.get(u)) and sla.get(u) >= 0 for u in URGENCIES):
            for u in URGENCIES:
                ss[f"sb_sla_{u}"] = float(sla[u])
        else:
            warnings.append("Config 'sla' ignored: expected the 4 urgencies mapped to non-negative numbers.")
    if "skill_routing" in cfg:
        if isinstance(cfg["skill_routing"], bool):
            ss["sb_skill_routing"] = cfg["skill_routing"]
        else:
            warnings.append(f"Config 'skill_routing' ignored: expected true or false, got {cfg['skill_routing']!r}.")
    if "weights" in cfg:
        w = cfg["weights"]
        if isinstance(w, dict) and all(_is_real_number(w.get(k)) for k in WEIGHT_KEYS):
            clamped = False
            for k in WEIGHT_KEYS:
                v = min(1.0, max(0.0, float(w[k])))
                clamped = clamped or v != w[k]
                ss[f"sb_w_{k}"] = v
            if clamped:
                warnings.append("Config 'weights' outside 0–1 were clamped to the slider range.")
        else:
            warnings.append("Config 'weights' ignored: expected numbers for every weight.")
    if "max_breach" in cfg:
        mb = cfg["max_breach"]
        if _is_real_number(mb) and 0 <= mb <= 1:
            ss["sb_max_breach_pct"] = float(mb) * 100.0
        else:
            warnings.append(f"Config 'max_breach' ignored: expected a fraction between 0 and 1, got {mb!r}.")
    for w in warnings:
        ss["messages"].append(("warning", w))


def _set_dataset(ds: Dataset, label: str, warnings: Optional[list] = None) -> None:
    """Every loader goes through here: store the dataset, queue its Config (R16) and rerun."""
    ss = st.session_state
    ss["dataset"] = ds
    ss["dataset_label"] = label
    ss["last_run"] = None
    ss["compare_rows"], ss["compare_errors"], ss["compare_key"] = [], {}, None
    ss["sweep"], ss["sweep_meta"] = None, None
    ss["pending_config"] = dict(ds.config or {})
    ss["messages"].append(("success", f"Loaded {label}: {len(ds.tickets)} tickets, {len(ds.agents)} agents."))
    for w in warnings or []:
        ss["messages"].append(("warning", w))
    st.rerun()


# --------------------------------------------------------------------------- theme


def _theme() -> Theme:
    return get_theme(st.session_state.get("sb_theme", DEFAULT_THEME))


def _server_theme_name() -> str:
    """The theme currently in Streamlit's config, so a page reload keeps the last choice."""
    bg = st._config.get_option("theme.backgroundColor")
    return next((t.name for t in THEMES.values() if t.is_dark and t.bg == bg), DEFAULT_THEME)


def _apply_theme() -> None:
    """Keep this session's theme in step with Streamlit's (server-wide) theme config.

    A run where this session's picker differs from the theme it last saw is a new pick: write
    the config, then rerun once so the browser receives it (Streamlit sends its theme at the
    start of each run). Every other run follows the config, so a theme picked in another tab
    shows up here. Rerunning on every mismatch instead would let two tabs on different themes
    rerun each other and swallow button clicks.
    """
    ss = st.session_state
    picked = _theme()
    if picked.name != ss.get("theme_seen"):
        ss["theme_seen"] = picked.name
        st.query_params["theme"] = picked.slug  # before the rerun, so a reload keeps the pick
        options = streamlit_options(picked)
        if any(st._config.get_option(k) != v for k, v in options.items()):
            for k, v in options.items():
                st._config.set_option(k, v)
            st.rerun()
    else:
        ss["sb_theme"] = ss["theme_seen"] = _server_theme_name()
    slug = _theme().slug
    if st.query_params.get("theme") != slug:
        st.query_params["theme"] = slug


# --------------------------------------------------------------------------- sidebar


def _sidebar() -> None:
    ss = st.session_state
    sb = st.sidebar
    sb.title("NimbusDesk")
    sb.selectbox("Theme", list(THEMES), key="sb_theme",
                 help="Colour theme for the app, the charts and the queue player.")
    if sb.button("Reload algorithms", key="reload_algos"):
        ss["algos"], ss["plugin_errors"] = discover_algorithms(ALGORITHMS_DIR)
        _sync_params()
    for err in ss["plugin_errors"]:
        sb.error(f"{err.file}: {err.message}")
    sb.caption(f"{len(ss['algos'])} algorithm(s) loaded.")

    sb.subheader("Routing")
    sb.toggle("Skill routing", key="sb_skill_routing",
              help="Off: every agent can handle every category.")
    sb.subheader("SLA targets (min to pickup)")
    for u in URGENCIES:
        sb.number_input(u, min_value=0.0, step=1.0, key=f"sb_sla_{u}")
    sb.subheader("Score weights")
    for k in WEIGHT_KEYS:
        sb.slider(WEIGHT_LABELS.get(k, k), min_value=0.0, max_value=1.0, step=0.05, key=f"sb_w_{k}")
    sb.subheader("Staffing target")
    sb.number_input("Max SLA breach %", min_value=0.0, max_value=100.0, step=0.5, key="sb_max_breach_pct")

    ss["settings"] = {
        "skill_routing": bool(ss["sb_skill_routing"]),
        "sla": {u: float(ss[f"sb_sla_{u}"]) for u in URGENCIES},
        "weights": {k: float(ss[f"sb_w_{k}"]) for k in WEIGHT_KEYS},
        "max_breach": float(ss["sb_max_breach_pct"]) / 100.0,
    }


def _algo_multiselect(label: str, key: str) -> list:
    """Multiselect of every loaded algorithm, all selected by default, kept in step with the list.

    Newer Streamlit keeps a keyed widget's value when its options change, so a plugin added with
    "Reload algorithms" was never selected and a removed one could linger. New algorithms are
    added to the selection, removed ones dropped, and the user's other choices kept.
    """
    ss = st.session_state
    names_all = list(ss["algos"])
    seen = ss.get(key + "__options")
    if seen != names_all:
        if seen is None or key not in ss:
            ss[key] = list(names_all)
        else:
            ss[key] = [n for n in ss[key] if n in names_all] + [n for n in names_all if n not in seen]
        ss[key + "__options"] = names_all
    return st.multiselect(label, names_all, key=key)


# --------------------------------------------------------------------------- Data tab


@st.cache_resource(show_spinner="Reading the Kaggle CSV…")
def _kaggle_frame(path: str):
    df = load_kaggle_csv(path)
    return df, list_days(df), typical_day(df)


def _data_presets() -> None:
    st.subheader("1. Demo presets")
    names = list(PRESETS)
    c1, c2 = st.columns([3, 1])
    pick = c1.selectbox("Preset", names, key="preset_pick")
    c2.write("")
    if c2.button("Load preset", key="load_preset"):
        try:
            ds = PRESETS[pick]()
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not build preset: {type(exc).__name__}: {exc}")
        else:
            _set_dataset(ds, f"Preset: {pick}")
    samples = sorted(SAMPLES_DIR.glob("*.xlsx")) if SAMPLES_DIR.is_dir() else []
    if samples:
        st.markdown("**Sample workbooks** (`data/samples/`)")
        for i, path in enumerate(samples):
            c1, c2 = st.columns([3, 1])
            c1.write(path.name)
            if c2.button("Load", key=f"load_sample_{i}"):
                ds, report = load_workbook(path)
                if ds is None:
                    _show_report_errors(report)
                else:
                    _set_dataset(ds, f"Sample: {path.name}", report.warnings)
    else:
        st.caption("No sample workbooks in data/samples/ yet.")


def _data_generate() -> None:
    st.subheader("2. Generate")
    d = GenParams()
    with st.form("gen_form"):
        c1, c2, c3, c4 = st.columns(4)
        n_tickets = c1.number_input("Tickets", min_value=0, max_value=5000, value=d.n_tickets, step=1)
        day_length = c2.number_input("Day length (min)", min_value=1.0, max_value=1440.0,
                                     value=float(d.day_length), step=10.0)
        n_agents = c3.number_input("Agents", min_value=0, max_value=50, value=d.n_agents, step=1)
        pattern = c4.selectbox("Arrival pattern", list(ARRIVAL_PATTERNS),
                               index=list(ARRIVAL_PATTERNS).index(d.arrival_pattern))
        st.markdown("Urgency mix (relative weights)")
        ucols = st.columns(len(URGENCIES))
        umix = {u: ucols[i].number_input(u, min_value=0.0, value=float(d.urgency_mix[u]), step=0.05,
                                         key=f"gen_u_{u}") for i, u in enumerate(URGENCIES)}
        st.markdown("Category mix (relative weights; all equal = uniform)")
        ccols = st.columns(4)
        cmix = {c: ccols[i % 4].number_input(c, min_value=0.0, value=1.0, step=0.1, key=f"gen_c_{c}")
                for i, c in enumerate(CATEGORIES)}
        c1, c2, c3, c4 = st.columns(4)
        breaks = c1.number_input("Breaks per agent", min_value=0, max_value=10, value=d.breaks_per_agent, step=1)
        break_len = c2.number_input("Break length (min)", min_value=0.0, max_value=240.0,
                                    value=float(d.break_len), step=5.0)
        seed = c3.number_input("Seed", min_value=0, max_value=2**31 - 1, value=d.seed, step=1)
        partial = c4.checkbox("Partial skills", value=d.partial_skills)
        submitted = st.form_submit_button("Generate")
    if submitted:
        if sum(umix.values()) <= 0 or sum(cmix.values()) <= 0:
            st.error("Urgency and category weights must each add up to more than 0.")
            return
        cvals = list(cmix.values())
        params = GenParams(
            n_tickets=int(n_tickets), day_length=float(day_length), n_agents=int(n_agents),
            arrival_pattern=pattern, urgency_mix=dict(umix),
            category_mix=None if len(set(cvals)) == 1 else dict(cmix),
            breaks_per_agent=int(breaks), break_len=float(break_len), partial_skills=bool(partial), seed=int(seed),
        )
        try:
            ds = generate(params)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not generate: {type(exc).__name__}: {exc}")
            return
        _set_dataset(ds, f"Generated: {params.n_tickets} tickets, {params.n_agents} agents, "
                         f"{params.arrival_pattern}, seed {params.seed}")


def _data_kaggle() -> None:
    st.subheader("3. Import a Kaggle day")
    if not KAGGLE_PATH.is_file():
        st.info("Kaggle CSV not found. Download it with: "
                "`kaggle datasets download -d ahsanneural/synthetic-it-support-tickets "
                "-p data/raw/kaggle_it_support_tickets --unzip`")
        return
    try:
        df, days, typical = _kaggle_frame(str(KAGGLE_PATH))
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not read the Kaggle CSV: {type(exc).__name__}: {exc}")
        return
    if days.empty:
        st.warning("The Kaggle CSV has no tickets.")
        return
    valid = set(days["date"])
    c1, c2, c3 = st.columns([2, 1, 1])
    day = c1.date_input("Day", value=typical, min_value=min(valid), max_value=max(valid), key="kaggle_day")
    n_agents = c2.number_input("Agents", min_value=1, max_value=50, value=3, step=1, key="kaggle_agents")
    c3.write("")
    clicked = c3.button("Import", key="kaggle_import")
    if day not in valid:
        st.warning(f"No tickets on {day}. Pick a date with tickets.")
        return
    count = int(days.loc[days["date"] == day, "tickets"].iloc[0])
    st.caption(f"{count} tickets on {day}. Data: {KAGGLE_CREDIT}.")
    if clicked:
        try:
            ds = import_day(df, day, n_agents=int(n_agents), seed=0)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not import: {type(exc).__name__}: {exc}")
            return
        _set_dataset(ds, f"Kaggle: {day.isoformat()}, {int(n_agents)} agents")


def _show_report_errors(report) -> None:
    if report.errors:
        st.error("The workbook has errors:\n\n" + "\n".join(f"- {e}" for e in report.errors))
    if report.warnings:
        st.warning("Warnings:\n\n" + "\n".join(f"- {w}" for w in report.warnings))


def _data_upload() -> None:
    st.subheader("4. Upload a workbook")
    up = st.file_uploader("Excel workbook (.xlsx)", type=["xlsx"], key="upload_xlsx")
    if up is not None and st.button("Load uploaded workbook", key="load_upload"):
        ds, report = load_workbook(io.BytesIO(up.getvalue()))
        if ds is None:
            _show_report_errors(report)
        else:
            _set_dataset(ds, f"Upload: {up.name} ({hashlib.sha256(up.getvalue()).hexdigest()[:8]})",
                         report.warnings)


def _data_summary(ds: Dataset) -> None:
    st.divider()
    st.subheader(f"Current dataset — {st.session_state['dataset_label']}")
    counts = {u: sum(1 for t in ds.tickets if t.urgency == u) for u in URGENCIES}
    cols = st.columns(len(URGENCIES) + 3)
    cols[0].metric("Tickets", len(ds.tickets))
    for i, u in enumerate(URGENCIES):
        cols[i + 1].metric(u, counts[u])
    cols[-2].metric("Agents", len(ds.agents))
    cols[-1].metric("Events", len(ds.events))

    with st.expander("Tickets", expanded=False):
        st.dataframe(pd.DataFrame([{
            "ticket_id": t.ticket_id, "arrival_time": t.arrival_time, "urgency": t.urgency,
            "category": t.category, "handle_time": t.handle_time, "source": t.source,
            "description": t.description} for t in ds.tickets]), hide_index=True)
    with st.expander("Agents", expanded=False):
        st.dataframe(pd.DataFrame([{
            "agent_id": a.agent_id, "name": a.name, "skills": ",".join(sorted(a.skills)),
            "shift_start": a.shift_start, "shift_end": a.shift_end} for a in ds.agents]),
            hide_index=True)
    with st.expander("AgentEvents", expanded=False):
        st.dataframe(pd.DataFrame([{
            "agent_id": e.agent_id, "event_type": e.event_type, "start_time": e.start_time,
            "end_time": e.end_time} for e in ds.events],
            columns=["agent_id", "event_type", "start_time", "end_time"]), hide_index=True)
    with st.expander("Config", expanded=False):
        st.dataframe(pd.DataFrame([{"key": str(k), "value": json.dumps(v, default=str)}
                                   for k, v in (ds.config or {}).items()], columns=["key", "value"]),
                     hide_index=True)

    try:
        settings = st.session_state["settings"]
        sig = json.dumps(settings, sort_keys=True, default=str)
        cached = st.session_state.get("xlsx_cache")
        if cached is None or cached[0] is not ds or cached[1] != sig:  # every click reruns the app
            buf = io.BytesIO()
            save_workbook(ds, buf, settings=settings)
            cached = st.session_state["xlsx_cache"] = (ds, sig, buf.getvalue())
        st.download_button("Download as Excel", data=cached[2], file_name="nimbusdesk_dataset.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key="download_xlsx")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not build the workbook: {type(exc).__name__}: {exc}")


def tab_data() -> None:
    _data_presets()
    _data_generate()
    _data_kaggle()
    _data_upload()
    ds = st.session_state["dataset"]
    if ds is not None:
        _data_summary(ds)


# --------------------------------------------------------------------------- Simulate tab


def _param_inputs(name: str, cls) -> dict:
    stored = st.session_state["params"].setdefault(name, default_params(cls))
    specs = list(getattr(cls, "params", []))
    values = {}
    if not specs:
        st.caption("This algorithm has no parameters.")
    cols = st.columns(min(3, max(1, len(specs))))
    for i, spec in enumerate(specs):
        conv = int if spec.type == "int" else float
        kwargs = {"step": 1} if spec.type == "int" else {}
        current = stored.get(spec.name, spec.default)
        lo, hi = conv(spec.min), conv(spec.max)
        current = conv(min(max(current, spec.min), spec.max))
        values[spec.name] = cols[i % len(cols)].number_input(
            spec.name, min_value=lo, max_value=hi, value=current, help=spec.help or None,
            key=f"param_{name}_{spec.name}", **kwargs)
    st.session_state["params"][name] = values
    return values


def _params_caption(params: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in params.items()) or "defaults"


def _subscores_fig(subs: dict, theme: Theme) -> go.Figure:
    keys = list(subs)
    fig = go.Figure(go.Bar(
        x=[subs[k] for k in keys], y=[WEIGHT_LABELS.get(k, k) for k in keys], orientation="h",
        marker_color=theme.algo[0], text=[f"{subs[k]:.0f}" for k in keys], textposition="auto"))
    style_figure(fig, theme)
    fig.update_layout(title={"text": "Fitness sub-scores (0–100)", "x": 0.01},
                      height=280, margin={"l": 140, "r": 20, "t": 45, "b": 30},
                      xaxis={"range": [0, 100]}, yaxis={"autorange": "reversed"})
    return fig


def _metric_tables(m) -> None:
    st.markdown("**Performance**")
    st.dataframe(pd.DataFrame([{
        "Avg wait": round(m.avg_wait, 1), "Max wait": round(m.max_wait, 1),
        "Avg turnaround": round(m.avg_turnaround, 1), "Throughput / h": round(m.throughput_per_hour, 2),
        "Utilisation %": round(m.utilisation * 100, 1), "Max queue": m.max_queue_len,
        "Avg queue": round(m.avg_queue_len, 2), "Unfinished": m.unfinished, "Never started": m.never_started,
    }]), hide_index=True)
    st.markdown("**Per urgency**")
    st.dataframe(pd.DataFrame([{
        "Urgency": u,
        "Count": (m.wait_by_urgency.get(u) or {}).get("count", 0),
        "Avg wait": round((m.wait_by_urgency.get(u) or {}).get("avg", 0.0), 1),
        "Max wait": round((m.wait_by_urgency.get(u) or {}).get("max", 0.0), 1),
        "Breach %": round(m.breach_rate_by_urgency.get(u, 0.0) * 100, 1),
        "Jain fairness": round(m.fairness_by_urgency.get(u, 1.0), 3),
    } for u in URGENCIES]), hide_index=True)
    st.markdown("**Fitness and cost**")
    st.dataframe(pd.DataFrame([{
        "Max Low wait": round(m.max_low_wait, 1), "Tickets over 240 min": m.n_over_threshold,
        "Urgency-weighted wait": round(m.urgency_weighted_wait, 1),
        "Avg decision ms": round(m.avg_decision_ms, 3), "Run seconds": round(m.run_seconds, 3),
    }]), hide_index=True)


def _show_last_run(current_key: str) -> None:
    lr = st.session_state["last_run"]
    if lr is None:
        return
    # Always create the slot, so the warning appearing never shifts the player iframe (D1).
    stale = st.container()
    if lr["settings_key"] != current_key:
        stale.warning("Settings changed since this run: results are out of date — press Run.")
    result = lr["result"]
    st.caption(f"Last run: {result.algorithm} with {_params_caption(lr.get('params', {}))}")
    if result.failed:
        st.error(result.error)
        return
    render_queue_view(lr["html"], theme=_theme())
    m = lr["metrics"]
    crit = m.wait_by_urgency.get("Critical") or {}
    cols = st.columns(6)
    cols[0].metric("Score / Grade", f"{lr['score']:.1f} ({lr['grade']})")
    cols[1].metric("Avg wait", f"{m.avg_wait:.1f} min")
    cols[2].metric("Critical avg wait", f"{crit.get('avg', 0.0):.1f} min")
    cols[3].metric("SLA breach", f"{m.breach_rate * 100:.1f}%")
    cols[4].metric("Utilisation", f"{m.utilisation * 100:.1f}%")
    cols[5].metric("Unfinished", m.unfinished)
    _metric_tables(m)
    st.plotly_chart(_subscores_fig(lr["subs"], _theme()), key="fig_subscores")
    c1, c2 = st.columns(2)
    c1.plotly_chart(fig_wait_by_urgency(m, _theme()), key="fig_wait")
    c2.plotly_chart(fig_queue_length(result, _theme()), key="fig_queue")
    c1.plotly_chart(fig_utilisation(m, _theme()), key="fig_util")
    c2.plotly_chart(fig_gantt(result, _theme()), key="fig_gantt")


def tab_simulate() -> None:
    ss = st.session_state
    ds = ss["dataset"]
    if ds is None:
        st.info(NO_DATA_MSG)
        return
    algos = ss["algos"]
    if not algos:
        st.error("No algorithms loaded. Check the sidebar for plugin errors.")
        return
    if ss.get("sim_algo") not in algos:  # the picked plugin was removed by "Reload algorithms"
        ss.pop("sim_algo", None)
    name = st.selectbox("Algorithm", list(algos), key="sim_algo")
    cls = algos[name]
    if getattr(cls, "description", ""):
        st.caption(cls.description)
    params = _param_inputs(name, cls)
    settings = ss["settings"]
    current_key = settings_hash(ss["dataset_label"], name, params, settings)
    if st.button("Run", key="run_sim", type="primary"):
        with st.spinner(f"Running {name}…"):
            result = run_algorithm(cls, params, ds, settings)
            lr = {"result": result, "metrics": None, "score": None, "grade": None, "subs": None,
                  "html": None, "settings_key": current_key, "params": dict(params)}
            if not result.failed:
                try:
                    m = compute_metrics(result, settings["sla"])
                    score, grade, subs = fitness_score(m, settings["sla"], settings["weights"])
                    html = render_html(build_payload(result, settings["sla"]))
                    lr.update(metrics=m, score=score, grade=grade, subs=subs, html=html)
                except Exception as exc:  # noqa: BLE001
                    result.failed = True
                    result.error = f"Could not compute the results: {type(exc).__name__}: {exc}"
            ss["last_run"] = lr
    _show_last_run(current_key)


# --------------------------------------------------------------------------- Compare tab


def _compare_key(names: list) -> str:
    ss = st.session_state
    params = {n: ss["params"].get(n, {}) for n in names}
    return settings_hash(ss["dataset_label"], "|".join(names), params, ss["settings"])


def tab_compare() -> None:
    ss = st.session_state
    ds = ss["dataset"]
    if ds is None:
        st.info(NO_DATA_MSG)
        return
    names = _algo_multiselect("Algorithms", "compare_algos")
    for n in names:
        st.caption(f"{n}: {_params_caption(ss['params'].get(n, {}))}")
    if st.button("Run comparison", key="run_compare", type="primary"):
        settings = ss["settings"]
        rows, errors = [], {}
        with st.spinner("Running every algorithm…"):
            for n in names:
                result = run_algorithm(ss["algos"][n], ss["params"].get(n, {}), ds, settings)
                if result.failed:
                    errors[n] = result.error
                    continue
                try:
                    m = compute_metrics(result, settings["sla"])
                    score, grade, _ = fitness_score(m, settings["sla"], settings["weights"])
                except Exception as exc:  # noqa: BLE001
                    errors[n] = f"{type(exc).__name__}: {exc}"
                    continue
                rows.append({"algorithm": n, "metrics": m, "score": score, "grade": grade})
        ss["compare_rows"], ss["compare_errors"], ss["compare_key"] = rows, errors, _compare_key(names)
    if ss["compare_key"] is not None and ss["compare_key"] != _compare_key(names):
        st.warning("Settings changed since this comparison: results are out of date — press Run comparison.")
    for n, err in ss["compare_errors"].items():
        st.error(f"{n} failed: {err}")
    rows = ss["compare_rows"]
    if not rows:
        return
    table = compare_table(rows)
    st.dataframe(table.style.apply(
        lambda r: ["background-color: rgba(40,167,69,0.28); font-weight: bold" if r.name == 0 else ""
                   for _ in r], axis=1).format({"Avg decision ms": "{:.3f}"}, precision=1),
        hide_index=True)
    st.plotly_chart(fig_compare_waits(rows, _theme()), key="fig_compare")
    st.markdown("**Score per algorithm**")
    ranked = table[["Algorithm", "Score", "Grade"]].to_dict("records")
    per_row = 6
    for start in range(0, len(ranked), per_row):
        chunk = ranked[start:start + per_row]
        cols = st.columns(per_row)
        for col, r in zip(cols, chunk):
            col.metric(str(r["Algorithm"]), f"{r['Score']:.1f} ({r['Grade']})")


# --------------------------------------------------------------------------- Staffing tab


def _erlang_box(ds: Dataset) -> None:
    sla_crit = st.session_state["settings"]["sla"]["Critical"]
    with st.container(border=True):
        st.markdown("**Erlang C estimate (theory)**")
        rate = peak_arrival_rate(ds)
        handles = [t.handle_time for t in ds.tickets]
        mean_handle = sum(handles) / len(handles) if handles else 0.0
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Peak arrivals / hour", f"{rate * 60:.0f}")
        c2.metric("Mean handle", f"{mean_handle:.1f} min")
        c3.metric("Target", f"80% ≤ {sla_crit:g} min")
        if not ds.tickets or mean_handle <= 0:
            answer = "n/a"
        else:
            try:
                c = erlang_c_agents(rate, mean_handle, sla_crit, 0.8)
            except Exception:  # noqa: BLE001
                c = None
                answer = "n/a"
            else:
                answer = "more than 50" if c is None else str(c)
        c4.metric("Agents (Erlang C)", answer)
        st.caption("M/M/c on all traffic at the peak-hour arrival rate, holding every ticket to the "
                   "Critical target, with no allowance for breaks. It can differ from the simulation in "
                   "either direction: here it is usually pessimistic because the simulation only needs "
                   f"Criticals within {sla_crit:g} min, while breaks and priority ordering push the other way.")


def _sweep_key(names: list, max_agents: int) -> str:
    ss = st.session_state
    params = {n: ss["params"].get(n, {}) for n in names}
    return settings_hash(ss["dataset_label"], "|".join(names), params, ss["settings"],
                         ss["settings"]["max_breach"], int(max_agents))


def tab_staffing() -> None:
    ss = st.session_state
    ds = ss["dataset"]
    if ds is None:
        st.info(NO_DATA_MSG)
        return
    names = _algo_multiselect("Algorithms", "sweep_algos")
    for n in names:
        st.caption(f"{n}: {_params_caption(ss['params'].get(n, {}))}")
    max_agents = st.slider("Max agents", min_value=2, max_value=10, value=8, step=1, key="max_agents")
    settings = ss["settings"]
    st.caption(f"Target: every Critical picked up within {settings['sla']['Critical']:g} min, "
               f"and at most {settings['max_breach'] * 100:g}% of tickets breaching.")
    if st.button("Run sweep", key="run_sweep", type="primary"):
        algos = {n: (ss["algos"][n], ss["params"].get(n, {})) for n in names}
        with st.spinner("Sweeping team sizes…"):
            try:
                res = sweep(ds, algos, SimSettings(settings["skill_routing"], dict(settings["sla"])),
                            int(max_agents), settings["max_breach"])
            except Exception as exc:  # noqa: BLE001
                ss["sweep"], ss["sweep_meta"] = None, None
                st.error(f"Sweep failed: {type(exc).__name__}: {exc}")
            else:
                ss["sweep"] = res
                ss["sweep_meta"] = {"names": list(names), "max_agents": int(max_agents),
                                    "max_breach": settings["max_breach"],
                                    "key": _sweep_key(names, max_agents)}
    res, meta = ss["sweep"], ss["sweep_meta"]
    if res is not None and meta is not None:
        if meta.get("key") != _sweep_key(names, max_agents):
            st.warning("Settings changed since this sweep: results are out of date — press Run sweep.")
        st.plotly_chart(fig_sweep(res, meta["max_breach"], _theme()), key="fig_sweep")
        for n in meta["names"]:
            if n in res.errors:
                st.error(f"{n} failed: {res.errors[n]}")
                continue
            k = res.min_agents.get(n)
            if k is not None:
                st.markdown(f"{n} needs **{k}** agent{'' if k == 1 else 's'}")
            else:
                best = res.best_k.get(n)
                best_txt = f"best is {best}" if best is not None else "no result"
                st.markdown(f"{n}: not met up to {meta['max_agents']} agents — {best_txt}")
    _erlang_box(ds)


# --------------------------------------------------------------------------- main


def main() -> None:
    st.set_page_config(page_title="NimbusDesk Queue Simulator", layout="wide")
    _init_state()
    _apply_theme()
    _apply_pending_config()  # before any sidebar widget is created (R16)
    _sidebar()
    st.title("NimbusDesk Queue Simulator")
    # Always create the banner slot, so one-shot messages never shift the tabs and the
    # selected tab is kept across reruns (D1).
    banner = st.container()
    msgs, st.session_state["messages"] = st.session_state["messages"], []
    for kind, text in msgs:
        (banner.success if kind == "success" else banner.warning)(text)
    tabs = st.tabs(["Data", "Simulate", "Compare", "Staffing"])
    for tab, render in zip(tabs, (tab_data, tab_simulate, tab_compare, tab_staffing)):
        with tab:
            try:
                render()
            except Exception as exc:  # noqa: BLE001 - never crash on stage
                st.error(f"Something went wrong: {type(exc).__name__}: {exc}")


main()
