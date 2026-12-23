"""The OEE fields that can be linked to PLC addresses."""

from dataclasses import dataclass

from .oee_db import REJECT_REASONS

WHOLE = ("INT", "DINT", "WORD", "DWORD", "BYTE")
BIT = ("BOOL",)


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    types: tuple[str, ...]
    hint: str = ""


_ALL = [
    Field("status", "Status code", WHOLE, "1 running, 2 idle, 3 breakdown, 4 shutdown. Leave empty for a line that only sends a count"),
    Field("running", "Running signal", BIT, "Use these signals if there is no status code"),
    Field("breakdown", "Breakdown signal", BIT),
    Field("shutdown", "Shutdown signal", BIT),
    Field("breakdown_reason", "Breakdown reason code", WHOLE),
    Field("total_count", "Total count", WHOLE, "All parts, good and rejected"),
    Field("reject_count", "Reject count", WHOLE),
    *[Field(f"reject_reason_{n}", f"Rejects for reason {n}", WHOLE)
      for n in range(1, REJECT_REASONS + 1)],
    Field("heartbeat", "Heartbeat", WHOLE + BIT, "Changes every second while the PLC runs"),
    Field("ideal_cycle_sec", "Ideal cycle time (seconds)", ("REAL", *WHOLE),
          "Use scale 0.001 if the PLC holds milliseconds"),
]
FIELDS = {f.name: f for f in _ALL}
SIGNALS = {"running", "breakdown", "shutdown"}


def count_only(names) -> bool:
    """A line without a status. It counts as running while parts arrive."""
    return not {"status", "running"} & set(names)


def check_fields(names: set[str]) -> None:
    """Raise ValueError if the chosen fields cannot give an OEE."""
    if not names:
        return  # an empty mapping is allowed: the PLC is not set up yet
    if "status" in names and names & SIGNALS:
        raise ValueError("Use either the status code or the separate signals, not both.")
    if names & SIGNALS and "running" not in names:
        raise ValueError("Add an address for the running signal too.")
    if "total_count" not in names:
        raise ValueError("Add an address for the total count.")
