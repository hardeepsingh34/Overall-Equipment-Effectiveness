"""Lets operators explain breakdowns and rejects for this shift and the last one."""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models import MachineStateLog, Plc, ReasonCode, RejectLog, User
from app.repositories.operator_repository import OperatorRepository
from app.repositories.planning_repository import PlanningRepository
from app.repositories.plc_repository import PlcRepository
from app.repositories.settings_repository import SettingsRepository
from app.schemas.oee import ShiftOut
from app.schemas.operator import (Breakdown, OperatorMachine, OperatorShift, PartChoice,
                                  ReasonChoice, RejectEntry, RejectIn)

from .andon_service import AndonService
from .oee_service import OeeService
from .plc_service import PlcService
from .shift_calendar import ShiftRun, current_run, previous_run

EXPLAINABLE = ("breakdown", "stopped", "idle")
NOT_A_BREAKDOWN = ("material", "method", "manpower")


class OperatorService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = OperatorRepository(session)

    def _run(self, choice: str, now: datetime) -> ShiftRun | None:
        schedules = SettingsRepository(self.session).schedules()
        return (current_run if choice == "current" else previous_run)(schedules, now)

    def machines(self, now: datetime) -> list[OperatorMachine]:
        run = self._run("current", now)
        result = []
        for machine in OeeService(self.session).live(now).machines:
            rows = self.repository.breakdowns(machine.id, run.start, run.end) if run else []
            result.append(OperatorMachine(
                id=machine.id, name=machine.name, state=machine.state, part=machine.part,
                calls=sum(call.id is not None for call in machine.calls),
                missing_reasons=sum(row.reason_code_id is None for row, _ in rows)))
        return result

    def shift(self, plc_id: int, choice: str, now: datetime) -> OperatorShift:
        plc = PlcService(self.session).get(plc_id)
        run = self._run(choice, now)
        planning = PlanningRepository(self.session)
        running = planning.running_part(plc_id)
        parts = {"calls": AndonService(self.session).open_calls().get(plc_id, []),
                 "parts": [PartChoice(id=p.id, number=p.number, ideal_cycle_sec=p.ideal_cycle_sec)
                           for p in planning.parts_for(plc_id)],
                 "part_id": running and running.id, "part": running and running.number}
        if run is None:
            return OperatorShift(machine_id=plc.id, machine_name=plc.name, shift=None, **parts)
        plan = planning.plan_for(plc_id, run.date, run.start_time)
        choices = {kind: [ReasonChoice(id=r.id, code=r.code, text=r.text, category=r.category)
                          for r in self.repository.reasons(plc_id, kind)]
                   for kind in ("breakdown", "reject")}
        total, counted, logged = self.repository.totals(plc_id, run.start, run.end)
        return OperatorShift(
            machine_id=plc.id, machine_name=plc.name,
            shift=ShiftOut(name=run.name, start=run.start, end=run.end),
            breakdowns=[Breakdown(id=b.id, state=b.state, started_at=b.started_at, ended_at=b.ended_at,
                                  reason_id=b.reason_code_id, reason=text, editable=self._editable(plc, b))
                        for b, text in self.repository.breakdowns(plc_id, run.start, run.end)],
            breakdown_reasons=choices["breakdown"], reject_reasons=choices["reject"],
            rejects_by_operator=plc.reject_reason_source == "operator",
            reject_entries=[RejectEntry(id=e.id, recorded_at=e.recorded_at, quantity=e.quantity,
                                        reason=text, username=username)
                            for e, text, username in
                            self.repository.reject_entries(plc_id, run.start, run.end)],
            planned_part_id=plan and plan.part_id, target=plan and plan.quantity,
            total=total, rejected=min(total, max(counted, logged)), explained=logged, **parts)

    @staticmethod
    def _editable(plc: Plc, row: MachineStateLog) -> bool:
        """Operators may not overwrite a reason that came from the PLC."""
        return (plc.breakdown_reason_source == "operator" or row.reason_code_id is None
                or row.reason_user_id is not None)

    def _check_reason(self, plc_id: int, kind: str, reason_id: int) -> None:
        if reason_id not in {r.id for r in self.repository.reasons(plc_id, kind)}:
            raise AppError("This reason is not available. Choose another one.")

    def _open_run(self, at: datetime, now: datetime) -> ShiftRun:
        for choice in ("current", "previous"):
            run = self._run(choice, now)
            if run and run.start <= at < run.end:
                return run
        raise Conflict("Only this shift and the last one can be changed.")

    def set_breakdown_reason(self, breakdown_id: int, reason_id: int, user: User, now: datetime) -> None:
        row = self.session.get(MachineStateLog, breakdown_id)
        if row is None or row.state not in EXPLAINABLE:
            raise NotFound("This breakdown no longer exists.")
        plc = PlcRepository(self.session).get(row.plc_id)
        previous = self._run("previous", now) or self._run("current", now)
        if previous and row.ended_at and row.ended_at <= previous.start:
            raise Conflict("Only this shift and the last one can be changed.")
        if not self._editable(plc, row):
            raise Conflict("This reason came from the PLC.")
        self._check_reason(row.plc_id, "breakdown", reason_id)
        row.reason_code_id, row.reason_user_id = reason_id, user.id
        by_count = row.plc_id in PlcRepository(self.session).count_only_ids()
        if row.state == "stopped" or (by_count and row.state == "breakdown"):
            # The line cannot say what happened, so the reason decides. Waiting for material is no breakdown.
            category = self.session.get(ReasonCode, reason_id).category
            row.state = "stopped" if category in NOT_A_BREAKDOWN else "breakdown"
            self.session.flush()
            for run in filter(None, (self._run("current", now), self._run("previous", now))):
                if summary := self.repository.summary(row.plc_id, run.shift_id, run.date):
                    OeeService(self.session).update_summary(summary, run, now)
        self.session.commit()

    def add_reject(self, plc_id: int, data: RejectIn, user: User, now: datetime) -> None:
        plc = PlcService(self.session).get(plc_id)
        if plc.reject_reason_source != "operator":
            raise Conflict("Reject reasons for this machine come from the PLC.")
        run = self._run(data.shift, now)
        if run is None:
            raise Conflict("There is no shift to add this to.")
        self._check_reason(plc_id, "reject", data.reason_id)
        total, _, logged = self.repository.totals(plc_id, run.start, run.end)
        if logged + data.quantity > total:
            raise AppError(f"That is more than the {total} parts made in this shift.")
        self.session.add(RejectLog(
            plc_id=plc_id, reason_code_id=data.reason_id, quantity=data.quantity, source="operator",
            user_id=user.id, recorded_at=min(now, run.end - timedelta(seconds=1))))
        self._finish(plc_id, run)

    def delete_reject(self, entry_id: int, now: datetime) -> None:
        entry = self.session.get(RejectLog, entry_id)
        if entry is None or entry.source != "operator":
            raise NotFound("This entry no longer exists.")
        run = self._open_run(entry.recorded_at, now)
        self.session.delete(entry)
        self._finish(entry.plc_id, run)

    def _finish(self, plc_id: int, run: ShiftRun) -> None:
        """Save, and correct the totals if the shift has already been closed."""
        self.session.flush()
        if summary := self.repository.summary(plc_id, run.shift_id, run.date):
            total, counted, logged = self.repository.totals(plc_id, run.start, run.end)
            summary.rejected = min(total, max(counted, logged))
        self.session.commit()
