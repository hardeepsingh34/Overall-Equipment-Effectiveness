"""Read-only access to a Siemens PLC. Nothing in this app writes to a PLC."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from snap7.client import Client
from snap7.error import S7ConnectionError, S7Error, S7ProtocolError, S7TimeoutError

from app.core.errors import PlcError

logging.getLogger("snap7").setLevel(logging.CRITICAL)  # failures are reported to the user instead


class AddressError(Exception):
    """The PLC answered, but this address cannot be read."""


@dataclass(frozen=True)
class Endpoint:
    ip: str
    port: int = 102
    rack: int = 0
    slot: int = 1
    protocol: str = "s7"
    unit_id: int = 1  # only for Modbus


class PlcReader:
    def __init__(self, client: Client):
        self._client = client

    def read(self, db_number: int, start: int, size: int) -> bytes:
        try:
            return bytes(self._client.db_read(db_number, start, size))
        except (S7ConnectionError, S7TimeoutError, OSError) as err:
            raise PlcError("The connection to the PLC was lost.") from err
        except S7ProtocolError as err:
            raise AddressError(_explain(str(err), db_number)) from err
        except S7Error as err:
            raise PlcError(f"The PLC could not be read: {err}") from err

    def readable(self, db_number: int, start: int = 0) -> bool:
        try:
            self.read(db_number, start, 1)
            return True
        except AddressError:
            return False

    def block_size(self, db_number: int) -> int:
        """Bytes that can be read from a block, found by halving the range."""
        low, high = 0, 65536
        while high - low > 1:
            middle = (low + high) // 2
            if self.readable(db_number, middle):
                low = middle
            else:
                high = middle
        return low + 1

    def model(self) -> str | None:
        """CPU model, where the PLC gives it."""
        try:
            name = self._client.get_cpu_info().ModuleTypeName
        except (S7Error, OSError, ValueError):
            return None
        return name.decode("latin-1").strip("\x00 ") or None


def _explain(message: str, db_number: int) -> str:
    if "0x0a" in message:
        return f"DB{db_number} does not exist, or has optimized block access switched on."
    if "0x05" in message:
        return f"This address is past the end of DB{db_number}."
    if "0x03" in message:
        return "The PLC refused. Allow PUT/GET access in the CPU's protection settings."
    return f"The PLC refused: {message}"


@contextmanager
def connect_s7(endpoint: Endpoint) -> Iterator[PlcReader]:
    client = Client()
    try:
        client.connect(endpoint.ip, endpoint.rack, endpoint.slot, endpoint.port)
    except (S7Error, OSError) as err:
        client.disconnect()
        raise PlcError(f"No PLC answered at {endpoint.ip}. Check the IP address, the cable, "
                       "and the rack and slot (0 and 1 for an S7-1200).") from err
    try:
        yield PlcReader(client)
    finally:
        client.disconnect()
