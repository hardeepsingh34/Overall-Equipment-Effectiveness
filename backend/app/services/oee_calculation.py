"""The OEE calculation. No database access here.

    Availability = running time / planned time
    Performance  = ideal cycle time x parts / running time
    Quality      = good parts / all parts
    OEE          = Availability x Performance x Quality

Planned time is the shift less its breaks. Time without data is left out, because
nobody knows what the machine did. Shutdowns count as lost time unless the admin
turns that off. Only parts made in planned time count towards Performance, but the
part totals cover the whole shift.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from .shift_calendar import Period


@dataclass(frozen=True)
class StatePeriod:
    state: str
    start: datetime
    end: datetime
    reason: str | None = None
    category: str | None = None


@dataclass(frozen=True)
class MinuteCount:
    minute: datetime
    total: int
    rejected: int
    ideal_sec: float | None


@dataclass
class Figures:
    planned_sec: float = 0
    run_sec: float = 0
    idle_sec: float = 0
    stopped_sec: float = 0
    breakdown_sec: float = 0
    shutdown_sec: float = 0
    no_data_sec: float = 0
    ideal_sec: float | None = 0
    total: int = 0
    rejected: int = 0
    breakdown_reasons: dict[str | None, float] = field(default_factory=dict)
    # Idle, stopped and breakdown time by (4M category, reason).
    losses: dict[tuple[str | None, str | None], float] = field(default_factory=dict)

    @property
    def good(self) -> int:
        return self.total - self.rejected

    @property
    def availability(self) -> float | None:
        return self.run_sec / self.planned_sec if self.planned_sec > 0 else None

    @property
    def performance(self) -> float | None:
        if self.ideal_sec is None or self.run_sec <= 0:
            return None
        return self.ideal_sec / self.run_sec

    @property
    def quality(self) -> float | None:
        return self.good / self.total if self.total > 0 else None

    @property
    def oee(self) -> float | None:
        if self.planned_sec <= 0:
            return None
        if self.run_sec <= 0 or (self.total == 0 and self.ideal_sec is not None):
            return 0.0  # planned time with nothing made
        if self.performance is None or self.quality is None:
            return None
        return self.availability * self.performance * self.quality


def timeline(states: list[StatePeriod], start: datetime, end: datetime, until: datetime,
             steps: int = 240) -> list[tuple[str, float, float]]:
    """States over a shift as (state, from, to), where 0 is its start and 1 its end.

    The shift is cut into equal steps showing whichever state lasted longest, so
    the result stays small however often a machine stops.
    """
    length = (end - start) / steps
    result: list[tuple[str, float, float]] = []
    index = 0
    for step in range(steps):
        period = (start + step * length, min(start + (step + 1) * length, until))
        if period[0] >= until:
            break
        while index < len(states) and states[index].end <= period[0]:
            index += 1
        time_in: dict[str, float] = {}
        for state in states[index:]:
            if state.start >= period[1]:
                break
            time_in[state.state] = time_in.get(state.state, 0) + _overlap(period, (state.start, state.end))
        name = max(time_in, key=time_in.get) if any(time_in.values()) else "no_data"
        if result and result[-1][0] == name:
            result[-1] = (name, result[-1][1], (step + 1) / steps)
        else:
            result.append((name, step / steps, (step + 1) / steps))
    return result


def _overlap(a: Period, b: Period) -> float:
    return max(0.0, (min(a[1], b[1]) - max(a[0], b[0])).total_seconds())


def calculate(working: list[Period], states: Iterable[StatePeriod], counts: Iterable[MinuteCount],
              logged_rejects: int, shutdown_reduces_oee: bool) -> Figures:
    result = Figures()
    for state in states:
        seconds = sum(_overlap(period, (state.start, state.end)) for period in working)
        if state.state == "running":
            result.run_sec += seconds
        elif state.state in ("idle", "stopped", "breakdown", "shutdown"):
            name = f"{state.state}_sec"
            setattr(result, name, getattr(result, name) + seconds)
        if state.state in ("idle", "stopped", "breakdown") and seconds:
            key = (state.category, state.reason)
            result.losses[key] = result.losses.get(key, 0) + seconds
        if state.state == "breakdown" and seconds:
            reasons = result.breakdown_reasons
            reasons[state.reason] = reasons.get(state.reason, 0) + seconds

    known = result.run_sec + result.idle_sec + result.stopped_sec + result.breakdown_sec + result.shutdown_sec
    length = sum((end - start).total_seconds() for start, end in working)
    result.no_data_sec = max(0.0, length - known)
    result.planned_sec = known if shutdown_reduces_oee else known - result.shutdown_sec

    for count in counts:
        result.total += count.total
        result.rejected += count.rejected
        if count.total and any(start <= count.minute < end for start, end in working):
            if count.ideal_sec is None:
                result.ideal_sec = None
            elif result.ideal_sec is not None:
                result.ideal_sec += count.ideal_sec
    # A PLC without a reject counter relies on what operators enter.
    result.rejected = min(result.total, max(result.rejected, logged_rejects))
    return result
