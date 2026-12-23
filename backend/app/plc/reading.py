"""Turns raw PLC values into one reading of a machine."""

import math
from dataclasses import dataclass, field

from app.core.errors import PlcError

from .address import Address
from .client import AddressError, PlcReader
from .oee_db import REJECT_REASONS, Status

MAX_SPAN = 200  # bytes that fit in one S7-1200 answer
_STATES = {Status.RUNNING: "running", Status.IDLE: "idle", Status.BREAKDOWN: "breakdown",
           Status.SHUTDOWN: "shutdown"}


@dataclass(frozen=True)
class Tag:
    address: Address
    scale: float = 1


@dataclass(frozen=True)
class Reading:
    state: str | None  # None: this line sends no status, only a count
    counters: dict[str, int]  # total_count, reject_count, reject_reason_1 ...
    breakdown_code: int = 0
    ideal_cycle_sec: float | None = None
    heartbeat: int | None = None


@dataclass
class _Span:
    db: int
    start: int
    end: int
    names: list[str] = field(default_factory=list)


def _spans(tags: dict[str, Tag]) -> list[_Span]:
    """Groups nearby addresses, so values that belong together are read together."""
    spans: list[_Span] = []
    for name, tag in sorted(tags.items(), key=lambda t: (t[1].address.db_number, t[1].address.byte_offset)):
        a = tag.address
        end = a.byte_offset + a.size
        if not spans or spans[-1].db != a.db_number or end - spans[-1].start > MAX_SPAN:
            spans.append(_Span(a.db_number, a.byte_offset, end))
        spans[-1].end = max(spans[-1].end, end)
        spans[-1].names.append(name)
    return spans


def read_values(reader: PlcReader, tags: dict[str, Tag]) -> dict[str, float | bool]:
    values: dict[str, float | bool] = {}
    for span in _spans(tags):
        try:
            raw = reader.read(span.db, span.start, span.end - span.start)
            chunks = {n: raw[tags[n].address.byte_offset - span.start:] for n in span.names}
        except AddressError:
            chunks = {}  # one bad address: read them one by one and keep the good ones
            for name in span.names:
                a = tags[name].address
                try:
                    chunks[name] = reader.read(a.db_number, a.byte_offset, a.size)
                except AddressError:
                    continue
        for name, chunk in chunks.items():
            value = tags[name].address.decode(chunk)
            values[name] = value if isinstance(value, bool) else value * tags[name].scale
    return values


def _state(values: dict) -> str:
    if "status" in values:
        code = round(values["status"])
        if code not in _STATES:
            raise PlcError(f"The PLC sent an unknown status code, {code}.")
        return _STATES[code]
    if "running" not in values:
        raise PlcError("The machine status could not be read. Check its address.")
    for name in ("breakdown", "shutdown", "running"):
        if values.get(name):
            return name
    return "idle"


def to_reading(values: dict, count_only: bool = False) -> Reading:
    state = None if count_only else _state(values)
    if "total_count" not in values:
        raise PlcError("The total count could not be read. Check its address.")
    names = ["total_count", "reject_count", *(f"reject_reason_{n}" for n in range(1, REJECT_REASONS + 1))]
    cycle = values.get("ideal_cycle_sec")
    return Reading(
        state=state, counters={n: round(values[n]) for n in names if n in values},
        breakdown_code=round(values.get("breakdown_reason", 0)),
        ideal_cycle_sec=cycle if cycle and math.isfinite(cycle) and cycle > 0 else None,
        heartbeat=int(values["heartbeat"]) if "heartbeat" in values else None)
