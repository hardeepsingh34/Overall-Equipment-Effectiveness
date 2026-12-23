from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Plc, TagMapping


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

    def replace_mappings(self, plc_id: int, rows: list[TagMapping]) -> None:
        self.session.execute(delete(TagMapping).where(TagMapping.plc_id == plc_id))
        self.session.add_all(rows)
