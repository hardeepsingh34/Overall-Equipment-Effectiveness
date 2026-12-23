"""Builds everything the dashboard page shows, as plain JSON-ready values."""

from datetime import timedelta

import pandas as pd

from .data import SHIFTS
from .metrics import losses, summarise

RATIOS = ["oee", "availability", "performance", "quality"]


def _rows(df: pd.DataFrame) -> list[dict]:
    """Rows as dicts, with undefined ratios as None because JSON has no NaN."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


def _between(df, start, end):
    return df[df["date"].between(pd.Timestamp(start), pd.Timestamp(end))]


def select_records(records, *, days=None, start=None, end=None, machines=None, shifts=None):
    """Apply the filters. Returns (records in scope, chosen records, start, end)."""
    first, last = records["date"].min().date(), records["date"].max().date()
    if start is None or end is None:
        end = last
        start = end - timedelta(days=(days or 30) - 1)
    if start > end:
        raise ValueError("The start date is after the end date.")
    scope = records
    if machines:
        scope = scope[scope["machine"].isin(machines)]
    if shifts:
        scope = scope[scope["shift"].isin(shifts)]
    return scope, _between(scope, start, end), start, end


def build(records: pd.DataFrame, stops: pd.DataFrame, **filters) -> dict:
    if records.empty:
        return {"empty": True}
    scope, now, start, end = select_records(records, **filters)
    if now.empty:
        return {"empty": True, "start": start, "end": end}

    total = summarise(now).iloc[0]
    kpis = {k: float(total[k]) if pd.notna(total[k]) else None for k in RATIOS}

    # Compare with the period of the same length just before, if data covers it.
    length = (end - start).days + 1
    prev_start = start - timedelta(days=length)
    prev = _between(scope, prev_start, start - timedelta(days=1))
    change = None
    if prev_start >= records["date"].min().date() and not prev.empty:
        before = summarise(prev).iloc[0]
        change = {k: float(total[k] - before[k])
                  if pd.notna(total[k]) and pd.notna(before[k]) else None for k in RATIOS}

    lost = losses(now)
    biggest = None
    if lost.max() > 0:
        biggest = {"name": lost.idxmax(), "hours": float(lost.max() / 60),
                   "share": float(lost.max() / total["planned_min"])}

    daily = summarise(now, "date")
    daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")

    reasons = (stops[stops["production_id"].isin(now["id"])]
               .groupby("reason", as_index=False)["minutes"].sum()
               .sort_values("minutes", ascending=False))
    reasons["hours"] = reasons["minutes"] / 60
    reasons["share"] = reasons["minutes"] / reasons["minutes"].sum()
    reasons["cumulative"] = reasons["share"].cumsum()

    by_shift = summarise(now, ["machine", "shift"])
    return {
        "empty": False, "start": start, "end": end, "days": length,
        "kpis": kpis, "change": change, "biggest_loss": biggest,
        "daily": _rows(daily[["date", *RATIOS]]),
        "machines": _rows(summarise(now, "machine")
                          .sort_values("oee", ascending=False)
                          [["machine", *RATIOS, "total_count", "good_count"]]),
        "reasons": _rows(reasons[["reason", "hours", "share", "cumulative"]]),
        "shifts": [s for s in SHIFTS if s in set(by_shift["shift"])],
        "by_shift": _rows(by_shift[["machine", "shift", "oee"]]),
    }


def to_csv(records: pd.DataFrame, **filters) -> str:
    if not records.empty:
        _, records, _, _ = select_records(records, **filters)
    return (records.drop(columns=["id"]).sort_values(["date", "machine", "shift"])
            .to_csv(index=False, date_format="%Y-%m-%d", lineterminator="\n"))
