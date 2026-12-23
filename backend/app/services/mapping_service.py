"""Links OEE fields to PLC addresses: by hand, or picked up automatically."""

import math

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import TagMapping
from app.plc import oee_db
from app.plc.address import Address
from app.plc.client import AddressError, PlcReader, connect
from app.plc.fields import FIELDS, check_fields
from app.plc.tia_import import read_block, suggest
from app.repositories.plc_repository import PlcRepository
from app.schemas.plc import (AddressValue, BlockCell, BlockFound, BlockView, FieldOut, ImportResult, MappingOut,
                             MappingRow, RowValue)

from .plc_service import PlcService, endpoint

MAX_SEARCH = 2000
VIEW_BYTES = 200


def parse_row(row: MappingRow) -> Address:
    field = FIELDS.get(row.field)
    if field is None:
        raise ValueError(f"Unknown field '{row.field}'.")
    if row.data_type not in field.types:
        raise ValueError(f"{field.label} cannot be a {row.data_type}.")
    return Address.parse(row.address, row.data_type)


def to_rows(addresses: dict[str, Address]) -> list[MappingRow]:
    return [MappingRow(field=name, address=str(addresses[name]), data_type=addresses[name].data_type)
            for name in FIELDS if name in addresses]


def standard_rows(db_number: int) -> list[MappingRow]:
    return to_rows({name: Address(db_number, offset, kind)
                    for name, (offset, kind) in oee_db.FIELDS.items() if name in FIELDS})


class MappingService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = PlcRepository(session)

    def _endpoint(self, plc_id: int):
        target = endpoint(PlcService(self.session).get(plc_id))
        self.session.rollback()  # do not hold a database connection while waiting for the PLC
        return target

    def get(self, plc_id: int) -> MappingOut:
        PlcService(self.session).get(plc_id)
        rows = [MappingRow(field=m.field, data_type=m.data_type, scale=m.scale,
                           address=str(Address(m.db_number, m.byte_offset, m.data_type, m.bit_offset)))
                for m in self.repository.mappings(plc_id)]
        return MappingOut(fields=[FieldOut.model_validate(f) for f in FIELDS.values()], rows=rows)

    def save(self, plc_id: int, rows: list[MappingRow]) -> None:
        PlcService(self.session).get(plc_id)
        names = [r.field for r in rows]
        if len(set(names)) != len(names):
            raise AppError("Each field can only be used once.")
        mappings = []
        for row in rows:
            try:
                a = parse_row(row)
            except ValueError as err:
                label = FIELDS[row.field].label if row.field in FIELDS else row.field
                raise AppError(f"{label}: {err}") from None
            mappings.append(TagMapping(plc_id=plc_id, field=row.field, db_number=a.db_number,
                                       byte_offset=a.byte_offset, bit_offset=a.bit_offset,
                                       data_type=a.data_type, scale=row.scale))
        try:
            check_fields(set(names))
        except ValueError as err:
            raise AppError(str(err)) from None
        self.repository.replace_mappings(plc_id, mappings)
        self.session.commit()

    def read(self, plc_id: int, rows: list[MappingRow]) -> list[RowValue]:
        """Current value of each row. A wrong address only affects its own row."""
        with connect(self._endpoint(plc_id)) as reader:
            return [self._read_row(reader, row) for row in rows]

    def read_address(self, plc_id: int, text: str, data_type: str) -> AddressValue:
        """Current value of any address, for components on the LED screens."""
        try:
            address = Address.parse(text, data_type)
        except ValueError as err:
            return AddressValue(error=str(err))
        with connect(self._endpoint(plc_id)) as reader:
            try:
                value = address.decode(reader.read(address.db_number, address.byte_offset, address.size))
            except AddressError as err:
                return AddressValue(error=str(err))
        if isinstance(value, float) and not math.isfinite(value):
            return AddressValue(error="This is not a valid REAL number.")
        return AddressValue(value=value)

    @staticmethod
    def _read_row(reader: PlcReader, row: MappingRow) -> RowValue:
        try:
            address = parse_row(row)
            value = address.decode(reader.read(address.db_number, address.byte_offset, address.size))
        except (ValueError, AddressError) as err:
            return RowValue(field=row.field, error=str(err))
        if isinstance(value, float) and not math.isfinite(value):
            return RowValue(field=row.field, error="This is not a valid REAL number.")
        if row.scale != 1 and not isinstance(value, bool):
            value = value * row.scale
        return RowValue(field=row.field, value=value)

    def search(self, plc_id: int, first: int, last: int) -> list[BlockFound]:
        """Blocks that can be read, with a full mapping for the standard OEE block."""
        if last < first or last - first >= MAX_SEARCH:
            raise AppError(f"Search up to {MAX_SEARCH} block numbers at a time.")
        found = []
        with connect(self._endpoint(plc_id)) as reader:
            for number in range(first, last + 1):
                if reader.readable(number):
                    size = reader.block_size(number)
                    standard = size >= oee_db.SIZE and self._is_standard(reader, number)
                    found.append(BlockFound(db_number=number, size=size,
                                            rows=standard_rows(number) if standard else []))
        return found

    @staticmethod
    def _is_standard(reader: PlcReader, number: int) -> bool:
        try:
            oee_db.OeeData.from_bytes(reader.read(number, 0, oee_db.SIZE))
            return True
        except ValueError:
            return False

    def import_source(self, plc_id: int, db_number: int, source: str) -> ImportResult:
        PlcService(self.session).get(plc_id)
        try:
            tags = read_block(source, db_number)
        except ValueError as err:
            raise AppError(str(err)) from None
        return ImportResult(
            tag_count=len(tags), rows=to_rows(suggest(tags)),
            tags=[{"name": t.name, "address": str(t.address), "data_type": t.address.data_type}
                  for t in tags])

    def view_block(self, plc_id: int, db_number: int, start: int) -> BlockView:
        """Raw contents of part of a block, read as each common type."""
        start -= start % 2
        with connect(self._endpoint(plc_id)) as reader:
            if not reader.readable(db_number):
                raise AppError(f"DB{db_number} cannot be read. It does not exist, or has optimized "
                               "block access switched on.")
            size = reader.block_size(db_number)
            raw = reader.read(db_number, start, min(VIEW_BYTES, size - start)) if start < size else b""

        def value(index: int, kind: str):
            address = Address(db_number, start + index, kind)
            part = raw[index:index + address.size]
            result = address.decode(part) if len(part) == address.size else None
            return None if isinstance(result, float) and not math.isfinite(result) else result

        return BlockView(size=size, cells=[
            BlockCell(offset=start + i, int_value=value(i, "INT"), dint_value=value(i, "DINT"),
                      real_value=value(i, "REAL"),
                      bits=[bool(byte >> bit & 1) for byte in raw[i:i + 2] for bit in range(8)])
            for i in range(0, len(raw), 2)])
