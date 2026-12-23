import socket
import struct

import pytest
from snap7.client import Client

from app.plc.oee_db import FIELDS, IDENTIFICATION, SIZE, OeeData, Status
from simulator.machine import SimulatedMachine
from simulator.plc import DB_NUMBER, SimulatedPlc


def test_field_offsets_match_the_data():
    raw = OeeData(3, 7, 100_000, 250, list(range(1, 11)), 42, 4.5).to_bytes()
    formats = {"WORD": ">H", "INT": ">h", "DINT": ">i", "REAL": ">f"}
    values = {name: struct.unpack_from(formats[kind], raw, offset)[0]
              for name, (offset, kind) in FIELDS.items()}
    assert SIZE == 60
    assert values == {"identification": IDENTIFICATION, "status": 3, "breakdown_reason": 7,
                      "total_count": 100_000, "reject_count": 250,
                      **{f"reject_reason_{n}": n for n in range(1, 11)},
                      "heartbeat": 42, "ideal_cycle_sec": 4.5}


def test_other_blocks_are_not_accepted():
    with pytest.raises(ValueError):
        OeeData.from_bytes(bytes(SIZE))


def test_machine_behaves_like_a_real_one():
    machine, states, last = SimulatedMachine("M", 4, seed=1), set(), 0
    for _ in range(24 * 3600):
        before = machine.data.status
        machine.step(1)
        data = machine.data
        states.add(data.status)
        assert data.total_count >= last
        if before != Status.RUNNING and data.status == before:
            assert data.total_count == last
        assert (data.breakdown_reason > 0) == (data.status == Status.BREAKDOWN)
        last = data.total_count
    assert states == set(Status)
    assert sum(data.rejects_by_reason) == data.reject_count > 0


def test_machine_without_reasons():
    machine = SimulatedMachine("M", 4, sends_reasons=False, seed=1)
    machine.step(24 * 3600)
    assert machine.data.reject_count > 0 and sum(machine.data.rejects_by_reason) == 0


def test_reading_over_the_s7_protocol():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    plc = SimulatedPlc(SimulatedMachine("M", 4, seed=1), "127.0.0.1", port)
    plc.start()
    client = Client()
    try:
        client.connect("127.0.0.1", 0, 1, port)
        plc.step(100)
        assert OeeData.from_bytes(client.db_read(DB_NUMBER, 0, SIZE)) == plc.machine.data
    finally:
        client.disconnect()
        plc.stop()
