from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import schema_is_current
from app.repositories.system_repository import SystemRepository
from app.schemas.system import BackupOut, SystemStatus

from .backup_service import list_backups


class SystemService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = SystemRepository(session)

    def check_database(self) -> None:
        self.repository.ping()

    def status(self) -> SystemStatus:
        return SystemStatus(database_version=self.repository.database_version(),
                            schema_current=schema_is_current(self.session),
                            plc_count=self.repository.plc_count(),
                            backup_folder=str(get_settings().backup_dir),
                            backups=[BackupOut(name=b.path.name, made_at=b.made_at, size=b.size)
                                     for b in list_backups()])
