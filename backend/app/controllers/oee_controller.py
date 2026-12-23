from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from app.schemas.oee import LiveOut
from app.services.oee_service import OeeService

from .dependencies import SessionDep, current_user

router = APIRouter(prefix="/api/oee", tags=["oee"], dependencies=[Depends(current_user)])


@router.get("/live", response_model=LiveOut)
def live(session: SessionDep):
    return OeeService(session).live(datetime.now(UTC))
