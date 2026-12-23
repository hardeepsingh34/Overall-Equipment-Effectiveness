import json
from datetime import date, time, timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from app.models import (Dashboard, DashboardVersion, MachineStateLog, Plc, ProductionCount, ReasonCode,
                        Shift, ShiftSchedule, ShiftSummary)
from app.schemas.operator import RejectIn
from app.services.auth_service import AuthService
from app.services.operator_service import OperatorService
from app.services.shift_calendar import local

pytestmark = pytest.mark.database


def login(client, username="admin"):
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"username": username, "password": "a password"}).status_code == 200


@pytest.fixture
def staff(client, session):
    auth = AuthService(session)
    auth.create_admin("admin", "a password")
    auth.create_user("olga", "a password", "operator")
    session.add_all([Dashboard(slug="1", name="LED 1"), Dashboard(slug="2", name="LED 2"),
                     Dashboard(slug="all", name="LED 5", kind="overview")])
    session.commit()
    login(client)
    return client


def add_plc(client, n):
    return client.post("/api/plcs", json={"name": f"M{n}", "ip_address": f"10.0.0.{n}"}).json()["id"]


def test_new_plcs_get_a_screen(staff):
    first, second, third = (add_plc(staff, n) for n in (1, 2, 3))
    assert [d["plc_id"] for d in staff.get("/api/displays").json()["displays"]] == [first, second, None]
    assert staff.put("/api/displays/1", json={"name": "Press", "plc_id": third}).status_code == 204
    assert staff.put("/api/displays/1", json={"name": "Press", "plc_id": 999}).status_code == 404
    assert staff.put("/api/displays/all", json={"name": "All", "plc_id": first}).status_code == 400
    staff.cookies.clear()  # an LED screen has no login
    screen = staff.get("/api/displays/1").json()
    assert (screen["name"], screen["plc_id"]) == ("Press", third) and screen["layout"]["components"]
    assert staff.get("/api/displays/nope").status_code == 404
    assert staff.get("/api/displays").status_code == 401
    assert staff.put("/api/displays/1", json={"name": "x", "plc_id": None}).status_code == 401


def test_published_layout_replaces_the_default(staff, session):
    before = staff.get("/api/displays/1").json()["version"]
    board = session.query(Dashboard).filter_by(slug="1").one()
    layout = {"columns": 24, "rows": 14, "components": []}
    session.add_all([DashboardVersion(dashboard_id=board.id, version=1, status="published", layout=layout),
                     DashboardVersion(dashboard_id=board.id, version=2, status="draft", layout={})])
    session.commit()
    after = staff.get("/api/displays/1").json()
    assert after["layout"] == layout and after["version"] != before


def test_live_messages(staff):
    add_plc(staff, 1)
    staff.cookies.clear()
    with staff, staff.websocket_connect("/ws/live") as a, staff.websocket_connect("/ws/live") as b:
        first = json.loads(a.receive_text())
        assert json.loads(b.receive_text())["machines"][0]["name"] == "M1"
        assert first["machines"][0]["state"] == "no_data" and set(first["versions"]) == {"1", "2", "all"}
        b.close()
        assert json.loads(a.receive_text())["time"] > first["time"]
        with pytest.raises(WebSocketDisconnect), staff.websocket_connect(
                "/ws/live", headers={"origin": "http://evil.example"}):
            pass


def test_users(staff, session):
    people = {u["username"]: u for u in staff.get("/api/users").json()}
    me, olga = people["admin"], people["olga"]
    assert staff.put(f"/api/users/{me['id']}", json={"role": "operator", "is_active": True}).status_code == 400
    assert staff.post("/api/users", json={"username": "OLGA", "password": "12345678", "role": "admin"}).status_code == 409
    assert staff.post(f"/api/users/{olga['id']}/password", json={"password": "new password"}).status_code == 204
    assert staff.put(f"/api/users/{olga['id']}", json={"role": "operator", "is_active": False}).status_code == 200
    staff.cookies.clear()
    assert staff.post("/api/auth/login", json={"username": "olga", "password": "new password"}).status_code == 401


def test_operators_cannot_reach_admin_pages(staff):
    login(staff, "olga")
    assert staff.get("/api/operator/machines").status_code == 200
    for path in ("/api/users", "/api/plcs", "/api/displays", "/api/settings/shifts", "/api/system/status"):
        assert staff.get(path).status_code == 403, path


# Operator entries, at fixed times on a Monday

def at(hour, minute=0):
    return local(date(2026, 3, 2), time(hour, minute))


