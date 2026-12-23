import socket
from pathlib import Path

import pytest

from app.models import MachineStateLog
from app.services.auth_service import AuthService
from simulator.machine import SimulatedMachine
from simulator.plc import SimulatedPlc

pytestmark = pytest.mark.database


@pytest.fixture
def admin(client, session):
    AuthService(session).create_admin("admin", "a password")
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    return client


@pytest.fixture
def simulated():
    """Two simulated PLCs on the same free port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    plcs = [SimulatedPlc(SimulatedMachine(f"M{i}", 4, seed=i), f"127.0.0.{i}", port) for i in (1, 2)]
    for plc in plcs:
        plc.start()
        plc.step(100)
    yield plcs
    for plc in plcs:
        plc.stop()


def details(plc=None, **changes):
    return {"name": "Machine 1", "ip_address": plc.ip if plc else "192.168.0.11",
            "port": plc.port if plc else 102, **changes}


@pytest.fixture
def plc_id(admin, simulated):
    return admin.post("/api/plcs", json=details(simulated[0])).json()["id"]


def test_login_is_needed(client):
    assert client.get("/api/plcs").status_code == 401
    assert client.post("/api/plcs/scan", json={"network": "127.0.0.0/29"}).status_code == 401


def test_add_edit_delete(admin):
    created = admin.post("/api/plcs", json=details())
    assert created.status_code == 201 and created.json()["ip_address"] == "192.168.0.11"
    url = f"/api/plcs/{created.json()['id']}"
    assert admin.post("/api/plcs", json=details(name="Copy")).status_code == 409
    assert admin.post("/api/plcs", json=details(ip_address="999.1.1.1")).status_code == 422
    assert admin.put(url, json=details(name="Press", ideal_cycle_sec=4.5)).json()["name"] == "Press"
    assert [p["name"] for p in admin.get("/api/plcs").json()] == ["Press"]
    assert admin.delete(url).status_code == 204
    assert admin.get(url).status_code == 404


def test_plc_with_history_is_kept(admin, session):
    from datetime import UTC, datetime
    plc_id = admin.post("/api/plcs", json=details()).json()["id"]
    session.add(MachineStateLog(plc_id=plc_id, state="idle", started_at=datetime.now(UTC)))
    session.commit()
    assert admin.delete(f"/api/plcs/{plc_id}").status_code == 409


def test_scan_finds_plcs(admin, simulated, plc_id):
    port = simulated[0].port
    found = admin.post("/api/plcs/scan", json={"network": "127.0.0.0/29", "port": port}).json()
    assert [(f["ip"], f["is_plc"], f["added_as"]) for f in found] == [
        ("127.0.0.1", True, "Machine 1"), ("127.0.0.2", True, None)]
    assert admin.post("/api/plcs/scan", json={"network": "8.8.8.0/24"}).status_code == 400


def test_connection_check(admin, simulated):
    assert admin.post("/api/plcs/test", json=details(simulated[0])).json()["model"]
    simulated[0].stop()
    assert admin.post("/api/plcs/test", json=details(simulated[0])).status_code == 502


def test_standard_block_is_picked_up(admin, simulated, plc_id):
    url = f"/api/plcs/{plc_id}"
    blocks = admin.post(f"{url}/blocks/search", json={"first": 1, "last": 30}).json()
    assert [(b["db_number"], b["size"]) for b in blocks] == [(10, 60)]
    rows = blocks[0]["rows"]
    assert admin.put(f"{url}/mapping", json=rows).status_code == 204
    assert admin.get(f"{url}/mapping").json()["rows"] == rows
    assert admin.get("/api/plcs").json()[0]["mapped"] is True
    values = {v["field"]: v["value"] for v in admin.post(f"{url}/mapping/read", json=rows).json()}
    data = simulated[0].machine.data
    assert (values["total_count"], values["status"], values["ideal_cycle_sec"]) == (
        data.total_count, data.status, 4.0) and data.total_count > 0
    assert admin.post(f"{url}/blocks/search", json={"first": 1, "last": 60000}).status_code == 400


def test_one_wrong_address_does_not_hide_the_others(admin, plc_id):
    row = lambda field, address, kind="DINT", **kw: {"field": field, "address": address, "data_type": kind, **kw}
    values = admin.post(f"/api/plcs/{plc_id}/mapping/read", json=[
        row("total_count", "DB10.DBD6"), row("reject_count", "DB10.DBD900"), row("status", "DB99.DBW0", "INT"),
        row("heartbeat", "nonsense", "INT"), row("ideal_cycle_sec", "DB10.DBD56", "REAL", scale=0.5)]).json()
    assert values[0]["value"] > 0 and values[4]["value"] == 2.0
    assert "past the end" in values[1]["error"] and "does not exist" in values[2]["error"]
    assert "not a valid address" in values[3]["error"]


def test_bad_mappings_are_not_saved(admin, plc_id):
    status = {"field": "status", "address": "DB10.DBW2", "data_type": "INT"}
    total = {"field": "total_count", "address": "DB10.DBD6", "data_type": "DINT"}
    url = f"/api/plcs/{plc_id}/mapping"
    for bad in ([status], [status, status, total], [status, {**total, "address": "x"}],
                [status, {**total, "data_type": "BOOL", "address": "DB10.DBX0.0"}],
                [status, total, {**total, "field": "made_up"}]):
        assert admin.put(url, json=bad).status_code == 400, bad
    assert admin.get(url).json()["rows"] == []


def test_import_and_block_view(admin, simulated, plc_id):
    source = (Path(__file__).parents[2] / "docs" / "plc" / "OEE_Data.db").read_text()
    result = admin.post(f"/api/plcs/{plc_id}/mapping/import", json={"db_number": 10, "source": source}).json()
    found = admin.post(f"/api/plcs/{plc_id}/blocks/search", json={"first": 10, "last": 10}).json()
    assert result["rows"] == found[0]["rows"] and result["tag_count"] == 17
    view = admin.get(f"/api/plcs/{plc_id}/blocks/10").json()
    cells = {c["offset"]: c for c in view["cells"]}
    assert view["size"] == 60 and len(cells) == 30
    assert cells[6]["dint_value"] == simulated[0].machine.data.total_count
    assert cells[56]["real_value"] == 4.0 and cells[58]["dint_value"] is None
    assert admin.get(f"/api/plcs/{plc_id}/blocks/11").status_code == 400
