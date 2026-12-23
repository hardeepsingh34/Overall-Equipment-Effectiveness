import socket
import struct
from types import SimpleNamespace

import pytest

from app.core.errors import PlcError
from app.plc.client import AddressError, Endpoint
from app.plc.modbus import ModbusAddress
from app.plc.protocols import connect, parse_any, parse_for
from app.plc.reading import Tag, read_values
from app.services.auth_service import AuthService
from simulator.machine import SimulatedMachine
from simulator.modbus import SimulatedModbus


@pytest.fixture
def device():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = SimulatedModbus(SimulatedMachine("M", 4, seed=1), "127.0.0.1", port)
    server.machine.data.total_count, server.machine.data.reject_count = 70_000, 12
    server.start()
    yield Endpoint("127.0.0.1", port, protocol="modbus")
    server.stop()


@pytest.mark.parametrize("text, kind, shown", [
    ("HR0", "DINT", "HR0"), ("40001", "INT", "HR0"), ("400101", "REAL", "HR100"), ("ir7", "WORD", "IR7"),
    ("30010", "INT", "IR9"), ("CO5", "BOOL", "CO5"), ("00006", "BOOL", "CO5"), ("10001", "BOOL", "DI0"),
    ("HR5.3", "BOOL", "HR5.3"), ("HR5.12", "BOOL", "HR5.12"), ("40006.0", "BOOL", "HR5.0")])
def test_addresses(text, kind, shown):
    assert str(ModbusAddress.parse(text, kind)) == str(parse_any(text, kind)) == shown


@pytest.mark.parametrize("text, kind", [
    ("HR", "INT"), ("40000", "INT"), ("HR70000", "INT"), ("HR1", "BOOL"), ("HR1.16", "BOOL"), ("HR1.2", "INT"),
    ("CO1", "INT"), ("HR1", "BYTE"), ("DB1.DBW0", "INT"), ("50001", "INT")])
def test_bad_addresses(text, kind):
    with pytest.raises(ValueError):
        ModbusAddress.parse(text, kind)


def test_bits_and_word_order():
    raw = b"\x10\x08"  # bits 12 and 3 of one register
    for bit in range(16):
        a = ModbusAddress.parse(f"HR0.{bit}", "BOOL")
        assert a.decode(raw[a.byte_offset:]) == (bit in (3, 12))
    plc = SimpleNamespace(protocol="modbus", low_word_first=True)
    swapped = struct.pack(">HH", 70_000 & 0xFFFF, 70_000 >> 16)
    assert parse_for(plc, "HR0", "DINT").decode(swapped) == 70_000
    plc.low_word_first = False
    assert parse_for(plc, "HR0", "DINT").decode(struct.pack(">i", 70_000)) == 70_000


def test_reading_a_device(device):
    tags = {n: Tag(ModbusAddress.parse(a, k)) for n, a, k in (
        ("total", "HR0", "DINT"), ("rejects", "40003", "DINT"), ("status", "HR4", "INT"),
        ("cycle", "HR6", "REAL"), ("running", "CO0", "BOOL"), ("bit", "HR4.0", "BOOL"), ("missing", "HR50", "INT"))}
    with connect(device) as reader:
        assert reader.model() == "a Modbus device"
        assert read_values(reader, tags) == {
            "total": 70_000, "rejects": 12, "status": 1, "cycle": 4, "running": True, "bit": True}
        with pytest.raises(AddressError, match="does not have"):
            reader.read(3, 200, 2)
        with pytest.raises(AddressError, match="support"):
            reader.read(4, 0, 2)


@pytest.mark.parametrize("answer, message", [
    (b"\x00\x01\x00\x00\x00\x03\x01\x83\x0b", "gateway"), (b"\x00\x01\x00\x00\x00\x03\x01\x83\x04", "code 4"),
    (b"\x00\x09\x00\x00\x00\x03\x01\x83\x02", "not answer like"), (b"HTTP/1.1 400 Bad", "not answer like"),
    (b"\x00\x01\x00\x00\x00\x05\x01\x03\x04\x00\x00", "not answer like"), (b"\x00", "lost")])
def test_strange_answers(answer, message):
    with socket.create_server(("127.0.0.1", 0)) as server:
        with connect(Endpoint("127.0.0.1", server.getsockname()[1], protocol="modbus")) as reader:
            peer, _ = server.accept()
            peer.sendall(answer)
            peer.shutdown(socket.SHUT_WR)
            with pytest.raises(PlcError, match=message):
                reader.read(3, 0, 2)
            peer.close()


@pytest.mark.database
def test_setting_up_a_modbus_machine(device, client, session):
    AuthService(session).create_admin("admin", "a password")
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    body = {"name": "Line 1", "ip_address": device.ip, "port": device.port, "protocol": "modbus", "unit_id": 3}
    assert client.post("/api/plcs/test", json=body).json() == {"model": "a Modbus device"}
    found = client.post("/api/plcs/scan", json={"network": "127.0.0.0/30", "port": device.port, "protocol": "modbus"})
    assert [(f["ip"], f["is_plc"]) for f in found.json()] == [("127.0.0.1", True)]
    plc_id = client.post("/api/plcs", json=body).json()["id"]
    url = f"/api/plcs/{plc_id}"
    assert client.post("/api/plcs", json={**body, "name": "Line 2", "unit_id": 4}).status_code == 201  # same gateway
    assert client.post("/api/plcs", json={**body, "name": "Line 3"}).status_code == 409
    rows = [{"field": "total_count", "address": "40001", "data_type": "DINT"},
            {"field": "running", "address": "CO0", "data_type": "BOOL"}]
    assert client.put(f"{url}/mapping", json=rows).status_code == 204
    mapping = client.get(f"{url}/mapping").json()
    assert [r["address"] for r in mapping["rows"]] == ["HR0", "CO0"]
    assert all("BYTE" not in f["types"] for f in mapping["fields"])
    assert [r["value"] for r in client.post(f"{url}/mapping/read", json=rows).json()] == [70_000, True]
    assert client.post(f"{url}/read-address", json={"address": "DB1.DBW0", "data_type": "INT"}).json()["error"]
    assert client.post(f"{url}/blocks/search", json={}).status_code == 400
    assert client.put(url, json={**body, "protocol": "s7"}).status_code == 409  # its addresses are Modbus ones
