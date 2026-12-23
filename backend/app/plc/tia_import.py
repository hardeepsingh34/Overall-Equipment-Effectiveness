"""Reads a data block source file exported from TIA Portal and works out addresses.

Follows the S7 rules for blocks without optimized access: BOOLs pack into bits,
one-byte values use the next byte, and everything else, including arrays and
structs, starts on an even byte.
"""

import re
from dataclasses import dataclass

from .address import Address

# TIA type -> (size in bytes, type used by this app, or None if it cannot be mapped)
SCALARS = {
    "byte": (1, "BYTE"), "usint": (1, "BYTE"), "sint": (1, None), "char": (1, None),
    "int": (2, "INT"), "word": (2, "WORD"), "uint": (2, "WORD"), "wchar": (2, None),
    "date": (2, None), "s5time": (2, None),
    "dint": (4, "DINT"), "dword": (4, "DWORD"), "udint": (4, "DWORD"), "real": (4, "REAL"),
    "time": (4, "DINT"), "time_of_day": (4, None), "tod": (4, None),
    "lreal": (8, None), "lint": (8, None), "ulint": (8, None), "lword": (8, None),
    "ltime": (8, None), "date_and_time": (8, None), "dt": (8, None), "dtl": (12, None),
}
MAX_TAGS = 5000
MAX_BYTES = 65536
_TOKEN = re.compile(r"""
    //[^\n]* | \(\*.*?\*\) | (?P<text>'(?:\$.|[^'$])*') | "(?P<quoted>[^"]+)"
    | (?P<symbol>:=|\.\.|[{}\[\]:;,]) | (?P<word>[^\s:;,'"{}\[\]().]+) | \S""", re.VERBOSE | re.DOTALL)


@dataclass(frozen=True)
class Tag:
    name: str
    address: Address


class _Parser:
    def __init__(self, source: str):
        self.tokens: list[tuple[str, str]] = []
        for m in _TOKEN.finditer(source):
            if m.lastgroup:
                self.tokens.append((m.lastgroup, m[m.lastgroup]))
            elif not m[0].startswith(("//", "(*")):
                self.tokens.append(("symbol", m[0]))
        self.at = 0
        self.types: dict[str, list] = {}
        self.optimized = False

    def peek(self) -> str:
        """The next token in lower case. Quoted names never look like keywords."""
        if self.at >= len(self.tokens):
            return ""
        kind, value = self.tokens[self.at]
        return f'"{value}"' if kind == "quoted" else value.lower()

    def next(self) -> str:
        if self.at >= len(self.tokens):
            raise ValueError("The file ends too early. Export the block again.")
        self.at += 1
        return self.tokens[self.at - 1][1]

    def expect(self, value: str) -> None:
        if self.peek() != value:
            raise ValueError(f"Could not read the file near '{self.peek() or 'the end'}'.")
        self.at += 1

    def attributes(self) -> None:
        if self.peek() != "{":
            return
        words = []
        while self.peek() != "}":
            words.append(self.next().strip("'").lower())
        self.at += 1
        if "s7_optimized_access" in words:
            self.optimized = "true" in words[words.index("s7_optimized_access"):][:3]

    def parse(self) -> list:
        """Returns the members of the first data block."""
        while self.at < len(self.tokens):
            keyword = self.peek()
            if keyword not in ("type", "data_block"):
                self.at += 1
                continue
            self.at += 1
            name = self.next().lower()
            self.attributes()
            while self.peek() not in ("struct", "var"):
                if keyword == "data_block" and self.peek().startswith('"'):
                    return self.user_type(self.next())
                self.next()
            members = self.members("end_struct" if self.next().lower() == "struct" else "end_var")
            if keyword == "data_block":
                return members
            self.types[name] = members
        raise ValueError("No data block was found in this file.")

    def members(self, end: str) -> list:
        found = []
        while self.peek() != end:
            if end == "end_var" and self.peek() in ("retain", "non_retain"):
                self.at += 1
                continue
            name = self.next()
            self.attributes()
            self.expect(":")
            found.append((name, self.type()))
            while self.peek() != ";":  # skip a start value
                self.next()
            self.at += 1
        self.at += 1
        return found

    def type(self):
        quoted = self.peek().startswith('"')
        word = self.next()
        lower = word.lower()
        if quoted:
            return ("struct", self.user_type(word))
        if lower == "struct":
            return ("struct", self.members("end_struct"))
        if lower == "array":
            self.expect("[")
            low = self.number()
            self.expect("..")
            high = self.number()
            if self.peek() == ",":
                raise ValueError("Arrays with more than one dimension are not supported. "
                                 "Enter those addresses by hand.")
            self.expect("]")
            self.expect("of")
            return ("array", low, high, self.type())
        if lower in ("string", "wstring"):
            length = 254
            if self.peek() == "[":
                self.at += 1
                length = self.number()
                self.expect("]")
            return ("block", length + 2 if lower == "string" else 2 * length + 4)
        if lower == "bool" or lower in SCALARS:
            return ("scalar", lower)
        raise ValueError(f"The type '{word}' is not supported. Enter those addresses by hand.")

    def user_type(self, name: str) -> list:
        if name.lower() not in self.types:
            raise ValueError(f'The file uses the PLC data type "{name}" but does not include it. '
                             "Export the block together with its dependent types.")
        return self.types[name.lower()]

    def number(self) -> int:
        text = self.next()
        sign = -1 if text == "-" else 1
        text = self.next() if text == "-" else text
        try:
            return sign * int(text)
        except ValueError:
            raise ValueError(f"'{text}' was found where a number was expected.") from None


