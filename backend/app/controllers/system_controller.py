from fastapi import APIRouter

from app.schemas.system import SystemStatus
from app.services.backup_service import make_backup
from app.services.system_service import SystemService

from .dependencies import AdminUser, SessionDep

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health(session: SessionDep):
    SystemService(session).check_database()
    return {"status": "ok"}


@router.get("/status", response_model=SystemStatus)
def status(_: AdminUser, session: SessionDep):
    return SystemService(session).status()


@router.post("/backup", status_code=204)
def back_up(_: AdminUser):
    make_backup()
