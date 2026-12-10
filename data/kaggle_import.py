"""Import one day of tickets from the Kaggle "Synthetic IT Support Tickets" CSV.

Credit: "Synthetic IT Support Tickets" by Muhammad Ahsan, Kaggle, CC BY 4.0.
The source CSV is only read, never modified.
"""
from __future__ import annotations

import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from data.generator import draw_handle_time, make_breaks
from engine.models import Agent, Dataset, Ticket

KAGGLE_CSV = Path("data/raw/kaggle_it_support_tickets/synthetic_it_support_tickets.csv")
PRIORITY_MAP = {"low": "Low", "medium": "Medium", "high": "High", "urgent": "Critical"}
KAGGLE_COLUMNS = ["ticket_id", "created_at", "priority", "issue_type", "initial_message"]
KAGGLE_CREDIT = "Synthetic IT Support Tickets by Muhammad Ahsan (Kaggle, CC BY 4.0)"
DAY_MINUTES = 1440.0


def load_kaggle_csv(path=None) -> pd.DataFrame:
    """Read only the columns the importer needs, with `created_at` as datetime."""
    if path is None:
        path = Path(__file__).resolve().parents[1] / KAGGLE_CSV
    return pd.read_csv(path, usecols=KAGGLE_COLUMNS, parse_dates=["created_at"])


def list_days(df: pd.DataFrame) -> pd.DataFrame:
    """One row per calendar date: columns `date` and `tickets`, sorted by date."""
    counts = df["created_at"].dt.date.value_counts().sort_index()
    return pd.DataFrame({"date": list(counts.index), "tickets": counts.to_numpy()})


def typical_day(df: pd.DataFrame) -> datetime.date:
    """The earliest date whose ticket count equals (or is closest to) the median daily count."""
    days = list_days(df)
    distance = (days["tickets"] - days["tickets"].median()).abs()
    return days["date"].iloc[int(distance.to_numpy().argmin())]


def kaggle_shifts(n_agents: int) -> list:
    """Agent i covers [i*1440/n, min(1440, i*1440/n + max(480, 1440/n) + 60)]."""
    step = DAY_MINUTES / n_agents
    length = max(480.0, step) + 60.0
    return [
        (round(i * step, 1), round(min(DAY_MINUTES, i * step + length), 1)) for i in range(n_agents)
    ]


def import_day(
    df: pd.DataFrame,
    day: datetime.date,
    n_agents: int = 3,
    seed: int = 0,
    breaks_per_agent: int = 2,
    break_len: float = 15.0,
) -> Dataset:
    """Tickets created on `day` (in arrival order), plus n generated all-skill agents and breaks."""
    rng = np.random.default_rng(seed)
    rows = df[df["created_at"].dt.date == day].sort_values(["created_at", "ticket_id"], kind="mergesort")
    midnight = pd.Timestamp(day)
    tickets = []
    for row in rows.itertuples(index=False):
        category = row.issue_type
        message = row.initial_message
        tickets.append(
            Ticket(
                ticket_id=str(row.ticket_id),
                arrival_time=round((row.created_at - midnight).total_seconds() / 60, 1),
                urgency=PRIORITY_MAP[row.priority],
                category=category,
                handle_time=draw_handle_time(category, rng),
                source="kaggle",
                description="" if pd.isna(message) else str(message),
            )
        )
    agents = [
        Agent(f"A{i + 1}", f"Agent {i + 1}", frozenset({"*"}), start, end)
        for i, (start, end) in enumerate(kaggle_shifts(n_agents))
    ]
    config = {
        "source": "kaggle",
        "kaggle_date": day.isoformat(),
        "n_agents": n_agents,
        "seed": seed,
        "credit": KAGGLE_CREDIT,
    }
    return Dataset(tickets, agents, make_breaks(agents, breaks_per_agent, break_len), config)
