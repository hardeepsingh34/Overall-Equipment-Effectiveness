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


class LossRow(BaseModel):
    machine: str
    category: str  # level 1
    reason: str
    seconds: float
    count: int


class RejectReasonRow(BaseModel):
    machine: str
    reason: str
    quantity: int


class WaterfallStep(BaseModel):
    name: str
    seconds: float  # below 0 for a loss
    is_total: bool


class StopRow(BaseModel):
    machine: str
    start: datetime
    end: datetime
    state: str
    category: str
    reason: str


class CallRow(BaseModel):
    machine: str
    kind: str
    count: int
    answer_sec: float | None  # average time until somebody answered
    solve_sec: float | None  # average time until it was solved


class Report(BaseModel):
    first: date
    last: date
    totals: Totals
    days: list[DayTotals]
    machines: list[MachineTotals]
    shifts: list[ShiftRow]
    losses: list[LossRow]  # idle, stopped and breakdown time, longest first
    waterfall: list[WaterfallStep]
    reject_reasons: list[RejectReasonRow]
    calls: list[CallRow]
