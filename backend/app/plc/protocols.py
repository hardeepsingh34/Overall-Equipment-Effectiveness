"""Chooses between Siemens S7 and Modbus TCP, so the rest of the app does not have to."""

from contextlib import AbstractContextManager

from .address import Address
from .client import Endpoint, PlcReader, connect_s7
from .modbus import ModbusAddress, ModbusReader, connect_modbus

PROTOCOLS = ("s7", "modbus")


def connect(endpoint: Endpoint) -> AbstractContextManager[PlcReader | ModbusReader]:
    return (connect_modbus if endpoint.protocol == "modbus" else connect_s7)(endpoint)


def parse_any(text: str, data_type: str) -> Address:
    """An address of either kind: Siemens ones start with DB."""
    return (Address if text.strip().upper().startswith("DB") else ModbusAddress).parse(text, data_type)


def address_for(plc, db_number: int, byte_offset: int, data_type: str, bit_offset: int = 0) -> Address:
    """An address as it is stored, read the way this device needs."""
    if plc.protocol == "modbus":
        return ModbusAddress(db_number, byte_offset, data_type, bit_offset, plc.low_word_first)
    return Address(db_number, byte_offset, data_type, bit_offset)


def parse_for(plc, text: str, data_type: str) -> Address:
    """An address typed for one device. Raises ValueError if it is the other kind."""
    a = (ModbusAddress if plc.protocol == "modbus" else Address).parse(text, data_type)
    return address_for(plc, a.db_number, a.byte_offset, a.data_type, a.bit_offset)
