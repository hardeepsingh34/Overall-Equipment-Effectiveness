from datetime import date, time, timedelta

import pytest

from app.models import (AndonCall, MachineStateLog, Plc, PlcStatus, ReasonCode, Shift, ShiftBreak, ShiftSchedule,
                        TagMapping)
from app.services.auth_service import AuthService
from app.services.oee_service import OeeService
from app.services.report_service import ReportService
from app.services.settings_service import SettingsService
from app.schemas.settings import OeeSettings
from app.services.shift_calendar import local

pytestmark = pytest.mark.database
MONDAY = date(2026, 3, 2)


@pytest.fixture
def line(client, session):
    AuthService(session).create_user("olga", "a password", "operator")
    plc = Plc(name="Line 1", ip_address="10.0.0.1")
    session.add_all([plc, ShiftSchedule(effective_from=date(2026, 1, 1), shifts=[
        Shift(name="Day", start_time=time(6), end_time=time(14), working_days=127,
              breaks=[ShiftBreak(name="Lunch", start_time=time(10), end_time=time(11))])])])
    session.commit()
    client.post("/api/auth/login", json={"username": "olga", "password": "a password"})
    return plc.id


def test_calling_answering_and_solving(line, client, session):
    url, calls = f"/api/operator/machines/{line}", lambda: client.get(f"/api/operator/machines/{line}").json()["calls"]
    assert client.post(f"{url}/calls", json={"kind": "material"}).status_code == 204
    assert client.post(f"{url}/calls", json={"kind": "material"}).status_code == 409
    assert client.post(f"{url}/calls", json={"kind": "coffee"}).status_code == 422
    assert client.post("/api/operator/machines/999/calls", json={"kind": "material"}).status_code == 404
    call = calls()[0]
    assert (call["text"], call["answered"]) == ("Material needed", False)
    assert client.get("/api/operator/machines").json()[0]["calls"] == 1
    assert client.post(f"/api/operator/calls/{call['id']}/answer").status_code == 204
    assert (calls()[0]["answered"], calls()[0]["answered_by"]) == (True, "olga")
    assert client.post(f"/api/operator/calls/{call['id']}/close").status_code == 204
    assert client.post(f"/api/operator/calls/{call['id']}/close").status_code == 404
    assert calls() == []
    assert client.post(f"{url}/calls", json={"kind": "material"}).status_code == 204  # it can be called again
    client.cookies.clear()
    assert client.post(f"{url}/calls", json={"kind": "quality"}).status_code == 401


def test_long_stops_raise_an_alert(line, session):
    start = local(MONDAY, time(9, 50))
    belt = ReasonCode(kind="breakdown", code=1, text="Belt")
    state = MachineStateLog(plc_id=line, state="stopped", started_at=start)
    status = PlcStatus(plc_id=line, updated_at=start, last_seen_at=start)
    session.add_all([belt, state, status,
                     TagMapping(plc_id=line, field="total_count", db_number=1, byte_offset=0, data_type="DINT")])
    session.commit()

    def calls(minutes):
        status.updated_at = status.last_seen_at = start + timedelta(minutes=minutes)
        session.commit()
        return [(c.text, c.answered) for c in OeeService(session).live(status.last_seen_at).machines[0].calls]
    assert calls(4) == [] and calls(6) == [("Stopped", False)]
    assert calls(30) == []  # lunch
    assert calls(75) == [("Stopped", False)]
    state.state, state.reason_code_id = "breakdown", belt.id
    assert calls(75) == [("Breakdown: Belt", True)]
    session.add(AndonCall(plc_id=line, kind="maintenance", started_at=start))
    assert calls(75) == [("Maintenance needed", False)]  # one message is enough
    session.query(AndonCall).delete()
    SettingsService(session).save_oee_settings(OeeSettings(shutdown_reduces_oee=True, andon_after_min=0))
    assert calls(75) == []


def test_calls_in_reports(line, session):
    at = local(MONDAY, time(8))
    minute = timedelta(minutes=1)
    session.add_all([
        AndonCall(plc_id=line, kind="quality", started_at=at, answered_at=at + 2 * minute, closed_at=at + 10 * minute),
        AndonCall(plc_id=line, kind="quality", started_at=at + 20 * minute, answered_at=at + 24 * minute),
        AndonCall(plc_id=line, kind="material", started_at=at + timedelta(days=1))])
    session.commit()
    row, = ReportService(session).report(MONDAY, MONDAY).calls
    assert (row.kind, row.count, row.answer_sec, row.solve_sec) == ("Quality", 2, 180, 600)
