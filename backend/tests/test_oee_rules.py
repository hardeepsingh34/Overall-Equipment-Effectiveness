"""Shift calendar, OEE calculation and PLC readings. No database needed."""

from datetime import date, datetime, time, timedelta

import pytest

from app.core.errors import PlcError
from app.models import Shift, ShiftBreak, ShiftSchedule
from app.plc.address import Address
from app.plc.client import AddressError
from app.plc.reading import Tag, read_values, to_reading
from app.services.default_layouts import machine_layout, overview_layout
from app.services.losses import waterfall
from app.services.oee_calculation import MinuteCount, StatePeriod, calculate, timeline
from app.services.recorder import difference
from app.services.shift_calendar import check_shifts, current_run, local, previous_run, run_of
from app.workers.collector import HEARTBEAT_TIMEOUT, HeartbeatCheck

DAY = date(2026, 3, 2)  # a Monday


def shift(name, start, end, *breaks, days=127):
    clock = lambda text: time.fromisoformat(text)
    return Shift(name=name, start_time=clock(start), end_time=clock(end), working_days=days,
                 breaks=[ShiftBreak(name="Break", start_time=clock(a), end_time=clock(b)) for a, b in breaks])


def at(text, day=DAY):
    return local(day, time.fromisoformat(text))


NIGHT = shift("Night", "22:00", "06:00", ("23:45", "00:15"), ("02:00", "02:30"), days=1)


def test_night_shift_crosses_midnight():
    run = run_of(NIGHT, DAY)
    tuesday = DAY + timedelta(days=1)
    assert (run.start, run.end) == (at("22:00"), at("06:00", tuesday))
    assert run.breaks[0] == (at("23:45"), at("00:15", tuesday))
    assert run.breaks[1] == (at("02:00", tuesday), at("02:30", tuesday))
    schedule = [ShiftSchedule(effective_from=DAY, shifts=[NIGHT])]
    assert current_run(schedule, at("03:00", tuesday)).date == DAY
    assert current_run(schedule, at("06:00", tuesday)) is None
    assert current_run(schedule, at("23:00", tuesday)) is None  # only works on Mondays


def test_new_schedule_starts_on_its_date():
    old = ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[shift("Old", "06:00", "14:00")])
    new = ShiftSchedule(effective_from=DAY, shifts=[shift("New", "08:00", "16:00")])
    assert current_run([new, old], at("09:00")).name == "New"
    assert current_run([new, old], at("09:00", DAY - timedelta(days=1))).name == "Old"


def test_working_periods_leave_out_breaks():
    run = run_of(shift("Day", "06:00", "14:00", ("10:00", "10:30")), DAY)
    assert run.working_periods(at("12:00")) == [(at("06:00"), at("10:00")), (at("10:30"), at("12:00"))]
    assert run.working_periods(at("10:10")) == [(at("06:00"), at("10:00"))]


@pytest.mark.parametrize("shifts, message", [
    ([shift("A", "06:00", "14:00"), shift("B", "13:00", "20:00")], "overlap"),
    ([shift("A", "22:00", "06:00"), shift("B", "05:00", "12:00")], "overlap"),
    ([shift("A", "22:00", "06:00", days=64), shift("B", "05:00", "12:00", days=1)], "overlap"),
    ([shift("A", "06:00", "14:00", ("13:30", "14:30"))], "not inside"),
    ([shift("A", "06:00", "14:00", ("08:00", "09:00"), ("08:30", "10:00"))], "breaks overlap"),
    ([shift("A", "06:00", "14:00", days=0)], "working day")])
def test_bad_shifts(shifts, message):
    with pytest.raises(ValueError, match=message):
        check_shifts(shifts)


def test_good_shifts():
    check_shifts([shift("A", "06:00", "14:00", ("10:00", "10:30")), shift("B", "14:00", "22:00"),
                  shift("C", "22:00", "06:00", ("02:00", "02:30"))])
    check_shifts([shift("A", "22:00", "06:00", days=1), shift("B", "05:00", "12:00", days=1)])


# One hour of planned time from 06:00 with a break until 07:15.
WORKING = [(at("06:00"), at("06:30")), (at("06:45"), at("07:15"))]


def figures(states, counts=(), logged=0, shutdown=True):
    return calculate(WORKING, [StatePeriod(s, at(a), at(b), *r) for s, a, b, *r in states],
                     [MinuteCount(at(m), t, r, i) for m, t, r, i in counts], logged, shutdown)


def test_oee_by_hand():
    f = figures([("running", "06:00", "07:03"), ("breakdown", "07:03", "07:15", "Motor")],
                [("06:10", 300, 6, 1200), ("06:50", 300, 9, 1200)])
    # 60 min planned, 48 running: 80%. 600 parts x 4 s in 48 min: 83.3%. 585 of 600 good: 97.5%.
    assert (f.planned_sec, f.run_sec, f.breakdown_sec) == (3600, 2880, 720)
    assert f.availability == pytest.approx(0.8)
    assert f.performance == pytest.approx(2400 / 2880)
    assert f.quality == pytest.approx(0.975)
    assert f.oee == pytest.approx(0.8 * 2400 / 2880 * 0.975)
    assert f.breakdown_reasons == {"Motor": 720}


def test_shutdown_setting():
    states = [("running", "06:00", "06:45"), ("shutdown", "06:45", "07:15")]
    assert figures(states).availability == pytest.approx(0.5)
    assert figures(states, shutdown=False).availability == pytest.approx(1)


