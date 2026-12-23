from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .oee import ShiftOut

ShiftChoice = Literal["current", "previous"]


class OperatorMachine(BaseModel):
    id: int
    name: str
    state: str
    missing_reasons: int


class ReasonChoice(BaseModel):
    id: int
    code: int
    text: str


class Breakdown(BaseModel):
    id: int
    started_at: datetime
    ended_at: datetime | None
    reason_id: int | None
    reason: str | None
    editable: bool


class RejectEntry(BaseModel):
    id: int
    recorded_at: datetime
    reason: str | None
    quantity: int
    username: str | None


class OperatorShift(BaseModel):
    machine_id: int
    machine_name: str
    shift: ShiftOut | None
    breakdowns: list[Breakdown] = []
    breakdown_reasons: list[ReasonChoice] = []
    rejects_by_operator: bool = False
    reject_reasons: list[ReasonChoice] = []
    reject_entries: list[RejectEntry] = []
    total: int = 0
    rejected: int = 0  # counted by the PLC, or entered here if that is more
    explained: int = 0  # entered here with a reason


class BreakdownReason(BaseModel):
    reason_id: int


class RejectIn(BaseModel):
    shift: ShiftChoice = "current"
    reason_id: int
    quantity: int = Field(ge=1, le=100_000)
