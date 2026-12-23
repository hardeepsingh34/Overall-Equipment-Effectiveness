"""Layout of the standard OEE data block that every PLC provides.

It must match docs/plc/OEE_Data.db. Siemens stores numbers big-endian, and with
"Optimized block access" off each field sits at the fixed byte offset below.
"""

import struct
from dataclasses import astuple, dataclass, field
from enum import IntEnum

IDENTIFICATION = 0x0EE1
REJECT_REASONS = 10

# Field name -> (byte offset, S7 data type)
FIELDS = {
    "identification": (0, "WORD"),
    "status": (2, "INT"),
    "breakdown_reason": (4, "INT"),
    "total_count": (6, "DINT"),
    "reject_count": (10, "DINT"),
    **{f"reject_reason_{n}": (10 + 4 * n, "DINT") for n in range(1, REJECT_REASONS + 1)},
    "heartbeat": (54, "INT"),
    "ideal_cycle_sec": (56, "REAL"),
}
_FORMAT = struct.Struct(f">Hhhii{REJECT_REASONS}ihf")
SIZE = _FORMAT.size  # 60 bytes


class Status(IntEnum):
    RUNNING = 1
    IDLE = 2
    BREAKDOWN = 3
    SHUTDOWN = 4


@dataclass
class OeeData:
    status: int = Status.IDLE
    breakdown_reason: int = 0
    total_count: int = 0
    reject_count: int = 0
    rejects_by_reason: list[int] = field(default_factory=lambda: [0] * REJECT_REASONS)
    heartbeat: int = 0
    ideal_cycle_sec: float = 0.0

    def to_bytes(self) -> bytes:
        status, reason, total, rejects, by_reason, heartbeat, cycle = astuple(self)
        return _FORMAT.pack(IDENTIFICATION, status, reason, total, rejects, *by_reason,
                            heartbeat, cycle)

    @classmethod
    def from_bytes(cls, raw: bytes) -> "OeeData":
        identification, status, reason, total, rejects, *rest = _FORMAT.unpack(raw[:SIZE])
        if identification != IDENTIFICATION:
            raise ValueError("This is not the standard OEE data block.")
        return cls(status, reason, total, rejects, rest[:REJECT_REASONS], *rest[REJECT_REASONS:])
