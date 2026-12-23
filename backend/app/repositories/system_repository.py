from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import Plc


class SystemRepository:
    def __init__(self, session: Session):
        self.session = session

    def ping(self) -> None:
        self.session.execute(text("SELECT 1"))

    def database_version(self) -> str:
        return self.session.scalar(text("SHOW server_version"))

    def plc_count(self) -> int:
        return self.session.scalar(select(func.count()).select_from(Plc))
