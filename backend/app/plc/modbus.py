"""Read-only Modbus TCP, for machines and gateways that are not Siemens.

Only the four reading functions exist here, so this app cannot change anything in a machine.
An address keeps its function code as db_number and its place in bytes, so the rest of
the app can treat registers like a data block.
"""

import re
import socket
import struct
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import count

from app.core.errors import PlcError

from .address import TYPES, Address
from .client import AddressError, Endpoint

COILS, DISCRETE, HOLDING, INPUT = 1, 2, 3, 4
_AREAS = {"CO": COILS, "DI": DISCRETE, "HR": HOLDING, "IR": INPUT}
_NAMES = {code: name for name, code in _AREAS.items()}
_CLASSIC = {"0": COILS, "1": DISCRETE, "3": INPUT, "4": HOLDING}
_PATTERN = re.compile(r"(CO|DI|HR|IR)(\d{1,5})(?:\.(\d{1,2}))?", re.IGNORECASE)
_CLASSIC_PATTERN = re.compile(r"([0134])(\d{4,5})(?:\.(\d{1,2}))?")
TIMEOUT = 2.0


@dataclass(frozen=True)
class ModbusAddress(Address):
    low_word_first: bool = False  # how the device orders the two registers of a 32-bit value

    @classmethod
    def parse(cls, text: str, data_type: str) -> "ModbusAddress":
        if data_type not in TYPES or data_type == "BYTE":
            raise ValueError(f"{data_type} cannot be read over Modbus.")
        if match := _PATTERN.fullmatch(text.strip()):
            area, number = _AREAS[match[1].upper()], int(match[2])
        elif match := _CLASSIC_PATTERN.fullmatch(text.strip()):
            area, number = _CLASSIC[match[1]], int(match[2]) - 1  # 40001 is the first register
        else:
            raise ValueError(f"'{text}' is not a valid Modbus address. Use a form like HR0, IR10, CO5 or 40001.")
        if not 0 <= number <= 65535:
            raise ValueError(f"'{text}' is outside the range Modbus can have.")
        if area in (COILS, DISCRETE):
            if data_type != "BOOL" or match[3]:
                raise ValueError("Coils and discrete inputs are BOOL values, without a bit number.")
            return cls(area, number, data_type)
        if data_type != "BOOL":
            if match[3]:
                raise ValueError("Only a BOOL address ends with a bit number, for example HR5.3.")
            return cls(area, number * 2, data_type)
        if match[3] is None or int(match[3]) > 15:
            raise ValueError("Add the bit of the register, 0 to 15, for example HR5.3.")
        bit = int(match[3])
        return cls(area, number * 2 + (bit < 8), data_type, bit % 8)  # the high byte comes first

    def decode(self, raw: bytes) -> bool | int | float:
        if self.db_number in (COILS, DISCRETE):
            return bool(raw[0])
        if self.low_word_first and self.size == 4:
            raw = raw[2:4] + raw[:2]
        return super().decode(raw)

    def __str__(self) -> str:
        name = _NAMES[self.db_number]
        if self.db_number in (COILS, DISCRETE):
            return f"{name}{self.byte_offset}"
        bit = f".{self.bit_offset + (0 if self.byte_offset % 2 else 8)}" if self.data_type == "BOOL" else ""
        return f"{name}{self.byte_offset // 2}{bit}"


class ModbusReader:
    def __init__(self, connection: socket.socket, unit_id: int):
        self._connection, self._unit = connection, unit_id
        self._numbers = count(1)

    def read(self, area: int, start: int, size: int) -> bytes:
        """Bytes of registers, or one byte (0 or 1) for each coil."""
        if area in (COILS, DISCRETE):
            raw = self._request(area, start, size, (size + 7) // 8)
            return bytes(raw[i // 8] >> i % 8 & 1 for i in range(size))
        first, last = start // 2, (start + size + 1) // 2
        raw = self._request(area, first, last - first, (last - first) * 2)
        return raw[start - first * 2:][:size]

    def model(self) -> str:
        """Proves that the device answers, not only that the port is open."""
        try:
            self.read(HOLDING, 0, 2)
        except AddressError:
            pass  # it answered, but does not have this register
        return "a Modbus device"

    def _request(self, function: int, start: int, quantity: int, expected: int) -> bytes:
        number = next(self._numbers) % 65536
        try:
            self._connection.sendall(struct.pack(">HHHBBHH", number, 0, 6, self._unit, function, start, quantity))
            answered, protocol, length, _ = struct.unpack(">HHHB", self._receive(7))
            if answered != number or protocol or not 3 <= length <= 254:
                raise PlcError("The device did not answer like a Modbus device.")
            code, *data = self._receive(length - 1)
        except OSError as err:
            raise PlcError("The connection to the Modbus device was lost, or it did not answer in time. "
                           "Check the unit ID.") from err
        if code == function | 0x80:
            raise _refused(data[0], self._unit)
        if code != function or data[0] != expected or len(data) != expected + 1:
            raise PlcError("The device did not answer like a Modbus device.")
        return bytes(data[1:])

    def _receive(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self._connection.recv(size - len(data))
            if not part:
                raise ConnectionError("closed by the device")
            data += part
        return data


def _refused(code: int, unit: int) -> Exception:
    if code == 1:
        return AddressError("The device does not support this kind of address.")
    if code in (2, 3):
        return AddressError("The device does not have this address.")
    if code in (10, 11):
        return PlcError(f"The gateway answered, but the device behind it with unit ID {unit} did not.")
    return PlcError(f"The Modbus device reported a problem (code {code}).")


@contextmanager
def connect_modbus(endpoint: Endpoint) -> Iterator[ModbusReader]:
    try:
        connection = socket.create_connection((endpoint.ip, endpoint.port), TIMEOUT)
    except OSError as err:
        raise PlcError(f"No Modbus device answered at {endpoint.ip}. Check the IP address, the port "
                       "and the cable.") from err
    with connection:
        yield ModbusReader(connection, endpoint.unit_id)
