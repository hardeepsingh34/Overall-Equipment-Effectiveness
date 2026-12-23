"""OEE calculations.

Every ratio is computed from summed totals, never by averaging percentages,
so a short shift does not count as much as a long one.

    Availability = run time / planned time
    Performance  = (ideal cycle time x total count) / run time
    Quality      = good count / total count
    OEE          = Availability x Performance x Quality
"""

import pandas as pd

SUM_COLS = ["planned_min", "downtime_min", "run_min", "ideal_min", "good_min",
            "total_count", "good_count"]


def add_minutes(records: pd.DataFrame) -> pd.DataFrame:
    """Add the per-record minute columns that the ratios are built from."""
    df = records.copy()
    df["run_min"] = df["planned_min"] - df["downtime_min"]
    df["ideal_min"] = df["ideal_cycle_sec"] * df["total_count"] / 60
    df["good_min"] = df["ideal_cycle_sec"] * df["good_count"] / 60
    return df


def _ratios(t: pd.DataFrame) -> pd.DataFrame:
    # A zero denominator means the ratio is undefined, so it becomes NaN.
    def div(a, b):
        return a / b.where(b > 0)

    t["availability"] = div(t["run_min"], t["planned_min"])
    t["performance"] = div(t["ideal_min"], t["run_min"])
    # Weighted by ideal time so A x P x Q still equals OEE when machines with
    # different cycle times are combined. For one machine this is good / total.
    t["quality"] = div(t["good_min"], t["ideal_min"])
    # Computed directly, so a fully stopped period is 0% rather than undefined.
    t["oee"] = div(t["good_min"], t["planned_min"])
    return t


def summarise(records: pd.DataFrame, by=None) -> pd.DataFrame:
    """Totals and OEE ratios, for each group in `by` or as a single row."""
    df = add_minutes(records)
    if by is None:
        totals = df[SUM_COLS].sum().to_frame().T
    else:
        totals = df.groupby(by, as_index=False)[SUM_COLS].sum()
    return _ratios(totals)


def losses(records: pd.DataFrame) -> pd.Series:
    """Planned minutes lost to each OEE factor."""
    t = summarise(records).iloc[0]
    return pd.Series({
        "Downtime": t["planned_min"] - t["run_min"],
        "Slow running": t["run_min"] - t["ideal_min"],
        "Rejects": t["ideal_min"] - t["good_min"],
    })


def validate_record(planned_min, downtime_min, total_count, good_count) -> list[str]:
    """Return readable problems with a shift record; empty means it is valid."""
    problems = []
    if planned_min <= 0:
        problems.append("Planned time must be more than 0 minutes.")
    if downtime_min > planned_min:
        problems.append("Total downtime is longer than the planned time.")
    if good_count > total_count:
        problems.append("Good count is higher than total count.")
    if total_count > 0 and downtime_min >= planned_min:
        problems.append("Parts were produced, but there is no run time.")
    if min(downtime_min, total_count, good_count) < 0:
        problems.append("Values cannot be negative.")
    return problems