class _Layout:
    def __init__(self, db_number: int):
        self.db = db_number
        self.byte = self.bit = 0
        self.tags: list[Tag] = []

    def whole_byte(self) -> None:
        if self.bit:
            self.byte, self.bit = self.byte + 1, 0

    def even_byte(self) -> None:
        self.whole_byte()
        self.byte += self.byte % 2

    def add(self, name: str, data_type: str | None) -> None:
        if data_type:
            self.tags.append(Tag(name, Address(self.db, self.byte, data_type, self.bit)))
        if len(self.tags) > MAX_TAGS or self.byte > MAX_BYTES:
            raise ValueError("This block is too large to import. Enter the addresses by hand.")

    def place(self, name: str, kind: tuple) -> None:
        if kind[0] == "scalar":
            if kind[1] == "bool":
                self.add(name, "BOOL")
                self.bit += 1
                if self.bit == 8:
                    self.whole_byte()
                return
            size, data_type = SCALARS[kind[1]]
            self.whole_byte() if size == 1 else self.even_byte()
            self.add(name, data_type)
            self.byte += size
            return
        self.even_byte()
        if kind[0] == "block":
            self.byte += kind[1]
            self.add(name, None)
        elif kind[0] == "struct":
            for member, member_type in kind[1]:
                self.place(f"{name}.{member}", member_type)
        else:
            _, low, high, item = kind
            for index in range(low, high + 1):
                self.place(f"{name}[{index}]", item)
                self.add(name, None)  # keeps the size limit working for unmapped types
        self.even_byte()


def read_block(source: str, db_number: int) -> list[Tag]:
    parser = _Parser(source)
    try:
        members = parser.parse()
    except RecursionError:
        raise ValueError("This block is nested too deeply to import.") from None
    if parser.optimized:
        raise ValueError("This block has optimized access, so it has no fixed addresses. Switch off "
                         "'Optimized block access' in TIA Portal, download it and export it again.")
    layout = _Layout(db_number)
    for name, kind in members:
        layout.place(name, kind)
    return layout.tags


def _words(name: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name)}


_REJECT = {"reject", "rejects", "rejected", "scrap", "nok", "ng", "bad"}
_REASON = {"reason", "reasons", "code", "cause"}
_FAULT = {"breakdown", "fault", "failure", "trip", "tripped"}
_MAKE = {"total", "production", "produced", "parts"}
_COUNT = {"count", "counter", "qty", "quantity"}


def _match(tag: Tag) -> str | None:
    words, kind = _words(tag.name), tag.address.data_type
    if kind == "BOOL":
        for field, names in (("heartbeat", {"heartbeat", "watchdog"}), ("breakdown", _FAULT),
                             ("shutdown", {"shutdown"}), ("running", {"run", "running"})):
            if words & names:
                return field
        return None
    if "cycle" in words:
        return "ideal_cycle_sec" if words & {"ideal", "target", "standard"} else None
    if kind == "REAL":
        return None
    if words & {"heartbeat", "watchdog"}:
        return "heartbeat"
    if words & _REJECT:
        if index := re.search(r"\[(\d+)\]$|(\d+)$", tag.name):
            number = int(index[1] or index[2])
            return f"reject_reason_{number}" if 1 <= number <= 10 else None
        return None if words & _REASON else "reject_count"
    if words & _REASON and words & (_FAULT | {"stop", "alarm"}):
        return "breakdown_reason"
    if words & _MAKE:
        return "total_count"
    if words & {"status", "state"}:
        return "status"
    return "total_count" if words & _COUNT else None


def suggest(tags: list[Tag]) -> dict[str, Address]:
    """Likely matches between tag names and OEE fields, for the user to check."""
    found: dict[str, Address] = {}
    for tag in tags:
        if field := _match(tag):
            found.setdefault(field, tag.address)
    if "status" in found:
        for signal in ("running", "breakdown", "shutdown"):
            found.pop(signal, None)
    return found
