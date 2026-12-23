import socket
import threading
import time as clock
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy import select

from app.core.database import get_engine
from app.models import (Dashboard, DashboardVersion, MachineStateLog, Part, PartRun, Plc, PlcStatus, ProductionCount,
                        ProductionPlan, ReasonCode, RejectLog, Shift,
                        ShiftSchedule, ShiftSummary, TagMapping)
from app.plc import oee_db
from app.plc.address import Address
from app.plc.fields import FIELDS
from app.plc.reading import Reading
from app.services.oee_service import OeeService
from app.services.recorder import Recorder, RecordingRules
from app.services.shift_calendar import local
from app.workers.collector import Collector
from simulator.machine import SimulatedMachine
from simulator.plc import DB_NUMBER, SimulatedPlc

pytestmark = pytest.mark.database
START = local(date(2026, 3, 2), time(8))  # a Monday


@pytest.fixture
def plc(session):
    row = Plc(name="M1", ip_address="127.0.0.1", ideal_cycle_sec=4)
    session.add_all([row, ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Day", start_time=time(8), end_time=time(16), working_days=127)])])
    session.commit()
    return row


class Machine:
    """Feeds readings to a recorder, one per second."""

    def __init__(self, session, plc, **rules):
        self.session, self.plc, self.now = session, plc, START
        self.recorder = Recorder(session, plc.id, RecordingRules("a", 4, **rules))
        self.counters = {"total_count": 1000, "reject_count": 10, "reject_reason_1": 10}

    def run(self, seconds=1, state="running", code=0, **added):
        for _ in range(seconds):
            for name, value in added.items():
                self.counters[name] += value
            self.recorder.record(Reading(state, dict(self.counters), code), self.now)
            self.now += timedelta(seconds=1)

    def states(self):
        rows = self.session.scalars(select(MachineStateLog).order_by(MachineStateLog.id))
        return [(r.state, (r.started_at - START).total_seconds(),
                 r.ended_at and (r.ended_at - START).total_seconds()) for r in rows]

    def made(self):
        rows = self.session.scalars(select(ProductionCount)).all()
        return sum(r.total for r in rows), sum(r.rejected for r in rows)


def test_states_and_counts(session, plc):
    m = Machine(session, plc)
    m.run(5, total_count=1)
    m.run(1, total_count=1, reject_count=1, reject_reason_1=1)
    m.run(3, "breakdown", 7)
    m.run(2)
    assert m.states() == [("running", 0, 6), ("breakdown", 6, 9), ("running", 9, None)]
    assert m.made() == (5, 1)  # the first reading is only the starting point
    texts = set(session.scalars(select(ReasonCode.text)))
    assert texts == {"Breakdown code 7", "Reject code 1"}
    assert session.scalars(select(RejectLog.quantity)).all() == [1]


def test_reason_that_arrives_late_joins_the_breakdown(session, plc):
    m = Machine(session, plc)
    m.run(2, "breakdown")
    m.run(2, "breakdown", 3)
    m.run(2, "breakdown", 4)
    assert m.states() == [("breakdown", 0, 4), ("breakdown", 4, None)]


def test_machine_reason_is_preferred(session, plc):
    session.add_all([ReasonCode(kind="breakdown", code=3, text="Shared"),
                     ReasonCode(kind="breakdown", code=3, text="Own", plc_id=plc.id)])
    session.commit()
    Machine(session, plc).run(1, "breakdown", 3)
    row = session.scalar(select(MachineStateLog))
    assert session.get(ReasonCode, row.reason_code_id).text == "Own"


def test_operator_reasons_ignore_plc_codes(session, plc):
    m = Machine(session, plc, plc_breakdown_reasons=False, plc_reject_reasons=False)
    m.run(1)
    m.run(1, "breakdown", 3, total_count=1, reject_count=1, reject_reason_1=1)
    assert session.scalars(select(ReasonCode)).all() == [] and m.made() == (1, 1)


def test_short_interruption_is_ignored(session, plc):
    m = Machine(session, plc)
    m.run(3)
    m.recorder.missed(m.now, "gone")
    m.now += timedelta(seconds=2)
    m.run(1, total_count=2)
    assert m.states() == [("running", 0, None)] and m.made() == (2, 0)


def test_long_interruption_is_no_data(session, plc):
    m = Machine(session, plc)
    m.run(3)
    for _ in range(4):
        m.now += timedelta(seconds=30)
        m.recorder.missed(m.now, "gone")
    m.run(1, total_count=30)
    m.run(1, total_count=1)
    assert m.states() == [("running", 0, 2), ("no_data", 2, 123), ("running", 123, None)]
    assert m.made() == (1, 0)


def test_pc_switched_off_is_no_data(session, plc):
    m = Machine(session, plc)
    m.run(3)
    m.now += timedelta(hours=1)
    m.run(1)
    assert [s[0] for s in m.states()] == ["running", "no_data", "running"]


def test_counter_reset_jump_and_new_address(session, plc):
    m = Machine(session, plc)
    m.run(2)
    m.counters = {"total_count": 2, "reject_count": 0, "reject_reason_1": 0}
    m.run(1)
    assert m.made() == (2, 0)
    m.run(1, total_count=5000)  # impossible in one second at 4 s a part
    m.run(1, total_count=1)
    assert m.made() == (3, 0)
    m.recorder.rules = RecordingRules("b", 4)
    m.run(1, total_count=10)
    assert m.made() == (3, 0)


def test_live_figures_and_finished_shift(session, plc):
    session.add(TagMapping(plc_id=plc.id, field="status", db_number=1, byte_offset=0, data_type="INT"))
    session.commit()
    m = Machine(session, plc)
    m.run(1)
    for i in range(1, 60):
        m.run(1, total_count=1 if i % 5 == 0 else 0)
    m.run(20, "breakdown", 2)
    live = OeeService(session).live(m.now - timedelta(seconds=1))
    machine = live.machines[0]
    assert live.collector_running and live.shift.name == "Day"
    assert (machine.state, machine.reason, machine.total) == ("breakdown", "Breakdown code 2", 11)
    assert machine.availability == pytest.approx(60 / 79)
    assert machine.performance == pytest.approx(11 * 4 / 60)

    # The collector stops here. Later time must not be counted as breakdown.
    later = OeeService(session).live(START + timedelta(hours=2))
    assert later.machines[0].state == "no_data" and not later.collector_running
    assert later.machines[0].breakdown_sec == 19

    service, evening = OeeService(session), START + timedelta(hours=9)
    assert service.close_finished_shifts(START + timedelta(hours=8)) == 0  # just ended
    assert service.close_finished_shifts(evening) == 1
    assert service.close_finished_shifts(evening) == 0
    saved = session.scalar(select(ShiftSummary))
    assert (saved.total, saved.run_sec, saved.planned_sec) == (11, 60, 79)
    assert saved.no_data_sec == 8 * 3600 - 79


@pytest.fixture
def simulated(session):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    sim = SimulatedPlc(SimulatedMachine("M", 0.05, speed=1, reject_rate=0.2, seed=1), "127.0.0.1", port)
    sim.start()
    row = Plc(name="Real", ip_address="127.0.0.1", port=port)
    session.add(row)
    session.flush()
    session.add_all([TagMapping(plc_id=row.id, field=n, db_number=DB_NUMBER, byte_offset=o, data_type=t)
                     for n, (o, t) in oee_db.FIELDS.items() if n in FIELDS])
    session.commit()
    yield sim, row.id
    sim.stop()


def test_collector_records_a_plc_and_runs_only_once(session, simulated):
    sim, plc_id = simulated
    # A screen also shows two extra values, one of them with a wrong address.
    screen = Dashboard(slug="1", name="LED 1", plc_id=plc_id)
    session.add(screen)
    session.flush()
    total, wrong = f"DB{DB_NUMBER}.DBD6", "DB999.DBW0"
    session.add(DashboardVersion(dashboard_id=screen.id, version=1, status="draft", layout={"components": [
        {"type": "tag", "props": {"address": total, "data_type": "DINT"}},
        {"type": "tag", "props": {"address": wrong, "data_type": "INT", "machine": plc_id}},
        {"type": "tag", "props": {"address": ""}}]}))
    session.commit()
    collector = Collector(get_engine())
    thread = threading.Thread(target=collector.run)
    thread.start()
    try:
        deadline, first = clock.time() + 20, None
        while clock.time() < deadline:
            session.rollback()
            status = session.get(PlcStatus, plc_id)
            if status and status.counters and first is None:
                first = status.counters["total_count"]
            if status and status.counters and status.counters["total_count"] >= (first or 0) + 40:
                break
            sim.step(0.5)
            clock.sleep(0.1)
        assert Collector(get_engine()).run() is False
    finally:
        collector.stopping.set()
        thread.join(20)
    assert not thread.is_alive()
    session.rollback()
    extras = session.get(PlcStatus, plc_id).extras
    assert extras[f"{total}|DINT"] > 0 and extras[f"{wrong}|INT"] is None and len(extras) == 2
    last = session.get(PlcStatus, plc_id).counters
    rows = session.scalars(select(ProductionCount)).all()
    assert sum(r.total for r in rows) == last["total_count"] - first >= 40
    assert sum(r.ideal_sec for r in rows) == pytest.approx(0.05 * sum(r.total for r in rows), rel=1e-3)
    assert abs((datetime.now(UTC) - session.get(PlcStatus, plc_id).last_seen_at).total_seconds()) < 30


def test_hours_and_recent_breakdowns(session, plc):
    m = Machine(session, plc)
    m.run(5, total_count=1)
    m.run(60, "breakdown")
    m.now = START + timedelta(hours=1, seconds=1)
    m.run(3)
    m.run(2, total_count=2)
    m.run(4, "breakdown")
    now = m.now - timedelta(seconds=1)
    session.add(TagMapping(plc_id=plc.id, field="total_count", db_number=1, byte_offset=0, bit_offset=0,
                           data_type="DINT", scale=1))
    session.commit()
    live = OeeService(session).live(now).machines[0]
    assert [(h.start, h.total) for h in live.hourly] == [(START, 4), (START + timedelta(hours=1), 4)]
    assert [(b.ongoing, round(b.seconds)) for b in live.recent_breakdowns] == [(True, 3), (False, 59)]


def test_figures_for_each_hour(session, plc):
    hour, minute = timedelta(hours=1), timedelta(minutes=1)
    session.add_all([
        MachineStateLog(plc_id=plc.id, state="running", started_at=START, ended_at=START + 45 * minute),
        MachineStateLog(plc_id=plc.id, state="breakdown", started_at=START + 45 * minute, ended_at=START + hour),
        MachineStateLog(plc_id=plc.id, state="running", started_at=START + hour),
        ProductionCount(plc_id=plc.id, minute=START + 5 * minute, total=100, rejected=0, ideal_sec=2025),
        ProductionCount(plc_id=plc.id, minute=START + 65 * minute, total=50, rejected=5, ideal_sec=900),
        RejectLog(plc_id=plc.id, recorded_at=START + 10 * minute, quantity=20, source="operator"),
        PlcStatus(plc_id=plc.id, updated_at=START + 90 * minute, last_seen_at=START + 90 * minute)])
    session.commit()
    first, second = OeeService(session).live(START + 90 * minute).machines[0].hourly
    assert (first.availability, first.performance, first.quality) == pytest.approx((0.75, 0.75, 0.8))
    assert first.oee == pytest.approx(0.45) and (first.good, first.rejected) == (80, 20)
    assert (second.availability, second.performance, second.quality) == pytest.approx((1, 0.5, 0.9))


# Lines that send a count but no status

def count_line(session, plc, stop_after=30):
    m = Machine(session, plc)
    m.recorder.rules = RecordingRules("a", 4, stop_after_sec=stop_after)
    return m


def test_a_line_without_parts_is_stopped_since_its_last_part(session, plc):
    m = count_line(session, plc)
    m.run(10, None, total_count=0)
    m.run(1, None, total_count=1)  # at 10 s
    m.run(29, None)
    assert m.states() == [("running", 0, None)]
    m.run(60, None)
    assert m.states() == [("running", 0, 10), ("stopped", 10, None)]
    m.run(1, None, total_count=1)  # at 100 s, after one 4 s cycle
    assert m.states() == [("running", 0, 10), ("stopped", 10, 96), ("running", 96, None)]
    assert m.made() == (2, 0)


def test_slow_parts_do_not_look_like_a_stop(session, plc):
    part = Part(number="Big", ideal_cycle_sec=100)
    session.add(part)
    session.flush()
    session.add(PartRun(plc_id=plc.id, part_id=part.id, started_at=START))
    session.commit()
    m = count_line(session, plc)
    m.run(1, None)
    m.run(150, None)
    assert m.states() == [("running", 0, None)]
    m.run(1, None, total_count=1)
    assert session.scalars(select(ProductionCount.ideal_sec)).all() == [100]  # the part's cycle time


def test_line_that_never_ran_and_a_lost_connection(session, plc):
    m = count_line(session, plc)
    m.run(40, None)
    assert m.states() == [("stopped", 0, None)]
    m.now += timedelta(minutes=5)
    m.run(3, None)  # still the same count, so still stopped
    assert [s[0] for s in m.states()] == ["stopped", "no_data", "stopped"]
    m.now += timedelta(minutes=5)
    m.run(3, None, total_count=1)
    assert [s[0] for s in m.states()] == ["stopped", "no_data", "stopped", "no_data", "running"]


def test_explained_stop_stays_a_breakdown_until_parts_arrive(session, plc):
    m = count_line(session, plc)
    m.run(40, None)
    reason = ReasonCode(kind="breakdown", code=1, text="Belt")
    session.add(reason)
    session.flush()
    row = session.scalar(select(MachineStateLog))
    row.state, row.reason_code_id = "breakdown", reason.id
    session.commit()
    m.run(20, None)
    assert m.states() == [("breakdown", 0, None)]
    m.run(1, None, total_count=1)
    assert m.states() == [("breakdown", 0, 56), ("running", 56, None)]


def test_count_only_shift_closes_after_the_last_stop_is_known(session, plc):
    session.add(TagMapping(plc_id=plc.id, field="total_count", db_number=1, byte_offset=0, data_type="DINT"))
    end = START + timedelta(hours=8)
    plc.stop_after_sec = 600
    session.add_all([
        MachineStateLog(plc_id=plc.id, state="stopped", started_at=START, ended_at=end + timedelta(hours=1)),
        PlcStatus(plc_id=plc.id, updated_at=end, last_seen_at=end + timedelta(hours=1))])
    session.commit()
    service = OeeService(session)
    assert service.close_finished_shifts(end + timedelta(minutes=5)) == 0
    assert service.close_finished_shifts(end + timedelta(minutes=12)) == 1
    row = session.scalar(select(ShiftSummary))
    assert (row.stopped_sec, row.planned_sec, row.run_sec) == (8 * 3600, 8 * 3600, 0)


def test_target_and_expected_parts(session, plc):
    now = START + timedelta(hours=2)
    session.add_all([
        ProductionPlan(plc_id=plc.id, plan_date=START.date(), shift_start=time(8), quantity=800),
        MachineStateLog(plc_id=plc.id, state="running", started_at=START),
        ProductionCount(plc_id=plc.id, minute=START, total=160, rejected=10),
        PlcStatus(plc_id=plc.id, updated_at=now, last_seen_at=now)])
    session.commit()
    m = OeeService(session).live(now).machines[0]
    assert (m.target, m.expected, m.good, m.ahead) == (800, 200, 150, -50)
    assert [h.target for h in m.hourly] == pytest.approx([100, 100])