@pytest.fixture
def plant(staff, session):
    plan = ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Morning", start_time=time(6), end_time=time(14), working_days=127),
        Shift(name="Evening", start_time=time(14), end_time=time(22), working_days=127)])
    plc = Plc(name="M9", ip_address="10.0.0.9", breakdown_reason_source="operator", reject_reason_source="operator")
    session.add_all([plan, plc])
    session.flush()
    session.add_all([
        ReasonCode(kind="breakdown", code=1, text="Belt"), ReasonCode(kind="breakdown", code=2, text="Shared"),
        ReasonCode(kind="breakdown", code=2, text="Own", plc_id=plc.id),
        ReasonCode(kind="breakdown", code=3, text="Hidden", is_active=False),
        ReasonCode(kind="reject", code=1, text="Scratch"),
        MachineStateLog(plc_id=plc.id, state="breakdown", started_at=at(7), ended_at=at(8)),
        MachineStateLog(plc_id=plc.id, state="breakdown", started_at=at(15), ended_at=at(16)),
        ProductionCount(plc_id=plc.id, minute=at(9), total=50, rejected=2),
        ProductionCount(plc_id=plc.id, minute=at(17), total=10, rejected=0),
        ShiftSummary(plc_id=plc.id, shift_id=plan.shifts[0].id, shift_date=date(2026, 3, 2), planned_sec=1,
                     run_sec=1, breakdown_sec=0, shutdown_sec=0, no_data_sec=0, total=50, rejected=2)])
    session.commit()
    return plc


def test_breakdown_reasons(plant, session):
    service, now = OperatorService(session), at(18)
    user = AuthService(session).users.by_username("olga")
    shift = service.shift(plant.id, "current", now)
    assert [r.text for r in shift.breakdown_reasons] == ["Belt", "Own"]
    assert [(b.reason, b.editable) for b in shift.breakdowns] == [(None, True)]
    belt, own = (r.id for r in shift.breakdown_reasons)
    service.set_breakdown_reason(shift.breakdowns[0].id, belt, user, now)
    service.set_breakdown_reason(shift.breakdowns[0].id, own, user, now)
    assert service.shift(plant.id, "current", now).breakdowns[0].reason == "Own"
    earlier = service.shift(plant.id, "previous", now)
    assert earlier.shift.name == "Morning"
    service.set_breakdown_reason(earlier.breakdowns[0].id, belt, user, now)
    with pytest.raises(Exception, match="not available"):
        service.set_breakdown_reason(shift.breakdowns[0].id, shift.reject_reasons[0].id, user, now)
    with pytest.raises(Exception, match="last one"):
        service.set_breakdown_reason(earlier.breakdowns[0].id, belt, user, now + timedelta(days=1))
    plant.breakdown_reason_source = "plc"
    session.commit()
    service.set_breakdown_reason(shift.breakdowns[0].id, belt, user, now)  # correcting an operator's choice
    session.get(MachineStateLog, shift.breakdowns[0].id).reason_user_id = None
    session.commit()
    with pytest.raises(Exception, match="came from the PLC"):
        service.set_breakdown_reason(shift.breakdowns[0].id, belt, user, now)


def test_rejects(plant, session):
    service, now = OperatorService(session), at(18)
    user = AuthService(session).users.by_username("olga")
    reason = service.shift(plant.id, "current", now).reject_reasons[0].id
    service.add_reject(plant.id, RejectIn(reason_id=reason, quantity=3), user, now)
    shift = service.shift(plant.id, "current", now)
    assert (shift.total, shift.rejected, shift.explained) == (10, 3, 3)
    assert (shift.reject_entries[0].username, shift.reject_entries[0].reason) == ("olga", "Scratch")
    with pytest.raises(Exception, match="more than the 10 parts"):
        service.add_reject(plant.id, RejectIn(reason_id=reason, quantity=8), user, now)

    # The morning shift is already closed, so its saved totals are corrected.
    service.add_reject(plant.id, RejectIn(shift="previous", reason_id=reason, quantity=5), user, now)
    assert session.query(ShiftSummary).one().rejected == 5
    entry = service.shift(plant.id, "previous", now).reject_entries[0]
    with pytest.raises(Exception, match="last one"):
        service.delete_reject(entry.id, now + timedelta(days=2))
    service.delete_reject(entry.id, now)
    assert session.query(ShiftSummary).one().rejected == 2  # what the PLC counted


def test_operator_over_http(plant, staff):
    login(staff, "olga")
    assert staff.get(f"/api/operator/machines/{plant.id}").json()["machine_name"] == "M9"
    assert staff.post(f"/api/operator/machines/{plant.id}/rejects", json={"reason_id": 1, "quantity": 0}).status_code == 422
    assert staff.put("/api/operator/breakdowns/999", json={"reason_id": 1}).status_code == 404
    staff.cookies.clear()
    assert staff.get("/api/operator/machines").status_code == 401
