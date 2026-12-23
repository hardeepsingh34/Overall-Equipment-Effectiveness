from datetime import UTC, date, datetime, timedelta

import pytest

from app.models import MachineStateLog, Plc, Shift, ShiftSchedule, ShiftSummary
from app.services.auth_service import AuthService

pytestmark = pytest.mark.database
TODAY, TOMORROW = date.today(), date.today() + timedelta(days=1)


@pytest.fixture
def admin(client, session):
    AuthService(session).create_admin("admin", "a password")
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    return client


def schedule(day, start="06:00", end="14:00", **changes):
    return {"effective_from": str(day), "shifts": [{
        "name": "Day", "start_time": start, "end_time": end, "working_days": 63,
        "breaks": [{"name": "Tea", "start_time": "10:00", "end_time": "10:15"}], **changes}]}


def test_shift_changes(admin):
    url = "/api/settings/shifts"
    assert admin.get(url).json() == {"current": None, "upcoming": [], "earliest": str(TODAY)}
    assert admin.put(url, json=schedule(TODAY)).status_code == 204
    assert admin.put(url, json=schedule(TODAY, end="15:00")).status_code == 204  # replaces it
    assert admin.put(url, json=schedule(TOMORROW, end="13:00")).status_code == 204
    data = admin.get(url).json()
    assert data["current"]["shifts"][0]["end_time"] == "15:00:00"
    assert data["current"]["shifts"][0]["breaks"][0]["name"] == "Tea"
    assert len(data["upcoming"]) == 1
    assert admin.put(url, json=schedule(TODAY - timedelta(days=1))).status_code == 409
    assert admin.put(url, json=schedule(TODAY, end="06:00")).status_code == 400
    assert admin.put(url, json=schedule(TODAY, start="06:00:30")).status_code == 422
    assert admin.delete(f"{url}/{data['current']['id']}").status_code == 409
    assert admin.delete(f"{url}/{data['upcoming'][0]['id']}").status_code == 204


def test_finished_shift_protects_today(admin, session):
    plc = Plc(name="M1", ip_address="10.0.0.1")
    plan = ShiftSchedule(effective_from=TODAY, shifts=[
        Shift(name="Day", start_time=datetime(1, 1, 1, 6).time(), end_time=datetime(1, 1, 1, 14).time())])
    session.add_all([plc, plan])
    session.flush()
    session.add(ShiftSummary(plc_id=plc.id, shift_id=plan.shifts[0].id, shift_date=TODAY, planned_sec=1,
                             run_sec=1, breakdown_sec=0, shutdown_sec=0, no_data_sec=0, total=0, rejected=0))
    session.commit()
    assert admin.get("/api/settings/shifts").json()["earliest"] == str(TOMORROW)
    assert admin.put("/api/settings/shifts", json=schedule(TODAY)).status_code == 409
    assert admin.put("/api/settings/shifts", json=schedule(TOMORROW)).status_code == 204


def test_reasons(admin, session):
    url = "/api/settings/reasons"
    new = {"kind": "breakdown", "code": 3, "text": " Motor overload "}
    reason = admin.post(url, json=new).json()
    assert reason["text"] == "Motor overload"
    assert admin.post(url, json=new).status_code == 409
    assert admin.post(url, json={**new, "plc_id": 999}).status_code == 404
    one = f"{url}/{reason['id']}"
    assert admin.put(one, json={"text": "Motor", "is_active": False}).json()["is_active"] is False
    plc = Plc(name="M1", ip_address="10.0.0.1")
    session.add(plc)
    session.flush()
    session.add(MachineStateLog(plc_id=plc.id, state="breakdown", reason_code_id=reason["id"],
                                started_at=datetime.now(UTC)))
    session.commit()
    assert admin.delete(one).status_code == 409
    other = admin.post(url, json={**new, "code": 4}).json()
    assert admin.delete(f"{url}/{other['id']}").status_code == 204


def test_calculation_setting_and_live_page(admin, client):
    assert admin.get("/api/settings/oee").json() == {"shutdown_reduces_oee": True, "andon_after_min": 5}
    assert admin.put("/api/settings/oee", json={"shutdown_reduces_oee": False, "andon_after_min": 0}).status_code == 204
    assert admin.get("/api/settings/oee").json() == {"shutdown_reduces_oee": False, "andon_after_min": 0}
    live = admin.get("/api/oee/live").json()
    assert live["machines"] == [] and live["shift"] is None
    client.cookies.clear()
    assert client.get("/api/oee/live").status_code == client.get("/api/settings/oee").status_code == 401
