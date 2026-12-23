from datetime import date, datetime, time, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.models import (MachineStateLog, Plc, ProductionCount, ProductionPlan, ReasonCode, RejectLog, Shift, ShiftBreak, ShiftSchedule,
                        ShiftSummary)
from app.services.auth_service import AuthService
from app.services.report_service import ReportService
from app.services.shift_calendar import local

pytestmark = pytest.mark.database
MONDAY = date(2026, 3, 2)
HOUR = 3600


@pytest.fixture
def plant(session):
    """Two machines and two days, with a night shift that ends the next morning."""
    plan = ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Day", start_time=time(8), end_time=time(16), working_days=127,
              breaks=[ShiftBreak(name="Lunch", start_time=time(12), end_time=time(13))]),
        Shift(name="Night", start_time=time(22), end_time=time(6), working_days=127)])
    a, b = Plc(name="=1+1", ip_address="10.0.0.1"), Plc(name="B", ip_address="10.0.0.2")
    belt = ReasonCode(kind="breakdown", code=1, text="Belt")
    scratch = ReasonCode(kind="reject", code=1, text="Scratch")
    session.add_all([plan, a, b, belt, scratch])
    session.flush()
    day, night = plan.shifts

    def summary(plc, shift, on, planned, run, ideal, total, rejected, broken=0):
        return ShiftSummary(plc_id=plc.id, shift_id=shift.id, shift_date=on, planned_sec=planned, run_sec=run,
                            breakdown_sec=broken, shutdown_sec=0, no_data_sec=0, ideal_sec=ideal, total=total,
                            rejected=rejected)

    def broke(plc, start, end, reason=None):
        return MachineStateLog(plc_id=plc.id, state="breakdown", started_at=start, ended_at=end,
                               reason_code_id=reason)
    tuesday = MONDAY + timedelta(days=1)
    session.add_all([
        summary(a, day, MONDAY, 7 * HOUR, 6 * HOUR, 5 * HOUR, 500, 20, HOUR),
        summary(a, night, MONDAY, 8 * HOUR, 2 * HOUR, 1 * HOUR, 100, 0, 6 * HOUR),
        summary(b, day, tuesday, 7 * HOUR, 7 * HOUR, 7 * HOUR, 100, 0),
        # Half of this one is in the lunch break, so only half of it counts.
        broke(a, local(MONDAY, time(11)), local(MONDAY, time(13)), belt.id),
        broke(a, local(tuesday, time(0)), local(tuesday, time(6))),
        broke(a, local(MONDAY, time(17)), local(MONDAY, time(18)), belt.id),  # between shifts
        RejectLog(plc_id=a.id, recorded_at=local(MONDAY, time(9)), quantity=15, source="plc",
                  reason_code_id=scratch.id),
        RejectLog(plc_id=a.id, recorded_at=local(MONDAY, time(17)), quantity=99, source="plc")])
    session.commit()
    return a, b


def test_report(plant, session):
    r = ReportService(session).report(MONDAY, MONDAY + timedelta(days=1))
    assert (r.totals.total, r.totals.good, r.totals.rejected) == (700, 680, 20)
    assert r.totals.availability == pytest.approx(15 / 22)  # from the times, not the average of percentages
    assert r.totals.performance == pytest.approx(13 / 15)
    assert r.totals.oee == pytest.approx(13 / 22 * 680 / 700)
    assert [(d.date.day, d.total) for d in r.days] == [(2, 600), (3, 100)]
    assert [(m.machine, m.total) for m in r.machines] == [("=1+1", 600), ("B", 100)]
    assert [(s.shift, s.machine) for s in r.shifts] == [("Day", "=1+1"), ("Night", "=1+1"), ("Day", "B")]
    assert [(b.reason, b.seconds, b.count) for b in r.losses] == [
        ("No reason given", 6 * HOUR, 1), ("Belt", HOUR, 1)]
    assert [(x.reason, x.quantity) for x in r.reject_reasons] == [("Scratch", 15), ("No reason given", 5)]
    assert sum(b.seconds for b in r.losses) == r.totals.breakdown_sec


def test_one_machine_and_empty_periods(plant, session):
    service, (a, b) = ReportService(session), plant
    assert service.report(MONDAY, MONDAY + timedelta(days=5), b.id).totals.total == 100
    empty = service.report(date(2025, 1, 1), date(2025, 1, 5))
    assert empty.totals.oee is None and empty.shifts == [] and empty.losses == [] and empty.waterfall == []
    with pytest.raises(Exception, match="before"):
        service.report(MONDAY, MONDAY - timedelta(days=1))
    with pytest.raises(Exception, match="one year"):
        service.report(MONDAY, MONDAY + timedelta(days=366))


def test_unknown_cycle_time_leaves_performance_empty(plant, session):
    session.query(ShiftSummary).filter_by(plc_id=plant[1].id).update({"ideal_sec": None})
    session.commit()
    totals = ReportService(session).report(MONDAY, MONDAY + timedelta(days=1)).totals
    assert totals.performance is None and totals.oee is None and totals.availability is not None


