"""Turns a report into a PDF for printing, meetings and the daily email."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.report import Report, Totals

INK, MUTED, BORDER = HexColor("#191919"), HexColor("#666666"), HexColor("#dddddd")
BLUE, LOSS = HexColor("#2370cd"), HexColor("#f47230")
MARGIN = 14 * mm
WIDTH = landscape(A4)[0] - 2 * MARGIN
MOST_SHIFTS, MOST_DAYS, TOP = 60, 45, 10
FONTS = Path("C:/Windows/Fonts")


@lru_cache
def _fonts() -> tuple[str, str]:
    """Arial knows far more letters than the fonts built into PDF."""
    try:
        pdfmetrics.registerFont(TTFont("Arial", FONTS / "arial.ttf"))
        pdfmetrics.registerFont(TTFont("Arial-Bold", FONTS / "arialbd.ttf"))
        return "Arial", "Arial-Bold"
    except Exception:  # not Windows, or the font is missing
        return "Helvetica", "Helvetica-Bold"


def percent(value: float | None) -> str:
    return "–" if value is None else f"{value:.1%}"


def number(value: float | None) -> str:
    return "–" if value is None else f"{value:,.0f}"


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "–"
    minutes = round(seconds / 60)
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60} min"


_COLUMNS = [("OEE", lambda t: percent(t.oee)), ("Avail.", lambda t: percent(t.availability)),
            ("Perf.", lambda t: percent(t.performance)), ("Quality", lambda t: percent(t.quality)),
            ("Total", lambda t: number(t.total)), ("Rejected", lambda t: number(t.rejected)),
            ("Target", lambda t: number(t.target)), ("Reached", lambda t: percent(t.attainment)),
            ("Stopped", lambda t: duration(t.stopped_sec)), ("Breakdown", lambda t: duration(t.breakdown_sec))]


class _Page:
    def __init__(self):
        self.font, self.bold = _fonts()
        base = ParagraphStyle("text", fontName=self.font, fontSize=8.5, leading=11, textColor=INK)
        self.text = base
        self.right = ParagraphStyle("right", base, alignment=TA_RIGHT)
        self.muted = ParagraphStyle("muted", base, textColor=MUTED)
        self.title = ParagraphStyle("title", base, fontName=self.bold, fontSize=17, leading=21)
        self.heading = ParagraphStyle("heading", base, fontName=self.bold, fontSize=11.5, leading=15, spaceAfter=4)
        self.big = ParagraphStyle("big", base, fontName=self.bold, fontSize=17, leading=21)

    def table(self, heads: Sequence[str], rows: Sequence[Sequence[str]], widths: Sequence[float], names: int = 1) -> Table:
        """The first columns are names and go left, the others are figures and go right."""
        def cells(row, head=False):
            muted = ParagraphStyle("head", self.muted, alignment=TA_RIGHT)
            return [Paragraph(escape(str(x)), (self.muted if head else self.text) if i < names else
                              (muted if head else self.right)) for i, x in enumerate(row)]
        total = sum(widths)
        table = Table([cells(heads, True), *(cells(r) for r in rows)], [w / total * WIDTH for w in widths], repeatRows=1)
        table.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDER), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
        return table

    def totals(self, heads: Sequence[str], rows: Sequence[tuple[Sequence[str], Totals]], widths: Sequence[float]) -> Table:
        return self.table([*heads, *(h for h, _ in _COLUMNS)],
                          [[*names, *(show(t) for _, show in _COLUMNS)] for names, t in rows],
                          [*widths, *([1.0] * len(_COLUMNS))], len(heads))

    def summary(self, t: Totals) -> Table:
        figures = [("OEE", percent(t.oee)), ("Availability", percent(t.availability)),
                   ("Performance", percent(t.performance)), ("Quality", percent(t.quality)),
                   ("Good parts", number(t.good)), ("Rejected", number(t.rejected)),
                   ("Target reached", percent(t.attainment))]
        table = Table([[[Paragraph(name, self.muted), Paragraph(value, self.big)] for name, value in figures]],
                      [WIDTH / len(figures)] * len(figures))
        table.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, BORDER), ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                                   ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        return table

    def _label(self, x, y, text, anchor="start", colour=INK, size=8) -> String:
        return String(x, y, text, fontName=self.font, fontSize=size, fillColor=colour, textAnchor=anchor)

    def trend(self, points: list[tuple[str, float | None]]) -> Drawing:
        height, left, bottom = 120, 34, 16
        plot, d = height - bottom - 14, Drawing(WIDTH, height)
        top = max([1.0, *(v for _, v in points if v is not None)])
        for part in (0, 0.25, 0.5, 0.75, 1):
            y = bottom + part / top * plot
            d.add(Line(left, y, WIDTH, y, strokeColor=BORDER, strokeWidth=0.5))
            d.add(self._label(left - 5, y - 3, f"{part:.0%}", "end", MUTED))
        step = (WIDTH - left) / len(points)
        every, line = max(1, -(-len(points) // 16)), []
        def x(i):
            return left + (i + 0.5) * step
        def flush():
            if len(line) > 2:
                d.add(PolyLine(list(line), strokeColor=BLUE, strokeWidth=1.5))
            line.clear()
        for i, (name, value) in enumerate(points):
            if i % every == 0:
                d.add(self._label(x(i), 4, name, "middle", MUTED))
            if value is None:
                flush()
            else:
                line.extend((x(i), bottom + value / top * plot))
        flush()
        for i, (_, value) in enumerate(points):
            if value is not None:
                y = bottom + value / top * plot
                d.add(Circle(x(i), y, 2.5, fillColor=BLUE, strokeColor=white, strokeWidth=0.8))
                if len(points) <= 16:
                    d.add(self._label(x(i), y + 5, percent(value), "middle"))
        return d

    def bars(self, rows: list[tuple[str, float, float, bool, str]]) -> Drawing:
        """Rows of (name, from, to, is a loss, text), all on one scale."""
        row, left, right = 15, 135, 120
        d = Drawing(WIDTH, row * len(rows))
        scale = (WIDTH - left - right) / max([1e-9, *(r[2] for r in rows)])
        for i, (name, low, high, loss, text) in enumerate(rows):
            y = row * (len(rows) - 1 - i)
            d.add(self._label(0, y + 4, name if len(name) <= 28 else name[:27] + "…"))
            d.add(Rect(left + low * scale, y + 2, max(1, (high - low) * scale), row - 5,
                       fillColor=LOSS if loss else BLUE, strokeColor=None))
            d.add(self._label(WIDTH, y + 4, text, "end"))
        return d


def _period(report: Report) -> str:
    first, last = (f"{d.day} {d:%B %Y}" for d in (report.first, report.last))
    return first if first == last else f"{first} to {last}"


def _trend_points(report: Report) -> tuple[str, list[tuple[str, float | None]]]:
    if len(report.days) <= MOST_DAYS:
        found, first = {d.date: d.oee for d in report.days}, report.days[0].date
        days = [first + timedelta(days=n) for n in range((report.days[-1].date - first).days + 1)]
        return "OEE by day", [(f"{d.day} {d:%b}", found.get(d)) for d in days]  # a day off leaves a gap
    if len(report.weeks) <= 27:
        return "OEE by week (starting on the date shown)", [(f"{d.date.day} {d.date:%b}", d.oee) for d in report.weeks]
    return "OEE by month", [(f"{d.date:%b %Y}", d.oee) for d in report.months]


def _ranked(amounts: Sequence[tuple[str, float]]) -> list[tuple[str, float, float]]:
    """(name, amount, share), largest first."""
    sums: dict[str, float] = {}
    for name, amount in amounts:
        sums[name] = sums.get(name, 0) + amount
    total = sum(sums.values())
    return [(n, a, a / total) for n, a in sorted(sums.items(), key=lambda x: -x[1])[:TOP] if a > 0]


def to_pdf(report: Report, machine: str | None = None) -> bytes:
    p, story = _Page(), []

    def section(title: str, *content) -> None:
        story.append(Spacer(1, 12))
        # A heading stays with its chart. A long table may continue on the next page.
        whole = [Paragraph(title, p.heading), *content]
        if isinstance(content[0], Drawing):
            story.append(KeepTogether(whole))
        else:
            whole[0].keepWithNext = True
            story.extend(whole)

    story += [Paragraph("Production report", p.title),
              Paragraph(escape(f"{_period(report)}, {machine or 'all machines'}"), p.muted), Spacer(1, 8)]
    if not report.shifts:
        story.append(Paragraph("No production was recorded in this period.", p.text))
    else:
        story.append(p.summary(report.totals))
        if len(report.machines) > 1:
            section("Machines", p.totals(["Machine"], [([m.machine], m) for m in report.machines], [2]))
        if len(report.days) > 1:
            title, points = _trend_points(report)
            section(title, p.trend(points))
        if report.waterfall:
            planned, level, bars = report.waterfall[0].seconds, 0.0, []
            for step in report.waterfall:
                start = 0.0 if step.is_total else level
                level = step.seconds if step.is_total else level + step.seconds
                sign = "" if step.is_total else "+" if step.seconds > 0 else "−"
                bars.append((step.name, min(start, level), max(start, level), not step.is_total and step.seconds <= 0,
                             f"{sign}{duration(abs(step.seconds))}  {abs(step.seconds) / planned:.1%}"))
            section("From planned time to good parts", p.bars(bars))
        for title, amounts, show in (
                ("Losses by category", [(x.category, x.seconds) for x in report.losses], duration),
                ("Losses by reason", [(x.reason, x.seconds) for x in report.losses], duration),
                ("Reject reasons", [(x.reason, x.quantity) for x in report.reject_reasons], number)):
            if ranked := _ranked(amounts):
                section(title, p.bars([(n, 0, a, False, f"{show(a)}  {share:.0%}") for n, a, share in ranked]))
        if report.hours:
            section("Hours", p.table(
                ["Hour", "Shift", "Machine", "Good", "Target", "Rejected", "OEE"],
                [[f"{h.start:%H:%M}", h.shift, h.machine, number(h.good), number(h.target), number(h.rejected),
                  percent(h.oee)] for h in report.hours], [1, 1.5, 2, 1, 1, 1, 1], 3))
        if len(report.shifts) <= MOST_SHIFTS:
            section("Shifts", p.totals(["Date", "Shift", "Machine"], [
                ([f"{s.date:%d-%m-%Y}", s.shift, s.machine], s) for s in report.shifts], [1.3, 1.2, 1.6]))
        else:
            section("Shifts", Paragraph(f"This period has {len(report.shifts)} shifts. The Excel file lists them all.", p.text))
        if report.calls:
            section("Calls for help", p.table(
                ["Machine", "Call", "Calls", "Average until answered", "Average until solved"],
                [[c.machine, c.kind, number(c.count), duration(c.answer_sec), duration(c.solve_sec)]
                 for c in report.calls], [2, 2, 1, 2, 2], 2))

    def footer(canvas, document):
        canvas.setFont(p.font, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 8 * mm, f"Made on {datetime.now():%d-%m-%Y at %H:%M}. Covers finished shifts only.")
        canvas.drawRightString(MARGIN + WIDTH, 8 * mm, f"Page {document.page}")

    out = BytesIO()
    SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=MARGIN - 6, rightMargin=MARGIN - 6,  # reportlab adds 6 inside
                      topMargin=MARGIN,
                      bottomMargin=15 * mm, title=f"Production report, {_period(report)}",
                      author="OEE dashboard").build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()
