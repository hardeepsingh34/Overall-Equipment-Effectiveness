"""Saves PLC readings as state changes and part counts.

Everything needed is kept in the database and saved in one transaction, so a
restart or a database error never counts parts twice.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models import MachineStateLog, PlcStatus, RejectLog
from app.plc.reading import Reading
from app.repositories.planning_repository import PlanningRepository
from app.repositories.production_repository import ProductionRepository

log = logging.getLogger(__name__)
# Shorter interruptions are ignored. Longer ones are recorded as "no data".
GRACE = timedelta(seconds=5)


@dataclass(frozen=True)
class RecordingRules:
    source_key: str  # changes when the PLC or its addresses change
    ideal_cycle_sec: float | None = None
    plc_breakdown_reasons: bool = True
    plc_reject_reasons: bool = True
    stop_after_sec: float = 60  # only used when the PLC sends no status


def stop_time(stop_after_sec: float, cycle: float | None) -> timedelta:
    """How long without a part means stopped. Slow parts always get two cycles."""
    return timedelta(seconds=max(stop_after_sec, 2 * (cycle or 0)))


def difference(old: int, new: int) -> int:
    """Parts since the last reading. A lower number means the counter was reset."""
    return new - old if new >= old else max(new, 0)


class Recorder:
    def __init__(self, session: Session, plc_id: int, rules: RecordingRules):
        self.session = session
        self.repository = ProductionRepository(session)
        self.planning = PlanningRepository(session)
        self.plc_id = plc_id
        self.rules = rules

    def missed(self, now: datetime, error: str) -> None:
        """The PLC could not be read."""
        status = self._status(now)
        status.error = error[:300]
        if status.last_seen_at and now - status.last_seen_at > GRACE:
            self._set_state("no_data", None, status.last_seen_at)
        self.session.commit()

    def record(self, reading: Reading, now: datetime) -> None:
        status = self._status(now)
        seen = status.last_seen_at
        interrupted = seen is None or now - seen > GRACE
        if seen and interrupted:
            self._set_state("no_data", None, seen)

        # A part chosen by an operator decides the ideal cycle time.
        part = self.planning.running_part(self.plc_id)
        cycle = part.ideal_cycle_sec if part else reading.ideal_cycle_sec or self.rules.ideal_cycle_sec
        same_counter = status.source_key == self.rules.source_key and bool(status.counters)
        made = 0
        # Parts made during an interruption are left out, because the time is too.
        if not interrupted and same_counter:
            made = self._count(status.counters, reading.counters, cycle, now, now - seen)

        reason = None
        if reading.state == "breakdown" and reading.breakdown_code > 0 and self.rules.plc_breakdown_reasons:
            reason = self.repository.reason_id(self.plc_id, "breakdown", reading.breakdown_code)
        if reading.state is None:
            changed = made > 0 if not interrupted else (
                status.counters or {}).get("total_count") != reading.counters["total_count"]
            if status.last_part_at is None or not same_counter or changed:
                status.last_part_at = now
            if now - status.last_part_at > stop_time(self.rules.stop_after_sec, cycle):
                self._set_stopped(now if interrupted else status.last_part_at)
            else:
                # The first part after a stop was already being made for one cycle.
                started = now - timedelta(seconds=cycle) if made and cycle else now
                self._set_state("running", None, started)
        else:
            self._set_state(reading.state, reason, now)

        status.last_seen_at = now
        status.error = None
        status.source_key = self.rules.source_key
        status.counters = reading.counters
        status.ideal_cycle_sec = cycle
        self.session.commit()

    def _status(self, now: datetime) -> PlcStatus:
        status = self.repository.status(self.plc_id)
        if status is None:
            status = PlcStatus(plc_id=self.plc_id)
            self.repository.add(status)
        status.updated_at = now
        return status

    def _set_state(self, state: str, reason: int | None, at: datetime) -> None:
        current = self.repository.open_state(self.plc_id)
        if current and current.state == state:
            if reason is None or current.reason_code_id == reason:
                return
            if current.reason_code_id is None:  # the reason arrived after the breakdown began
                current.reason_code_id = reason
                return
        if current:
            at = max(at, current.started_at)  # the PC clock may have been set back
            current.ended_at = at
            self.session.flush()  # only one state may be open at a time
        self.repository.add(MachineStateLog(plc_id=self.plc_id, state=state, reason_code_id=reason,
                                            started_at=at))

    def _set_stopped(self, since: datetime) -> None:
        """No parts have arrived since then."""
        current = self.repository.open_state(self.plc_id)
        if current and current.state == "breakdown":
            return  # an operator has already explained this stop
        if current and current.state == "running" and current.started_at >= since:
            current.state = "stopped"  # nothing was made since it "started"
            return
        self._set_state("stopped", None, since)

    def _count(self, old: dict, new: dict, cycle: float | None, now: datetime,
               elapsed: timedelta) -> int:
        """Save the parts since the last reading, and return how many."""
        change = {name: difference(old[name], value) for name, value in new.items() if name in old}
        total = change.get("total_count", 0)
        if cycle and total > 20 + 5 * elapsed.total_seconds() / cycle:
            # For example, a PLC restart that shows 0 and then the old number again.
            log.warning("PLC %s: ignored an impossible jump of %s parts", self.plc_id, total)
            return 0
        rejected = min(change.get("reject_count", 0), total) if "reject_count" in change else 0
        reasons = {int(n.rsplit("_", 1)[1]): q for n, q in change.items()
                   if n.startswith("reject_reason_") and q > 0}
        if "reject_count" not in change:
            rejected = min(sum(reasons.values()), total)
        if total or rejected:
            self.repository.add_count(self.plc_id, now.replace(second=0, microsecond=0), total,
                                      rejected, total * cycle if cycle else None)
        if self.rules.plc_reject_reasons:
            for code, quantity in reasons.items():
                self.repository.add(RejectLog(
                    plc_id=self.plc_id, recorded_at=now, quantity=quantity, source="plc",
                    reason_code_id=self.repository.reason_id(self.plc_id, "reject", code)))
        return total
