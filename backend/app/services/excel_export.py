"""Turns a report into an Excel file."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.schemas.report import Report, StopRow, Totals

PERCENT, COUNT, MINUTES, DAY, MOMENT = "0.0%", "#,##0", "#,##0.0", "dd-mm-yyyy", "dd-mm-yyyy hh:mm"
_FIGURES = [("OEE", PERCENT), ("Availability", PERCENT), ("Performance", PERCENT), ("Quality", PERCENT),
            ("Total parts", COUNT), ("Good parts", COUNT), ("Rejected", COUNT),
            ("Target", COUNT), ("Target reached", PERCENT),
            ("Planned (min)", MINUTES), ("Running (min)", MINUTES), ("Stopped (min)", MINUTES),
            ("Breakdown (min)", MINUTES),
            ("Shutdown (min)", MINUTES), ("No data (min)", MINUTES)]


def _figures(t: Totals) -> list:
    return [t.oee, t.availability, t.performance, t.quality, t.total, t.good, t.rejected, t.target, t.attainment,
            *(seconds / 60 for seconds in (t.planned_sec, t.run_sec, t.stopped_sec, t.breakdown_sec, t.shutdown_sec,
                                           t.no_data_sec))]


def _sheet(book: Workbook, title: str, columns: list[tuple[str, str | None]], rows: list[list]) -> None:
    sheet = book.create_sheet(title)
    sheet.append([name for name, _ in columns])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2370CD")
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for number, row in enumerate(rows, 2):
        for column, value in enumerate(row, 1):
            cell = sheet.cell(number, column, value)
            if isinstance(value, str):
                cell.data_type = "s"  # a name starting with "=" must never become a formula
            elif columns[column - 1][1]:
                cell.number_format = columns[column - 1][1]
    for column, (name, _) in enumerate(columns, 1):
        longest = max([len(name) / 1.5, *(len(r[column - 1]) for r in rows if isinstance(r[column - 1], str))])
        sheet.column_dimensions[get_column_letter(column)].width = min(45, max(13, longest + 3))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def to_excel(report: Report, stops: list[StopRow]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    _sheet(book, "Machines", [("Machine", None), *_FIGURES],
           [[m.machine, *_figures(m)] for m in report.machines]
           + ([["All machines", *_figures(report.totals)]] if len(report.machines) > 1 else []))
    _sheet(book, "Days", [("Date", DAY), *_FIGURES], [[d.date, *_figures(d)] for d in report.days])
    for title, periods in (("Weeks", report.weeks), ("Months", report.months)):
        if len(periods) > 1:
            _sheet(book, title, [("Starting", DAY), *_FIGURES], [[d.date, *_figures(d)] for d in periods])
    if report.hours:
        _sheet(book, "Hours", [("Hour", MOMENT), ("Shift", None), ("Machine", None), ("Good parts", COUNT),
                               ("Target", COUNT), ("Rejected", COUNT), ("OEE", PERCENT)],
               [[h.start.replace(tzinfo=None), h.shift, h.machine, h.good, h.target, h.rejected, h.oee] for h in report.hours])
    _sheet(book, "Shifts", [("Date", DAY), ("Shift", None), ("Machine", None), *_FIGURES],
           [[s.date, s.shift, s.machine, *_figures(s)] for s in report.shifts])
    _sheet(book, "Losses", [("Machine", None), ("Category", None), ("Reason", None), ("Minutes", MINUTES),
                            ("Stops", COUNT)],
           [[r.machine, r.category, r.reason, r.seconds / 60, r.count] for r in report.losses])
    planned = report.waterfall[0].seconds if report.waterfall else 1
    _sheet(book, "Waterfall", [("Step", None), ("Minutes", MINUTES), ("Of planned time", PERCENT)],
           [[w.name, w.seconds / 60, w.seconds / planned] for w in report.waterfall])
    _sheet(book, "Reject reasons", [("Machine", None), ("Reason", None), ("Parts", COUNT)],
           [[r.machine, r.reason, r.quantity] for r in report.reject_reasons])
    _sheet(book, "Andon calls", [("Machine", None), ("Call", None), ("Calls", COUNT),
                                 ("Average answer (min)", MINUTES), ("Average solution (min)", MINUTES)],
           [[c.machine, c.kind, c.count, *(None if x is None else x / 60 for x in (c.answer_sec, c.solve_sec))]
            for c in report.calls])
    # Excel has no time zones, so these are clock times in the plant.
    _sheet(book, "Stops", [("Machine", None), ("Start", MOMENT), ("End", MOMENT), ("Minutes", MINUTES),
                           ("Type", None), ("Category", None), ("Reason", None)],
           [[x.machine, x.start.replace(tzinfo=None), x.end.replace(tzinfo=None),
             (x.end - x.start).total_seconds() / 60, x.state.capitalize(), x.category, x.reason] for x in stops])
    out = BytesIO()
    book.save(out)
    return out.getvalue()
