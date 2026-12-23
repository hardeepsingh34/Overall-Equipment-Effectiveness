from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import Plc, PlcStatus, ShiftSummary
from app.repositories.planning_repository import PlanningRepository
from app.repositories.plc_repository import PlcRepository
from app.repositories.production_repository import ProductionRepository
from app.repositories.settings_repository import SettingsRepository
from app.schemas.andon import CallOut
from app.schemas.oee import (HourOut, LiveMachine, LiveOut, ReasonAmount, RecentBreakdown,
                             ShiftOut)

from .andon_service import ANDON_AFTER_MIN, DEFAULT_AFTER_MIN, AndonService
from .losses import NO_REASON, category_name
from .oee_calculation import Figures, StatePeriod, calculate, timeline
from .recorder import GRACE, stop_time
from .settings_service import SHUTDOWN_REDUCES_OEE
from .shift_calendar import ShiftRun, current_run, runs_on

COLLECTOR_TIMEOUT = timedelta(seconds=15)
SUMMARY_DELAY = timedelta(minutes=1)
SUMMARY_DAYS = 7
RECENT_BREAKDOWNS = 10
SAVED = ("planned_sec", "run_sec", "stopped_sec", "breakdown_sec", "shutdown_sec", "no_data_sec",
         "ideal_sec", "total", "rejected")


def _seconds(periods) -> float:
    return sum((end - start).total_seconds() for start, end in periods)


def _within(periods, start: datetime, end: datetime):
    return [(max(a, start), min(b, end)) for a, b in periods if a < end and b > start]


def _amounts(values: dict[str | None, float], unknown: str) -> list[ReasonAmount]:
    """Largest first, with an entry for whatever has no reason."""
    return [ReasonAmount(reason=name or unknown, amount=amount)
            for name, amount in sorted(values.items(), key=lambda v: -v[1]) if amount > 0]


