from datetime import datetime

from pydantic import BaseModel


class BackupOut(BaseModel):
    name: str
    made_at: datetime
    size: int


class SystemStatus(BaseModel):
    database_version: str
    schema_current: bool
    plc_count: int
    backup_folder: str
    backups: list[BackupOut]