def test_excel(plant, client, session):
    auth = AuthService(session)
    auth.create_admin("admin", "a password")
    auth.create_user("olga", "a password", "operator")
    url = "/api/reports/excel?first=2026-03-02&last=2026-03-03"
    assert client.get(url).status_code == 401
    client.post("/api/auth/login", json={"username": "olga", "password": "a password"})
    assert client.get(url).status_code == 403
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    book = load_workbook(BytesIO(client.get(url).content))
    assert book.sheetnames == ["Machines", "Days", "Shifts", "Losses", "Waterfall", "Reject reasons",
                               "Andon calls", "Stops"]
    first = book["Machines"]["A2"]
    assert (first.value, first.data_type) == ("=1+1", "s")  # text, not a formula
    assert book["Machines"]["A4"].value == "All machines"
    assert book["Machines"]["B2"].number_format == "0.0%"
    rows = list(book["Stops"].iter_rows(min_row=2, values_only=True))
    assert rows[0] == ("=1+1", datetime(2026, 3, 2, 11), datetime(2026, 3, 2, 13), 120, "Breakdown",
                       "No category", "Belt") and len(rows) == 2
    empty = client.get("/api/reports/excel?first=2025-01-01&last=2025-01-02")
    assert load_workbook(BytesIO(empty.content))["Shifts"].max_row == 1


def test_losses_by_category_and_waterfall(plant, session):
    a, _ = plant
    session.query(ReasonCode).filter_by(text="Belt").update({"category": "machine"})
    waiting = ReasonCode(kind="breakdown", code=2, text="No operator", category="manpower")
    session.add(waiting)
    session.flush()
    monday = session.query(ShiftSummary).filter_by(plc_id=a.id, total=500).one()
    monday.run_sec -= HOUR  # the idle hour below
    session.add(MachineStateLog(plc_id=a.id, state="idle", started_at=local(MONDAY, time(9)),
                                ended_at=local(MONDAY, time(10)), reason_code_id=waiting.id))
    session.commit()
    r = ReportService(session).report(MONDAY, MONDAY, a.id)
    assert {(x.category, x.reason, x.seconds) for x in r.losses} == {
        ("Machine", "Belt", HOUR), ("Manpower", "No operator", HOUR), ("No reason given", "No reason given", 6 * HOUR)}
    steps = {w.name: w.seconds / HOUR for w in r.waterfall}
    assert steps == pytest.approx({
        "Planned time": 15, "Machine": -1, "Manpower": -1, "No reason given": -6, "Running time": 7,
        "Slow running": -1, "Rejects": -0.2, "Fully productive": 5.8})
    assert steps["Fully productive"] / steps["Planned time"] == pytest.approx(r.totals.oee)
    assert sum(w.seconds for w in r.waterfall if not w.is_total) / HOUR == pytest.approx(5.8 - 15)
    stops = ReportService(session).stops(MONDAY, MONDAY, a.id)
    assert ("idle", "Manpower", "No operator") in {(x.state, x.category, x.reason) for x in stops}


def test_weeks_months_and_targets(plant, session):
    a, _ = plant
    session.add(ProductionPlan(plc_id=a.id, plan_date=MONDAY, shift_start=time(8), quantity=600))
    session.commit()
    r = ReportService(session).report(date(2026, 2, 1), date(2026, 3, 31))
    assert [(w.date, w.total) for w in r.weeks] == [(MONDAY, 700)]
    assert [(m.date, m.total) for m in r.months] == [(date(2026, 3, 1), 700)]
    assert (r.totals.target, r.totals.target_good) == (600, 480)  # only the shift that had a plan
    assert r.totals.attainment == pytest.approx(0.8) and r.hours == []


def test_hours_of_one_day(plant, session):
    a, _ = plant
    session.add_all([
        MachineStateLog(plc_id=a.id, state="running", started_at=local(MONDAY, time(8)), ended_at=local(MONDAY, time(11))),
        ProductionCount(plc_id=a.id, minute=local(MONDAY, time(8, 30)), total=30, rejected=3, ideal_sec=1800),
        ProductionPlan(plc_id=a.id, plan_date=MONDAY, shift_start=time(8), quantity=700)])
    session.commit()
    hours = ReportService(session).report(MONDAY, MONDAY, a.id).hours
    assert len(hours) == 16 and {h.shift for h in hours} == {"Day", "Night"}
    assert (hours[0].good, hours[0].rejected, hours[0].target) == (27, 3, 100)
    assert hours[0].oee == pytest.approx(0.45)
    assert hours[4].target == 0  # lunch


def test_pdf(plant, client, session):
    AuthService(session).create_admin("admin", "a password")
    url = "/api/reports/pdf?first=2026-03-02&last=2026-03-03"
    assert client.get(url).status_code == 401
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    plant[1].name = "<b>B & Ünïcode</i>"  # never read as markup
    session.commit()
    for period in (url, "/api/reports/pdf?first=2026-03-02&last=2026-03-02", "/api/reports/pdf?first=2025-01-01&last=2025-01-02"):
        answer = client.get(period)
        assert answer.headers["content-type"] == "application/pdf" and answer.content.startswith(b"%PDF")
