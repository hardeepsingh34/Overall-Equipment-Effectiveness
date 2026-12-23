from ipaddress import IPv4Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Port = Annotated[int, Field(ge=1, le=65535)]
Source = Literal["plc", "operator"]
Protocol = Literal["s7", "modbus"]
DbNumber = Annotated[int, Field(ge=1, le=65535)]


class PlcIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    ip_address: IPv4Address
    port: Port = 102
    protocol: Protocol = "s7"
    rack: int = Field(0, ge=0, le=7)
    slot: int = Field(1, ge=0, le=31)
    unit_id: int = Field(1, ge=0, le=255)
    low_word_first: bool = False
    enabled: bool = True
    display_order: int = Field(0, ge=0, le=1000)
    ideal_cycle_sec: float | None = Field(None, gt=0, le=86400)
    stop_after_sec: int = Field(60, ge=5, le=3600)
    breakdown_reason_source: Source = "plc"
    reject_reason_source: Source = "plc"


class PlcOut(PlcIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mapped: bool = False


class ScanRequest(BaseModel):
    network: str = Field(max_length=40)
    port: Port = 102
    protocol: Protocol = "s7"


class ScanResult(BaseModel):
    ip: str
    is_plc: bool
    model: str | None
    added_as: str | None


class ConnectionResult(BaseModel):
    model: str | None


class MappingRow(BaseModel):
    field: str = Field(max_length=40)
    address: str = Field(max_length=40)
    data_type: str = Field(max_length=10)
    scale: float = Field(1, gt=0, le=1_000_000, allow_inf_nan=False)


class FieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    label: str
    types: list[str]
    hint: str


class MappingOut(BaseModel):
    fields: list[FieldOut]
    rows: list[MappingRow]


class RowValue(BaseModel):
    field: str
    value: bool | int | float | None = None
    error: str | None = None


class AddressIn(BaseModel):
    address: str = Field(max_length=40)
    data_type: str = Field(max_length=10)


class AddressValue(BaseModel):
    value: bool | int | float | None = None
    error: str | None = None


class SearchRequest(BaseModel):
    first: DbNumber = 1
    last: DbNumber = 200


class BlockFound(BaseModel):
    db_number: int
    size: int
    rows: list[MappingRow]  # filled in when this is the standard OEE block


class ImportRequest(BaseModel):
    db_number: DbNumber
    source: str = Field(max_length=1_000_000)


class ImportResult(BaseModel):
    tag_count: int
    rows: list[MappingRow]
    tags: list[dict[str, str]]


class BlockCell(BaseModel):
    offset: int
    bits: list[bool]
    int_value: int | None
    dint_value: int | None
    real_value: float | None


class BlockView(BaseModel):
    size: int
    cells: list[BlockCell]
