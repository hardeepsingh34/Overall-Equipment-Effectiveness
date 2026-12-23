from datetime import date, datetime, time, timedelta

import pytest

from app.models import (MachineStateLog, PartRun, Plc, PlcStatus, ReasonCode, Shift, ShiftSchedule,
                        ShiftSummary, TagMapping)
from app.services.auth_service import AuthService
from app.services.oee_service import OeeService
from app.services.operator_service import OperatorService
from app.services.report_service import ReportService
from app.services.shift_calendar import local

pytestmark = pytest.mark.database
MONDAY = date(2026, 3, 2)
PLAN = f"/api/planning/plan/{MONDAY}"


def login(client, username):
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"username": username, "password": "a password"}).status_code == 200


@pytest.fixture
def plant(client, session):
    auth = AuthService(session)
    auth.create_admin("admin", "a password")
    auth.create_user("olga", "a password", "operator")
    lines = [Plc(name="Line 1", ip_address="10.0.0.1"), Plc(name="Line 2", ip_address="10.0.0.2")]
    session.add_all([*lines, ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Morning", start_time=time(6), end_time=time(14), working_days=31),
        Shift(name="Evening", start_time=time(14), end_time=time(22), working_days=31)])])
    session.commit()
    login(client, "admin")
    return [line.id for line in lines]


def add_part(client, number, plc_id=None, cycle=5):
    return client.post("/api/planning/parts", json={"number": number, "ideal_cycle_sec": cycle, "plc_id": plc_id})


def test_parts(plant, client):
    shared = add_part(client, "6204").json()
    assert add_part(client, "6204").status_code == 409
    assert add_part(client, "6204", plant[0]).status_code == 201  # its own cycle time on line 1
    assert add_part(client, "x", 999).status_code == 404
    assert add_part(client, "x", cycle=0).status_code == 422
    url = f"/api/planning/parts/{shared['id']}"
    assert client.put(url, json={**shared, "ideal_cycle_sec": 7}).json()["ideal_cycle_sec"] == 7
    assert client.delete(url).status_code == 204 and client.delete(url).status_code == 404
    login(client, "olga")
    assert client.get("/api/planning/parts").status_code == 403


def test_plan(plant, client):
    own = add_part(client, "6204", plant[0]).json()["id"]
    row = {"plc_id": plant[0], "shift_start": "06:00", "quantity": 500, "part_id": own}
    assert client.put(PLAN, json={"rows": [row]}).status_code == 204
    plan = client.get(PLAN).json()
    assert [s["name"] for s in plan["shifts"]] == ["Morning", "Evening"]
    assert [(r["quantity"], r["shift_start"]) for r in plan["rows"]] == [(500, "06:00:00")]
    for bad, status in (([row, row], 400), ([{**row, "shift_start": "07:00"}], 409),
                        ([{**row, "plc_id": plant[1]}], 400), ([{**row, "quantity": 0}], 422)):
        assert client.put(PLAN, json={"rows": bad}).status_code == status
    assert client.get("/api/planning/plan/2026-03-04/last").json()["day"] == "2026-03-02"
    assert client.get(f"{PLAN}/last").status_code == 404
    assert client.delete(f"/api/planning/parts/{own}").status_code == 409  # used in the plan
    assert client.put(PLAN, json={"rows": []}).status_code == 204
    assert client.get(PLAN).json()["rows"] == []


def test_operator_chooses_the_running_part(plant, client, session):
    first, second = add_part(client, "A").json()["id"], add_part(client, "B").json()["id"]
    other = add_part(client, "C", plant[1]).json()["id"]
    login(client, "olga")
    url = f"/api/operator/machines/{plant[0]}"
    assert client.put(f"{url}/part", json={"part_id": first}).status_code == 204
    assert client.put(f"{url}/part", json={"part_id": first}).status_code == 204  # no change
    assert client.put(f"{url}/part", json={"part_id": second}).status_code == 204
    assert client.put(f"{url}/part", json={"part_id": other}).status_code == 400
    shift = client.get(url).json()
    assert (shift["part"], [p["number"] for p in shift["parts"]]) == ("B", ["A", "B"])
    assert client.get("/api/operator/machines").json()[0]["part"] == "B"
    runs = session.query(PartRun).order_by(PartRun.id).all()
    assert [(r.part_id, r.ended_at is None) for r in runs] == [(first, False), (second, True)]
    assert client.put(f"{url}/part", json={"part_id": None}).status_code == 204
    assert client.get(url).json()["part"] is None


