from datetime import date, datetime

from pydantic import BaseModel


class Totals(BaseModel):
    oee: float | None
    availability: float | None
    performance: float | None
    quality: float | None
    total: int
    good: int
    rejected: int
    target: int | None  # good parts planned, in the shifts that had a plan
    attainment: float | None  # good parts made in those shifts / target
    planned_sec: float
    run_sec: float
    stopped_sec: float
    breakdown_sec: float
    shutdown_sec: float
    no_data_sec: float


class DayTotals(Totals):
    date: date


class MachineTotals(Totals):
    machine_id: int
    machine: str


class ShiftRow(Totals):
    date: date
    shift: str
    machine: str


class BreakdownReasonRow(BaseModel):
    machine: str
    reason: str
    seconds: float
    count: int


class RejectReasonRow(BaseModel):
    machine: str
    reason: str
    quantity: int


class BreakdownRow(BaseModel):
    machine: str
    start: datetime
    end: datetime
    reason: str


class Report(BaseModel):
    first: date
    last: date
    totals: Totals
    days: list[DayTotals]
    machines: list[MachineTotals]
    shifts: list[ShiftRow]
    breakdown_reasons: list[BreakdownReasonRow]
    reject_reasons: list[RejectReasonRow]
