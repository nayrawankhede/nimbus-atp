"""Animation payload and HTML5 player for the queue/agent view (Task 13)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from engine.event_log import QUEUE, SimResult
from metrics.metrics import is_breach, ticket_wait

PLAYER_PATH = Path(__file__).parent / "components" / "queue_view" / "player.html"
PLACEHOLDER = "/*__PAYLOAD__*/null"
MAX_CARDS = 30  # queue cards drawn; the rest are shown as "+k more" (R20)


def _num(x: Optional[float]) -> Optional[float]:
    return None if x is None else round(float(x), 3)


def _natural_key(agent_id: str) -> list:
    """Sort A2 before A10."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", str(agent_id))]


def _queue_spans(events: list) -> dict:
    """ticket_id -> [[first event index in the queue, first index out of it (None if never)], ...].

    Lets the player tell "still waiting, beyond the cards drawn" from "not in the queue"
    without every QUEUE event carrying the whole queue.
    """
    spans, inside = {}, set()
    for i, e in enumerate(events):
        if e.kind != QUEUE:
            continue
        now = set(e.queue or [])
        for tid in now - inside:
            spans.setdefault(tid, []).append([i, None])
        for tid in inside - now:
            spans[tid][-1][1] = i
        inside = now
    return spans


def build_payload(result: SimResult, sla: dict) -> dict:
    """Turn a SimResult into the JSON-safe dict the player consumes.

    QUEUE events carry only the first MAX_CARDS ids (`q`) and the full length (`n`):
    the player never draws more, and sending every id at every change made the page
    grow with (events x queue length), tens of MB on a busy day.
    """
    end = result.end_time
    spans = _queue_spans(result.events)
    tickets = {}
    for tid, o in result.outcomes.items():
        t = o.ticket
        tickets[tid] = {
            "arrival": _num(t.arrival_time),
            "urgency": t.urgency,
            "category": t.category,
            "handle": _num(t.handle_time),
            "start": _num(o.start_time),
            "finish": _num(o.finish_time),
            "agent": o.agent_id,
            "wait": _num(ticket_wait(o, end)),
            "breach": is_breach(o, sla, end),
            "qs": spans.get(tid, []),
        }
    events = []
    for e in result.events:
        row = {"t": _num(e.time), "k": e.kind, "tid": e.ticket_id, "aid": e.agent_id, "d": e.detail}
        if e.kind == QUEUE:
            queue = e.queue or []
            row["q"] = list(queue[:MAX_CARDS])
            row["n"] = len(queue)
        events.append(row)
    agents = sorted(result.dataset.agents, key=lambda a: _natural_key(a.agent_id))
    return {
        "meta": {
            "algorithm": result.algorithm,
            "end_time": _num(end),
            "sla": dict(sla),
            "failed": bool(result.failed),
            "error": result.error,
        },
        "agents": [{"id": a.agent_id, "name": a.name} for a in agents],
        "tickets": tickets,
        "events": events,
    }


def render_html(payload: dict) -> str:
    """Inject the payload into the player template.

    Every `<` becomes `\\u003c` (same string to JSON), so no ticket text can close the
    script tag or open an HTML comment inside it.
    """
    template = PLAYER_PATH.read_text(encoding="utf-8")
    data = json.dumps(payload).replace("<", "\\u003c")
    return template.replace(PLACEHOLDER, data, 1)


def apply_player_theme(html: str, theme=None) -> str:
    """Add the theme's CSS-variable overrides to built player html (no change for Light)."""
    from ui.themes import player_css

    css = player_css(theme) if theme is not None else ""
    return html.replace("</head>", css + "\n</head>", 1) if css else html


def render_queue_view(html: str, height: int = 620, theme=None) -> None:
    """Embed prebuilt player html in Streamlit (the app caches html per run, R21).

    The theme is applied here, at display time, so a cached run re-colours without a rebuild.
    """
    import streamlit.components.v1 as components

    components.html(apply_player_theme(html, theme), height=height, scrolling=False)
