from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Plc, TagMapping
from app.plc.fields import count_only


class PlcRepository:
    def __init__(self, session: Session):
        self.session = session

    def all(self) -> list[Plc]:
        return list(self.session.scalars(select(Plc).order_by(Plc.display_order, Plc.id)))

    def get(self, plc_id: int) -> Plc | None:
        return self.session.get(Plc, plc_id)

    def add(self, plc: Plc) -> None:
        self.session.add(plc)

    def delete(self, plc: Plc) -> None:
        self.session.delete(plc)

    def mappings(self, plc_id: int) -> list[TagMapping]:
        return list(self.session.scalars(
            select(TagMapping).where(TagMapping.plc_id == plc_id).order_by(TagMapping.id)))

    def mapped_ids(self) -> set[int]:
        return set(self.session.scalars(select(TagMapping.plc_id).distinct()))

    def count_only_ids(self) -> set[int]:
        """Mapped PLCs that send no status."""
        fields: dict[int, set[str]] = {}
        for plc_id, field in self.session.execute(select(TagMapping.plc_id, TagMapping.field)):
            fields.setdefault(plc_id, set()).add(field)
        return {plc_id for plc_id, names in fields.items() if count_only(names)}

    def replace_mappings(self, plc_id: int, rows: list[TagMapping]) -> None:
        self.session.execute(delete(TagMapping).where(TagMapping.plc_id == plc_id))
        self.session.add_all(rows)
