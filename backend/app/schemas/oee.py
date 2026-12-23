from datetime import datetime

from pydantic import BaseModel

from .andon import CallOut


class ShiftOut(BaseModel):
    name: str
    start: datetime
    end: datetime


class ReasonAmount(BaseModel):
    reason: str
    amount: float  # seconds for breakdowns, parts for rejects


class HourOut(BaseModel):
    start: datetime
    target: float | None = None  # good parts planned for the whole hour
    total: int
    good: int
    rejected: int
    oee: float | None
    availability: float | None
    performance: float | None
    quality: float | None


class RecentBreakdown(BaseModel):
    start: datetime
    seconds: float
    ongoing: bool
    reason: str | None


class LiveMachine(BaseModel):
    id: int
    name: str
    state: str
    since: datetime | None = None
    reason: str | None = None
    error: str | None = None
    oee: float | None = None
    availability: float | None = None
    performance: float | None = None
    quality: float | None = None
    total: int | None = None
    good: int | None = None
    rejected: int | None = None
    run_sec: float = 0
    idle_sec: float = 0
    stopped_sec: float = 0
    calls: list[CallOut] = []  # Andon: what this machine needs now
    part: str | None = None  # the part running now
    target: int | None = None  # good parts planned for the whole shift
    expected: int | None = None  # good parts planned up to now
    ahead: int | None = None  # good parts compared with that; below 0 means behind
    breakdown_sec: float = 0
    shutdown_sec: float = 0
    no_data_sec: float = 0
    reject_reasons: list[ReasonAmount] = []
    breakdown_reasons: list[ReasonAmount] = []
    loss_reasons: list[ReasonAmount] = []  # every kind of stop
    category_reasons: list[ReasonAmount] = []  # the same time by 4M category
    hourly: list[HourOut] = []
    recent_breakdowns: list[RecentBreakdown] = []  # newest first
    tags: dict[str, bool | int | float | None] = {}  # extra values, by "address|type"
    timeline: list[tuple[str, float, float]] = []  # state, from, to; 0 to 1 across the shift


class LiveOut(BaseModel):
    time: datetime
    shift: ShiftOut | None
    collector_running: bool
    machines: list[LiveMachine]