class OeeService:
    def __init__(self, session: Session):
        self.session = session
        self.production = ProductionRepository(session)
        self.settings = SettingsRepository(session)
        self.plcs = PlcRepository(session)
        self.planning = PlanningRepository(session)

    def _states(self, plc_id: int, run: ShiftRun, now: datetime, status: PlcStatus | None) -> list[StatePeriod]:
        # If the collector has stopped, the last state is only known until its last reading.
        seen = status.last_seen_at if status else None
        known_until = now if seen and now - seen <= GRACE else seen or run.start
        return [StatePeriod(state, start, end or max(start, known_until), reason, category)
                for state, start, end, reason, category in self.production.states(plc_id, run.start, min(now, run.end))]

    def figures(self, plc_id: int, run: ShiftRun, now: datetime, status: PlcStatus | None,
                states: list[StatePeriod] | None = None) -> Figures:
        if states is None:
            states = self._states(plc_id, run, now, status)
        rejects = self.production.rejects_by_reason(plc_id, run.start, run.end)
        return calculate(run.working_periods(min(now, run.end)), states,
                         self.production.counts(plc_id, run.start, run.end), sum(rejects.values()),
                         self.settings.value(SHUTDOWN_REDUCES_OEE, True))

    def live(self, now: datetime) -> LiveOut:
        run = current_run(self.settings.schedules(), now)
        statuses, mapped = self.production.statuses(), self.plcs.mapped_ids()
        plcs = [p for p in self.plcs.all() if p.enabled]
        watched = [statuses.get(p.id) for p in plcs if p.id in mapped]
        machines = [self._machine(p, statuses.get(p.id), p.id in mapped, run, now) for p in plcs]
        calls = AndonService(self.session).open_calls()
        for machine in machines:
            machine.calls = calls.get(machine.id) or self._long_stop(machine, run, now)
        return LiveOut(
            time=now, shift=ShiftOut(name=run.name, start=run.start, end=run.end) if run else None,
            collector_running=not watched or any(
                s and now - s.updated_at < COLLECTOR_TIMEOUT for s in watched),
            machines=machines)

    def _long_stop(self, machine: LiveMachine, run: ShiftRun | None, now: datetime) -> list[CallOut]:
        """An alert for a machine that has been down for long, unless it is a break."""
        limit = self.settings.value(ANDON_AFTER_MIN, DEFAULT_AFTER_MIN)
        if (not limit or run is None or machine.state not in ("stopped", "breakdown")
                or now - machine.since < timedelta(minutes=limit)
                or not any(start <= now < end for start, end in run.working_periods(run.end))):
            return []
        text = "Breakdown" if machine.state == "breakdown" else "Stopped"
        return [CallOut(id=None, kind="stop", text=f"{text}: {machine.reason}" if machine.reason else text,
                        since=machine.since, answered=machine.reason is not None)]

    def _machine(self, plc: Plc, status: PlcStatus | None, mapped: bool, run: ShiftRun | None,
                 now: datetime) -> LiveMachine:
        part = self.planning.running_part(plc.id)
        machine = LiveMachine(id=plc.id, name=plc.name, state="no_data", part=part.number if part else None)
        if not mapped:
            machine.error = "The PLC addresses are not set up."
        elif status:
            machine.error = status.error
            machine.since = status.last_seen_at
            if status.last_seen_at and now - status.last_seen_at <= GRACE:
                for state, since, _, reason, _ in self.production.states(plc.id, now, now + GRACE):
                    machine.state, machine.since, machine.reason = state, since, reason
                machine.tags = status.extras or {}
        if run:
            states = self._states(plc.id, run, now, status)
            f = self.figures(plc.id, run, now, status, states)
            plan = self.planning.plan_for(plc.id, run.date, run.start_time)
            machine.hourly = self._hourly(plc.id, run, now, states, plan.quantity if plan else None)
            if plan:
                done = _seconds(run.working_periods(min(now, run.end))) / _seconds(run.working_periods(run.end))
                machine.target, machine.expected = plan.quantity, round(plan.quantity * done)
                machine.ahead = f.good - machine.expected
            machine.recent_breakdowns = [
                RecentBreakdown(start=s.start.astimezone(), seconds=(s.end - s.start).total_seconds(),
                                ongoing=machine.state == "breakdown" and s is states[-1], reason=s.reason)
                for s in reversed(states) if s.state == "breakdown"][:RECENT_BREAKDOWNS]
            machine.timeline = timeline(states, run.start, run.end, now)
            rejects = self.production.rejects_by_reason(plc.id, run.start, run.end)
            rejects[None] = rejects.get(None, 0) + max(0, f.rejected - sum(rejects.values()))
            for name in ("oee", "availability", "performance", "quality", "total", "good", "rejected",
                         "run_sec", "idle_sec", "stopped_sec", "breakdown_sec", "shutdown_sec", "no_data_sec"):
                setattr(machine, name, getattr(f, name))
            machine.reject_reasons = _amounts(rejects, NO_REASON)
            machine.breakdown_reasons = _amounts(f.breakdown_reasons, NO_REASON)
            reasons: dict[str | None, float] = {}
            categories: dict[str | None, float] = {}
            for (category, reason), seconds in f.losses.items():
                reasons[reason] = reasons.get(reason, 0) + seconds
                name = category_name(category, reason)
                categories[name] = categories.get(name, 0) + seconds
            machine.loss_reasons = _amounts(reasons, NO_REASON)
            machine.category_reasons = _amounts(categories, NO_REASON)
        return machine

    def hours(self, plc_id: int, run: ShiftRun, target: int | None) -> list[HourOut]:
        """Figures for each hour of a finished shift."""
        states = self._states(plc_id, run, run.end, self.production.status(plc_id))
        return self._hourly(plc_id, run, run.end, states, target)

    def _hourly(self, plc_id: int, run: ShiftRun, now: datetime, states: list[StatePeriod],
                target: int | None) -> list[HourOut]:
        """Figures for each hour of the shift so far."""
        until, hour = min(now, run.end), timedelta(hours=1)
        counts = self.production.counts(plc_id, run.start, run.end)
        rejects = self.production.reject_times(plc_id, run.start, run.end)
        working, reduces = run.working_periods(until), self.settings.value(SHUTDOWN_REDUCES_OEE, True)
        planned = run.working_periods(run.end)
        result, start = [], run.start
        while start < until:
            end = start + hour
            f = calculate(
                _within(working, start, end),
                [s for s in states if s.start < end and s.end > start],
                [c for c in counts if start <= c.minute < end],
                sum(quantity for at, quantity in rejects if start <= at < end), reduces)
            share = _seconds(_within(planned, start, end)) / _seconds(planned)
            result.append(HourOut(start=start.astimezone(), target=None if target is None else target * share, **{
                name: getattr(f, name) for name in HourOut.model_fields if name not in ("start", "target")}))
            start = end
        return result

    def update_summary(self, summary: ShiftSummary, run: ShiftRun, now: datetime) -> None:
        """Work out a closed shift again after an operator changed what happened in it."""
        f = self.figures(summary.plc_id, run, now, self.production.status(summary.plc_id))
        for name in SAVED:
            setattr(summary, name, getattr(f, name))

    def close_finished_shifts(self, now: datetime) -> int:
        """Save the totals of shifts that have ended. Safe to call again."""
        today = now.astimezone().date()
        first = today - timedelta(days=SUMMARY_DAYS)
        done, schedules = self.production.summary_keys(first), self.settings.schedules()
        statuses, added = self.production.statuses(), 0
        count_only = self.plcs.count_only_ids()
        for day in (first + timedelta(days=n) for n in range(SUMMARY_DAYS + 1)):
            for run in runs_on(schedules, day):
                if run.end + SUMMARY_DELAY > now:
                    continue
                for plc in self.plcs.all():
                    status = statuses.get(plc.id)
                    if (plc.id, run.shift_id, run.date) in done or status is None:
                        continue
                    if plc.id in count_only and now < run.end + SUMMARY_DELAY + stop_time(
                            plc.stop_after_sec, status.ideal_cycle_sec):
                        continue  # a stop at the end of the shift is only noticed later
                    f = self.figures(plc.id, run, now, status)
                    if not (f.planned_sec or f.shutdown_sec or f.total):
                        continue  # nothing was recorded in this shift
                    self.production.add(ShiftSummary(
                        plc_id=plc.id, shift_id=run.shift_id, shift_date=run.date,
                        **{n: getattr(f, n) for n in SAVED}))
                    added += 1
        self.session.commit()
        return added
