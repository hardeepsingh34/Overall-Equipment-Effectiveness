from datetime import date, datetime

from sqlalchemy import and_, select, text
from sqlalchemy.orm import Session, selectinload

from app.models import Plc, ProductionPlan, Shift, ShiftSummary

# Windows are (plc, start, end) periods: the working time of the shifts in a report.
_WINDOWS = """unnest(CAST(:plcs AS integer[]), CAST(:starts AS timestamptz[]),
                     CAST(:ends AS timestamptz[])) AS w(plc_id, start_at, end_at)"""
Window = tuple[int, datetime, datetime]


def _parameters(windows: list[Window]) -> dict:
    return {"plcs": [w[0] for w in windows], "starts": [w[1] for w in windows],
            "ends": [w[2] for w in windows]}


class ReportRepository:
    def __init__(self, session: Session):
        self.session = session

    def summaries(self, first: date, last: date, plc_id: int | None):
        """Rows of (summary, shift, machine name, planned quantity), oldest first."""
        query = (select(ShiftSummary, Shift, Plc.name, ProductionPlan.quantity)
                 .join(Shift, Shift.id == ShiftSummary.shift_id).join(Plc, Plc.id == ShiftSummary.plc_id)
                 .outerjoin(ProductionPlan, and_(ProductionPlan.plc_id == ShiftSummary.plc_id,
                                                 ProductionPlan.plan_date == ShiftSummary.shift_date,
                                                 ProductionPlan.shift_start == Shift.start_time))
                 .where(ShiftSummary.shift_date.between(first, last))
                 .options(selectinload(Shift.breaks))
                 .order_by(ShiftSummary.shift_date, Shift.start_time, Plc.display_order, Plc.id))
        if plc_id is not None:
            query = query.where(ShiftSummary.plc_id == plc_id)
        return self.session.execute(query).all()

    def losses(self, windows: list[Window]):
        """Rows of (plc, category, reason, seconds, number of stops), longest first."""
        return self.session.execute(text(f"""
            SELECT s.plc_id, r.category, r.text,
                   sum(extract(epoch FROM least(coalesce(s.ended_at, w.end_at), w.end_at)
                                          - greatest(s.started_at, w.start_at)))::float AS seconds,
                   count(DISTINCT s.id)
            FROM {_WINDOWS}
            JOIN machine_state_logs s ON s.plc_id = w.plc_id AND s.state IN ('idle', 'stopped', 'breakdown')
                 AND s.started_at < w.end_at AND (s.ended_at IS NULL OR s.ended_at > w.start_at)
            LEFT JOIN reason_codes r ON r.id = s.reason_code_id
            GROUP BY s.plc_id, r.category, r.text ORDER BY seconds DESC"""), _parameters(windows)).all()

    def reject_reasons(self, windows: list[Window]):
        """Rows of (plc, reason, quantity), most first."""
        return self.session.execute(text(f"""
            SELECT l.plc_id, r.text, sum(l.quantity)::integer AS quantity
            FROM {_WINDOWS}
            JOIN reject_logs l ON l.plc_id = w.plc_id
                 AND l.recorded_at >= w.start_at AND l.recorded_at < w.end_at
            LEFT JOIN reason_codes r ON r.id = l.reason_code_id
            GROUP BY l.plc_id, r.text ORDER BY quantity DESC"""), _parameters(windows)).all()

    def stops(self, windows: list[Window], limit: int):
        """Rows of (plc, start, end, state, category, reason, id) for single stops, oldest first.

        Idle time is only listed when somebody gave it a reason.
        """
        return self.session.execute(text(f"""
            SELECT DISTINCT s.plc_id, s.started_at, coalesce(s.ended_at, now()), s.state, r.category, r.text, s.id
            FROM {_WINDOWS}
            JOIN machine_state_logs s ON s.plc_id = w.plc_id
                 AND (s.state IN ('breakdown', 'stopped') OR (s.state = 'idle' AND s.reason_code_id IS NOT NULL))
                 AND s.started_at < w.end_at AND (s.ended_at IS NULL OR s.ended_at > w.start_at)
            LEFT JOIN reason_codes r ON r.id = s.reason_code_id
            ORDER BY s.started_at, s.id LIMIT :limit"""),
            {**_parameters(windows), "limit": limit}).all()
