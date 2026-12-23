"""Reports over finished shifts. Totals add up times and parts, never averages of percentages."""

from collections.abc import Iterable
from datetime import date

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import ShiftSummary
from app.repositories.report_repository import ReportRepository, Window
from app.schemas.report import (BreakdownReasonRow, BreakdownRow, DayTotals, MachineTotals,
                                RejectReasonRow, Report, ShiftRow, Totals)

from .oee_calculation import Figures
from .shift_calendar import run_of

MAX_DAYS = 366
MAX_BREAKDOWNS = 50_000
NO_REASON = "No reason given"
_SUMS = ("planned_sec", "run_sec", "breakdown_sec", "shutdown_sec", "no_data_sec", "total", "rejected")


def add_up(summaries: Iterable[ShiftSummary]) -> dict:
    """The fields of Totals for any number of shifts."""
    result = Figures()
    for s in summaries:
        for name in _SUMS:
            setattr(result, name, getattr(result, name) + getattr(s, name))
        if s.ideal_sec is None:
            result.ideal_sec = None  # the ideal cycle time was unknown, so Performance is too
        elif result.ideal_sec is not None:
            result.ideal_sec += s.ideal_sec
    return {name: getattr(result, name) for name in Totals.model_fields}


class ReportService:
    def __init__(self, session: Session):
        self.repository = ReportRepository(session)

    def _load(self, first: date, last: date, plc_id: int | None):
        if last < first:
            raise AppError("The last day is before the first day.")
        if (last - first).days >= MAX_DAYS:
            raise AppError("Choose a period of up to one year.")
        rows = self.repository.summaries(first, last, plc_id)
        runs = [(summary.plc_id, run_of(shift, summary.shift_date)) for summary, shift, _ in rows]
        working: list[Window] = [(plc, a, b) for plc, run in runs for a, b in run.working_periods(run.end)]
        whole: list[Window] = [(plc, run.start, run.end) for plc, run in runs]
        return rows, working, whole, {summary.plc_id: name for summary, _, name in rows}

    def report(self, first: date, last: date, plc_id: int | None = None) -> Report:
        rows, working, whole, names = self._load(first, last, plc_id)
        summaries = [summary for summary, _, _ in rows]
        logged = self.repository.reject_reasons(whole)
        rejects = [RejectReasonRow(machine=names[plc], reason=reason or NO_REASON, quantity=quantity)
                   for plc, reason, quantity in logged]
        for plc, name in names.items():
            missing = (sum(s.rejected for s in summaries if s.plc_id == plc)
                       - sum(r.quantity for r in rejects if r.machine == name))
            if missing > 0:
                rejects.append(RejectReasonRow(machine=name, reason=NO_REASON, quantity=missing))
        return Report(
            first=first, last=last, totals=Totals(**add_up(summaries)),
            days=[DayTotals(date=day, **add_up(s for s in summaries if s.shift_date == day))
                  for day in sorted({s.shift_date for s in summaries})],
            machines=[MachineTotals(machine_id=plc, machine=name,
                                    **add_up(s for s in summaries if s.plc_id == plc))
                      for plc, name in names.items()],
            shifts=[ShiftRow(date=summary.shift_date, shift=shift.name, machine=name, **add_up([summary]))
                    for summary, shift, name in rows],
            breakdown_reasons=[BreakdownReasonRow(machine=names[plc], reason=reason or NO_REASON,
                                                  seconds=seconds, count=count)
                               for plc, reason, seconds, count in self.repository.breakdown_reasons(working)],
            reject_reasons=rejects)

    def breakdowns(self, first: date, last: date, plc_id: int | None = None) -> list[BreakdownRow]:
        _, working, _, names = self._load(first, last, plc_id)
        return [BreakdownRow(machine=names[plc], start=start.astimezone(), end=end.astimezone(),
                             reason=reason or NO_REASON)
                for plc, start, end, reason, _ in self.repository.breakdowns(working, MAX_BREAKDOWNS)]
