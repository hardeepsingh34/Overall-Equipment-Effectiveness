"""Reports over finished shifts. Totals add up times and parts, never averages of percentages."""

from collections.abc import Callable, Iterable
from datetime import date, time, timedelta

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ShiftSummary
from app.repositories.andon_repository import AndonRepository
from app.repositories.report_repository import ReportRepository, Window
from app.schemas.report import (CallRow, DayTotals, HourRow, LossRow, MachineTotals, RejectReasonRow, Report, ShiftRow,
                                StopRow, Totals, WaterfallStep)

from .losses import NO_REASON, category_name, waterfall
from .oee_calculation import Figures
from .oee_service import OeeService
from .shift_calendar import local, run_of

MAX_DAYS = 366
MAX_STOPS = 50_000
_SUMS = ("planned_sec", "run_sec", "stopped_sec", "breakdown_sec", "shutdown_sec", "no_data_sec", "total", "rejected")


def add_up(shifts: Iterable[tuple[ShiftSummary, int | None]]) -> dict:
    """The fields of Totals for any number of shifts, each with its planned quantity."""
    result = Figures()
    target = made = 0
    for s, planned in shifts:
        if planned:
            target, made = target + planned, made + s.total - s.rejected
        for name in _SUMS:
            setattr(result, name, getattr(result, name) + getattr(s, name))
        if s.ideal_sec is None:
            result.ideal_sec = None  # the ideal cycle time was unknown, so Performance is too
        elif result.ideal_sec is not None:
            result.ideal_sec += s.ideal_sec
    return {"target": target or None, "target_good": made if target else None, "attainment": made / target if target else None,
            **{name: getattr(result, name) for name in Totals.model_fields if name not in ("target", "target_good", "attainment")}}


def by_period(planned: list[tuple[ShiftSummary, int | None]], start_of: Callable[[date], date]) -> list[DayTotals]:
    """Totals for each day, week or month, given the first day of the one a date is in."""
    groups: dict[date, list] = {}
    for row in planned:
        groups.setdefault(start_of(row[0].shift_date), []).append(row)
    return [DayTotals(date=start, **add_up(groups[start])) for start in sorted(groups)]


class ReportService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = ReportRepository(session)

    def _load(self, first: date, last: date, plc_id: int | None):
        if last < first:
            raise AppError("The last day is before the first day.")
        if (last - first).days >= MAX_DAYS:
            raise AppError("Choose a period of up to one year.")
        rows = self.repository.summaries(first, last, plc_id)
        runs = [(summary.plc_id, run_of(shift, summary.shift_date)) for summary, shift, *_ in rows]
        working: list[Window] = [(plc, a, b) for plc, run in runs for a, b in run.working_periods(run.end)]
        whole: list[Window] = [(plc, run.start, run.end) for plc, run in runs]
        return rows, working, whole, {summary.plc_id: name for summary, _, name, _ in rows}

    def report(self, first: date, last: date, plc_id: int | None = None) -> Report:
        rows, working, whole, names = self._load(first, last, plc_id)
        summaries = [row[0] for row in rows]
        planned = [(row[0], row[3]) for row in rows]
        logged = self.repository.reject_reasons(whole)
        rejects = [RejectReasonRow(machine=names[plc], reason=reason or NO_REASON, quantity=quantity)
                   for plc, reason, quantity in logged]
        for plc, name in names.items():
            missing = (sum(s.rejected for s in summaries if s.plc_id == plc)
                       - sum(r.quantity for r in rejects if r.machine == name))
            if missing > 0:
                rejects.append(RejectReasonRow(machine=name, reason=NO_REASON, quantity=missing))
        losses = [LossRow(machine=names[plc], category=category_name(category, reason), reason=reason or NO_REASON,
                          seconds=seconds, count=count)
                  for plc, category, reason, seconds, count in self.repository.losses(working)]
        totals = Totals(**add_up(planned))
        steps = waterfall(totals.planned_sec, totals.run_sec, totals.performance, totals.oee,
                          [(x.category, x.seconds) for x in losses]) if totals.planned_sec > 0 else []
        return Report(
            first=first, last=last, totals=totals, losses=losses,
            waterfall=[WaterfallStep(name=name, seconds=seconds, is_total=total) for name, seconds, total in steps],
            days=by_period(planned, lambda day: day),
            weeks=by_period(planned, lambda day: day - timedelta(days=day.weekday())),
            months=by_period(planned, lambda day: day.replace(day=1)),
            hours=self._hours(rows) if first == last else [],
            machines=[MachineTotals(machine_id=plc, machine=name,
                                    **add_up(p for p in planned if p[0].plc_id == plc))
                      for plc, name in names.items()],
            shifts=[ShiftRow(date=summary.shift_date, shift=shift.name, machine=name, **add_up([(summary, target)]))
                    for summary, shift, name, target in rows],
            reject_reasons=rejects, calls=self._calls(first, last, plc_id))

    def _hours(self, rows) -> list[HourRow]:
        service = OeeService(self.session)
        return [HourRow(shift=shift.name, machine=name, **hour.model_dump())
                for summary, shift, name, target in rows
                for hour in service.hours(summary.plc_id, run_of(shift, summary.shift_date), target)]

    def _calls(self, first: date, last: date, plc_id: int | None) -> list[CallRow]:
        start, end = local(first, time(0)), local(last + timedelta(days=1), time(0))
        return [CallRow(machine=name, kind=kind.capitalize(), count=count, answer_sec=answer, solve_sec=solve)
                for name, kind, count, answer, solve in AndonRepository(self.session).totals(start, end, plc_id)]

    def stops(self, first: date, last: date, plc_id: int | None = None) -> list[StopRow]:
        _, working, _, names = self._load(first, last, plc_id)
        return [StopRow(machine=names[plc], start=start.astimezone(), end=end.astimezone(), state=state,
                        category=category_name(category, reason), reason=reason or NO_REASON)
                for plc, start, end, state, category, reason, _ in self.repository.stops(working, MAX_STOPS)]
