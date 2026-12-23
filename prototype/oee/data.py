"""Database access. SQLite by default; set OEE_DATABASE_URL for PostgreSQL."""

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import (URL, Column, Date, Float, ForeignKey, Integer, MetaData,
                        String, Table, UniqueConstraint, create_engine, delete,
                        func, insert, select)
from sqlalchemy.exc import IntegrityError

from .metrics import validate_record

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "oee.db"
SHIFTS = ["Morning", "Evening", "Night"]
REASONS = ["Breakdown", "Changeover", "Material shortage", "Minor stops",
           "No operator", "Quality check"]

meta = MetaData()
machines = Table(
    "oee_machines", meta,
    Column("name", String(80), primary_key=True),
    Column("ideal_cycle_sec", Float, nullable=False),
)
production = Table(
    "oee_production", meta,
    Column("id", Integer, primary_key=True),
    Column("date", Date, nullable=False),
    Column("shift", String(20), nullable=False),
    Column("machine", ForeignKey("oee_machines.name"), nullable=False),
    Column("planned_min", Float, nullable=False),
    # Copied from the machine, so changing it later does not rewrite history.
    Column("ideal_cycle_sec", Float, nullable=False),
    Column("total_count", Integer, nullable=False),
    Column("good_count", Integer, nullable=False),
    Column("source", String(10), nullable=False),  # "sample" or "entered"
    UniqueConstraint("date", "shift", "machine"),
)
downtime = Table(
    "oee_downtime", meta,
    Column("id", Integer, primary_key=True),
    Column("production_id", ForeignKey("oee_production.id"), nullable=False),
    Column("reason", String(80), nullable=False),
    Column("minutes", Float, nullable=False),
)


def connect(url=None):
    """Open the database and create any missing tables.

    Sample data is only ever added to the default local SQLite file.
    """
    url = url or os.environ.get("OEE_DATABASE_URL")
    use_default = url is None
    if use_default:
        DB_PATH.parent.mkdir(exist_ok=True)
        url = URL.create("sqlite", database=str(DB_PATH))
    engine = create_engine(url)
    meta.create_all(engine)
    if use_default and load_machines(engine).empty:
        from .sample import seed
        seed(engine)
    return engine


def load_machines(engine) -> pd.DataFrame:
    with engine.connect() as con:
        return pd.read_sql(select(machines).order_by(machines.c.name), con)


def load_production(engine) -> pd.DataFrame:
    """One row per machine, shift and day, with its total downtime."""
    stops = (select(downtime.c.production_id,
                    func.sum(downtime.c.minutes).label("downtime_min"))
             .group_by(downtime.c.production_id).subquery())
    query = (select(production,
                    func.coalesce(stops.c.downtime_min, 0.0).label("downtime_min"))
             .outerjoin(stops, stops.c.production_id == production.c.id))
    with engine.connect() as con:
        df = pd.read_sql(query, con)
    df["date"] = pd.to_datetime(df["date"])
    return df


def load_downtime(engine) -> pd.DataFrame:
    with engine.connect() as con:
        return pd.read_sql(
            select(downtime.c.production_id, downtime.c.reason, downtime.c.minutes), con)


def add_machine(engine, name: str, ideal_cycle_sec: float):
    name = name.strip()
    if not name or ideal_cycle_sec <= 0:
        raise ValueError("Enter a machine name and an ideal cycle time above 0.")
    try:
        with engine.begin() as con:
            con.execute(insert(machines).values(name=name, ideal_cycle_sec=ideal_cycle_sec))
    except IntegrityError:
        raise ValueError(f"{name} already exists.") from None


def add_record(engine, *, date, shift, machine, planned_min, total_count,
               good_count, stops: dict[str, float]):
    """Validate and save one shift record with its downtime."""
    problems = validate_record(planned_min, sum(stops.values()), total_count, good_count)
    if problems:
        raise ValueError(" ".join(problems))
    try:
        with engine.begin() as con:
            cycle = con.execute(select(machines.c.ideal_cycle_sec)
                                .where(machines.c.name == machine)).scalar_one()
            key = con.execute(insert(production).values(
                date=date, shift=shift, machine=machine, planned_min=planned_min,
                ideal_cycle_sec=cycle, total_count=total_count,
                good_count=good_count, source="entered")).inserted_primary_key[0]
            rows = [{"production_id": key, "reason": r, "minutes": m}
                    for r, m in stops.items() if m > 0]
            if rows:
                con.execute(insert(downtime), rows)
    except IntegrityError:
        raise ValueError(
            f"There is already a record for {machine}, {shift} shift on {date}.") from None


def clear_sample(engine):
    """Delete sample records only. Machines and entered records are kept."""
    ids = select(production.c.id).where(production.c.source == "sample")
    with engine.begin() as con:
        con.execute(delete(downtime).where(downtime.c.production_id.in_(ids)))
        con.execute(delete(production).where(production.c.source == "sample"))
