"""Works out which shift is on at a given time. No database access here."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.models import Shift, ShiftSchedule

Period = tuple[datetime, datetime]
DAY = 24 * 60


def local(day: date, at: time) -> datetime:
    """A clock time in the plant, using this PC's time zone."""
    return datetime.combine(day, at).astimezone()


@dataclass(frozen=True)
class ShiftRun:
    """One shift on one date."""
    shift_id: int
    name: str
    date: date  # the day it started
    start: datetime
    end: datetime
    breaks: tuple[Period, ...]

    @property
    def start_time(self) -> time:
        """Clock time in the plant. Together with the date, it identifies the shift in a plan."""
        return self.start.astimezone().time()

    def working_periods(self, until: datetime) -> list[Period]:
        """The shift up to a moment, without its breaks."""
        periods, start = [], self.start
        for pause_start, pause_end in sorted(self.breaks):
            periods.append((start, pause_start))
            start = max(start, pause_end)
        periods.append((start, self.end))
        return [(a, min(b, until)) for a, b in periods if a < min(b, until)]


def run_of(shift: Shift, day: date) -> ShiftRun:
    def place(at: time) -> datetime:
        # Times before the start belong to the next day of a night shift.
        return local(day if at >= shift.start_time else day + timedelta(days=1), at)

    start = local(day, shift.start_time)
    end = place(shift.end_time)
    breaks = tuple((place(b.start_time), min(place(b.end_time), end)) for b in shift.breaks)
    return ShiftRun(shift.id, shift.name, day, start, end, breaks)


def runs_on(schedules: Iterable[ShiftSchedule], day: date) -> list[ShiftRun]:
    started = [s for s in schedules if s.effective_from <= day]
    if not started:
        return []
    schedule = max(started, key=lambda s: s.effective_from)
    return [run_of(s, day) for s in schedule.shifts if s.working_days >> day.weekday() & 1]


def current_run(schedules: Sequence[ShiftSchedule], now: datetime) -> ShiftRun | None:
    today = now.astimezone().date()
    runs = [r for day in (today - timedelta(days=1), today) for r in runs_on(schedules, day)
            if r.start <= now < r.end]
    return max(runs, key=lambda r: r.start, default=None)


def _minutes(at: time) -> int:
    return at.hour * 60 + at.minute


def check_shifts(shifts) -> None:
    """Raise ValueError if shifts overlap or a break is outside its shift."""
    week: list[tuple[int, int, str]] = []
    for shift in shifts:
        start = _minutes(shift.start_time)
        length = (_minutes(shift.end_time) - start) % DAY
        if not length:
            raise ValueError(f"{shift.name}: the start and end are the same.")
        taken = []
        for pause in shift.breaks:
            first = (_minutes(pause.start_time) - start) % DAY
            last = first + (_minutes(pause.end_time) - _minutes(pause.start_time)) % DAY
            if first == last or last > length:
                raise ValueError(f"{shift.name}: the break '{pause.name}' is not inside the shift.")
            if any(first < b and a < last for a, b in taken):
                raise ValueError(f"{shift.name}: two breaks overlap.")
            taken.append((first, last))
        if sum(b - a for a, b in taken) >= length:
            raise ValueError(f"{shift.name}: the breaks fill the whole shift.")
        for day in range(7):
            if shift.working_days >> day & 1:
                week.append((day * DAY + start, day * DAY + start + length, shift.name))
    if not week:
        raise ValueError("Add at least one shift with a working day.")
    week.sort()
    first = week[0]
    following = [*week[1:], (first[0] + 7 * DAY, first[1] + 7 * DAY, first[2])]
    for (_, end, name), (start, _, other) in zip(week, following):
        if start < end:
            raise ValueError(f"{name} and {other} overlap.")


def previous_run(schedules: Sequence[ShiftSchedule], now: datetime) -> ShiftRun | None:
    """The last shift that has ended, looking back up to a week."""
    today = now.astimezone().date()
    for back in range(8):
        # A night shift that started the day before can end later than any of these.
        runs = [r for n in (back, back + 1) for r in runs_on(schedules, today - timedelta(days=n))
                if r.end <= now]
        if runs:
            return max(runs, key=lambda r: r.end)
    return None
