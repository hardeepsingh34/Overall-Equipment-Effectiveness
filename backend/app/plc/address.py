"""Data block addresses such as DB10.DBD6, and decoding the bytes found there."""

import re
import struct
from dataclasses import dataclass

# Data type -> (letter used in the address, size in bytes, struct format)
TYPES = {
    "BOOL": ("X", 1, None),
    "BYTE": ("B", 1, ">B"),
    "INT": ("W", 2, ">h"),
    "WORD": ("W", 2, ">H"),
    "DINT": ("D", 4, ">i"),
    "DWORD": ("D", 4, ">I"),
    "REAL": ("D", 4, ">f"),
}
_PATTERN = re.compile(r"DB(\d{1,5})\.DB([XBWD])(\d{1,5})(?:\.([0-7]))?", re.IGNORECASE)


@dataclass(frozen=True)
class Address:
    db_number: int
    byte_offset: int
    data_type: str
    bit_offset: int = 0

    @classmethod
    def parse(cls, text: str, data_type: str) -> "Address":
        match = _PATTERN.fullmatch(text.strip())
        if data_type not in TYPES:
            raise ValueError(f"{data_type} is not a supported data type.")
        if not match:
            raise ValueError(f"'{text}' is not a valid address. Use a form like DB10.DBD6 or DB10.DBX4.0.")
        db, letter, byte, bit = match.groups()
        needed = TYPES[data_type][0]
        if letter.upper() != needed:
            raise ValueError(f"A {data_type} address must use DB{needed}, for example "
                             f"{cls(int(db), int(byte), data_type)}.")
        if (bit is not None) != (data_type == "BOOL"):
            raise ValueError("Only a BOOL address ends with a bit number, for example DB10.DBX4.0.")
        if not 1 <= int(db) <= 65535 or int(byte) > 65535:
            raise ValueError(f"'{text}' is outside the range a PLC can have.")
        return cls(int(db), int(byte), data_type, int(bit or 0))

    @property
    def size(self) -> int:
        return TYPES[self.data_type][1]

    def decode(self, raw: bytes) -> bool | int | float:
        if self.data_type == "BOOL":
            return bool(raw[0] >> self.bit_offset & 1)
        return struct.unpack(TYPES[self.data_type][2], raw[:self.size])[0]

    def __str__(self) -> str:
        bit = f".{self.bit_offset}" if self.data_type == "BOOL" else ""
        return f"DB{self.db_number}.DB{TYPES[self.data_type][0]}{self.byte_offset}{bit}"
