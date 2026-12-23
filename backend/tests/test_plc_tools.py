import struct
from pathlib import Path

import pytest

from app.plc import oee_db
from app.plc.address import Address
from app.plc.fields import FIELDS, check_fields
from app.plc.scanner import parse_network
from app.plc.tia_import import read_block, suggest

STANDARD = Path(__file__).parents[2] / "docs" / "plc" / "OEE_Data.db"


def addresses(source, db=5):
    return {t.name: str(t.address) for t in read_block(source, db)}


def block(body):
    return f"DATA_BLOCK \"X\"\n{{ S7_Optimized_Access := 'FALSE' }}\nVERSION : 0.1\nSTRUCT\n{body}\nEND_STRUCT;\nBEGIN\nEND_DATA_BLOCK"


@pytest.mark.parametrize("text, kind", [("DB10.DBD6", "DINT"), ("db10.dbx4.7", "BOOL"),
                                        ("DB1.DBW0", "INT"), (" DB3.DBB9 ", "BYTE")])
def test_addresses_round_trip(text, kind):
    assert str(Address.parse(text, kind)) == text.strip().upper()


@pytest.mark.parametrize("text, kind", [
    ("DB10.DBW6", "DINT"), ("DB10.DBX4", "BOOL"), ("DB10.DBX4.8", "BOOL"), ("DB10.DBD6.1", "DINT"),
    ("DB0.DBW0", "INT"), ("DB10", "INT"), ("M0.0", "BOOL"), ("DB10.DBD6", "LREAL"), ("DB70000.DBW0", "INT")])
def test_bad_addresses(text, kind):
    with pytest.raises(ValueError):
        Address.parse(text, kind)


def test_decoding():
    assert Address(1, 0, "DINT").decode(struct.pack(">i", -5)) == -5
    assert Address(1, 0, "WORD").decode(b"\xff\xff") == 65535
    assert Address(1, 0, "BOOL", 3).decode(b"\x08") is True


def test_file_for_the_plc_team_matches_the_app():
    """The importer reads the file we hand out, so all three must agree."""
    found = suggest(read_block(STANDARD.read_text(), 10))
    expected = {name: str(Address(10, offset, kind))
                for name, (offset, kind) in oee_db.FIELDS.items() if name in FIELDS}
    assert {k: str(v) for k, v in found.items()} == expected


def test_layout_rules():
    assert addresses(block("""
        a : Bool; b : Bool := TRUE;   // comment ; with : symbols
        c : Byte; d : Bool; "e f" {ExternalWritable := 'False'} : Int := 5;
        s : String[3] := 'a;b'; f : Real;
        g : Array[0..8] of Bool; h : Byte;
        n : Struct x : Bool; y : DInt; END_STRUCT; z : Bool;""")) == {
        "a": "DB5.DBX0.0", "b": "DB5.DBX0.1", "c": "DB5.DBB1", "d": "DB5.DBX2.0", "e f": "DB5.DBW4",
        # String[3] takes bytes 6 to 10, so the REAL starts at 12.
        "f": "DB5.DBD12", **{f"g[{i}]": f"DB5.DBX{16 + i // 8}.{i % 8}" for i in range(9)},
        "h": "DB5.DBB18", "n.x": "DB5.DBX20.0", "n.y": "DB5.DBD22", "z": "DB5.DBX26.0"}


def test_plc_data_types():
    source = 'TYPE "Motor"\nVERSION : 0.1\nSTRUCT\nrun : Bool; amps : Real;\nEND_STRUCT;\nEND_TYPE\n'
    assert addresses(source + block('m : Array[1..2] of "Motor";')) == {
        "m[1].run": "DB5.DBX0.0", "m[1].amps": "DB5.DBD2", "m[2].run": "DB5.DBX6.0", "m[2].amps": "DB5.DBD8"}
    whole = 'DATA_BLOCK "D"\n{ S7_Optimized_Access := \'FALSE\' }\nVERSION : 0.1\n"Motor"\nBEGIN\nEND_DATA_BLOCK'
    assert addresses(source + whole) == {"run": "DB5.DBX0.0", "amps": "DB5.DBD2"}


@pytest.mark.parametrize("source, message", [
    ("hello", "No data block"), ("", "No data block"), (block("a : Int"), "Could not read|too early"),
    (block("a : TON_TIME;"), "not supported"), (block('a : "Other";'), "does not include"),
    (block("a : Array[1..2, 1..3] of Int;"), "more than one dimension"),
    (block("a : Array[1..999999999] of LReal;"), "too large"),
    (block("a : Int;").replace("FALSE", "TRUE"), "optimized access")])
def test_files_that_cannot_be_imported(source, message):
    with pytest.raises(ValueError, match=message):
        read_block(source, 1)


def test_suggestions_use_common_names():
    tags = read_block(block("""MotorRunning : Bool; MachineFault : Bool; FaultCode : Int; ScrapQty : DInt;
        ProductionCount : DInt; Temperature : Real; IdealCycleTime : Time; CycleTime : Time;"""), 1)
    assert set(suggest(tags)) == {"running", "breakdown", "breakdown_reason", "reject_count",
                                  "total_count", "ideal_cycle_sec"}


def test_required_fields():
    check_fields(set())
    check_fields({"status", "total_count"})
    check_fields({"total_count"})  # a line that only sends a count
    check_fields({"running", "breakdown", "total_count"})
    for bad in ({"status"}, {"breakdown", "total_count"}, {"status", "running", "total_count"}):
        with pytest.raises(ValueError):
            check_fields(bad)


def test_networks_that_can_be_scanned():
    assert str(parse_network("192.168.0.15/24")) == "192.168.0.0/24"
    for bad in ("10.0.0.0/8", "8.8.8.0/24", "hello", "::1/128"):
        with pytest.raises(ValueError):
            parse_network(bad)