def test_missing_data_is_left_out_and_reported():
    f = figures([("running", "06:00", "06:30"), ("no_data", "06:30", "07:15")])
    assert (f.planned_sec, f.no_data_sec, f.availability) == (1800, 1800, 1)
    nothing = figures([])
    assert nothing.oee is None and nothing.no_data_sec == 3600


def test_break_parts_count_as_parts_but_not_speed():
    f = figures([("running", "06:00", "07:15")], [("06:10", 100, 0, 400), ("06:35", 50, 0, 200)])
    assert (f.total, f.ideal_sec) == (150, 400)


def test_stopped_machine_and_unknown_cycle_time():
    assert figures([("breakdown", "06:00", "07:15")]).oee == 0
    assert figures([("running", "06:00", "07:15")]).oee == 0
    f = figures([("running", "06:00", "07:15")], [("06:10", 10, 1, None)])
    assert (f.performance, f.oee, f.quality) == (None, None, 0.9)


def test_operator_rejects_are_used_without_a_plc_counter():
    assert figures([("running", "06:00", "07:15")], [("06:10", 10, 0, 40)], logged=3).good == 7


def test_counter_differences():
    assert difference(100, 105) == 5
    assert difference(100, 3) == 3  # reset, then three more parts
    assert difference(32767, -32768) == 0


class FakeReader:
    def __init__(self, memory, limit):
        self.memory, self.limit, self.requests = memory, limit, 0

    def read(self, db, start, size):
        self.requests += 1
        if start + size > self.limit:
            raise AddressError("past the end")
        return self.memory[start:start + size]


def test_values_are_read_together_and_bad_addresses_skipped():
    memory = bytes([0, 1, 0, 0, 0, 9]) + bytes(300)
    tags = {"status": Tag(Address(1, 0, "INT")), "total_count": Tag(Address(1, 2, "DINT"), 2)}
    reader = FakeReader(memory, 306)
    assert read_values(reader, tags) == {"status": 1, "total_count": 18} and reader.requests == 1
    tags["heartbeat"] = Tag(Address(1, 100, "INT"))
    assert read_values(FakeReader(memory, 50), tags) == {"status": 1, "total_count": 18}


def test_readings():
    assert to_reading({"status": 3, "total_count": 5, "breakdown_reason": 2}).breakdown_code == 2
    assert to_reading({"running": True, "breakdown": True, "total_count": 5}).state == "breakdown"
    assert to_reading({"running": False, "total_count": 5}).state == "idle"
    assert to_reading({"total_count": 5}, count_only=True).state is None
    for bad in ({"status": 9, "total_count": 1}, {"status": 1}, {"total_count": 1}):
        with pytest.raises(PlcError):
            to_reading(bad)


def test_heartbeat_that_stops():
    now = [0.0]
    check = HeartbeatCheck(lambda: now[0])
    check.check(1)
    now[0] = HEARTBEAT_TIMEOUT
    check.check(1)
    now[0] += 1
    with pytest.raises(PlcError):
        check.check(1)
    check.check(2)


def test_timeline_is_compact_and_stops_at_now():
    states = [StatePeriod("running", at("06:00"), at("06:30")), StatePeriod("breakdown", at("06:30"), at("06:45")),
              StatePeriod("running", at("06:45"), at("07:00"))]
    assert timeline(states, at("06:00"), at("08:00"), at("07:00"), 8) == [
        ("running", 0, 0.25), ("breakdown", 0.25, 0.375), ("running", 0.375, 0.5)]
    assert timeline([], at("06:00"), at("08:00"), at("07:00"), 8) == [("no_data", 0, 0.5)]
    flicker = [StatePeriod("running" if i % 2 else "idle", START_AT + timedelta(seconds=i),
                           START_AT + timedelta(seconds=i + 1)) for i in range(7200)]
    assert len(timeline(flicker, at("06:00"), at("08:00"), at("08:00"))) <= 240


START_AT = local(DAY, time(6))


def test_previous_shift():
    days = [ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        shift("Day", "06:00", "14:00", days=31), shift("Night", "22:00", "06:00", days=31)])]
    tuesday = DAY + timedelta(days=1)
    assert previous_run(days, at("10:00", tuesday)).name == "Night"
    assert previous_run(days, at("23:00", tuesday)).name == "Day"
    monday = previous_run(days, at("10:00"))  # Friday's night shift ended on Saturday
    assert (monday.name, monday.date) == ("Night", DAY - timedelta(days=3))
    assert previous_run([], at("10:00")) is None


def test_default_layouts_fit_the_grid_without_overlaps():
    for layout in (machine_layout(), *(overview_layout(list(range(n))) for n in range(10))):
        used = set()
        for c in layout["components"]:
            cells = {(x, y) for x in range(c["x"], c["x"] + c["w"]) for y in range(c["y"], c["y"] + c["h"])}
            assert not cells & used and c["x"] + c["w"] <= layout["columns"] and c["y"] + c["h"] <= layout["rows"]
            used |= cells


def test_waterfall_without_performance_and_with_shutdowns():
    steps = waterfall(100, 60, None, None, [("Machine", 10), ("Machine", 5)])
    assert steps == [("Planned time", 100, True), ("Machine", -15, False), ("Shutdown", -25, False),
                     ("Running time", 60, True)]


def test_losses_are_grouped_by_category_and_reason():
    f = calculate(WORKING, [StatePeriod("idle", at("06:00"), at("06:10"), "No material", "material"),
                            StatePeriod("stopped", at("06:10"), at("06:15"), "No material", "material"),
                            StatePeriod("shutdown", at("06:15"), at("06:30"))], [], 0, True)
    assert f.losses == {("material", "No material"): 900}