def test_explaining_a_stop_corrects_a_closed_shift(plant, session, client):
    assert client.put(PLAN, json={"rows": [
        {"plc_id": plant[0], "shift_start": "06:00", "quantity": 200}]}).status_code == 204
    start, now = local(MONDAY, time(6)), local(MONDAY, time(15))
    shift = session.query(Shift).filter_by(name="Morning").one()
    session.add_all([
        ReasonCode(kind="breakdown", code=1, text="Belt"),
        MachineStateLog(plc_id=plant[0], state="stopped", started_at=start, ended_at=start + timedelta(hours=2)),
        MachineStateLog(plc_id=plant[0], state="running", started_at=start + timedelta(hours=2)),
        PlcStatus(plc_id=plant[0], updated_at=now, last_seen_at=now),
        ShiftSummary(plc_id=plant[0], shift_id=shift.id, shift_date=MONDAY, planned_sec=8 * 3600, run_sec=6 * 3600,
                     stopped_sec=2 * 3600, breakdown_sec=0, shutdown_sec=0, no_data_sec=0, total=150, rejected=0)])
    session.commit()
    totals = ReportService(session).report(MONDAY, MONDAY).totals
    assert (totals.target, totals.attainment, totals.stopped_sec) == (200, 0.75, 7200)

    service, user = OperatorService(session), AuthService(session).users.by_username("olga")
    view = service.shift(plant[0], "previous", now)
    assert view.target == 200 and [(b.state, b.reason) for b in view.breakdowns] == [("stopped", None)]
    service.set_breakdown_reason(view.breakdowns[0].id, view.breakdown_reasons[0].id, user, now)
    summary = session.query(ShiftSummary).one()
    assert (summary.stopped_sec, summary.breakdown_sec, summary.run_sec) == (0, 7200, 6 * 3600)


def test_the_reason_decides_whether_a_stop_was_a_breakdown(plant, session):
    start, now = local(MONDAY, time(7)), local(MONDAY, time(9))
    belt = ReasonCode(kind="breakdown", code=1, text="Belt", category="machine")
    people = ReasonCode(kind="breakdown", code=2, text="No operator", category="manpower")
    row = MachineStateLog(plc_id=plant[0], state="stopped", started_at=start, ended_at=start + timedelta(minutes=9))
    session.add_all([
        belt, people, row, TagMapping(plc_id=plant[0], field="total_count", db_number=1, byte_offset=0, data_type="DINT"),
        MachineStateLog(plc_id=plant[0], state="idle", started_at=start + timedelta(minutes=10),
                        ended_at=start + timedelta(minutes=10, seconds=30)),
        MachineStateLog(plc_id=plant[0], state="idle", started_at=start + timedelta(minutes=20),
                        ended_at=start + timedelta(minutes=25))])
    session.commit()
    service, user = OperatorService(session), AuthService(session).users.by_username("olga")
    for reason, state in ((people, "stopped"), (belt, "breakdown"), (people, "stopped")):
        service.set_breakdown_reason(row.id, reason.id, user, now)
        assert (row.state, row.reason_code_id) == (state, reason.id)
    view = service.shift(plant[0], "current", now).breakdowns
    assert [b.state for b in view] == ["idle", "stopped"]  # the short wait is left out
    service.set_breakdown_reason(view[0].id, people.id, user, now)
    assert session.get(MachineStateLog, view[0].id).state == "idle"
    live = OeeService(session).live(now).machines[0]
    assert [(x.reason, x.amount) for x in live.category_reasons if x.reason == "Manpower"] == [("Manpower", 14 * 60)]
