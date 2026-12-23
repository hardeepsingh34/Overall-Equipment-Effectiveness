from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends

from app.schemas.mail import MailIn, MailOut
from app.schemas.settings import (OeeSettings, ReasonIn, ReasonOut, ReasonUpdate, ScheduleIn,
                                  SchedulesOut)
from app.services.mail_service import MailService
from app.services.settings_service import SettingsService

from .dependencies import SessionDep, require_admin

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_admin)])


@router.get("/oee", response_model=OeeSettings)
def get_oee(session: SessionDep):
    return SettingsService(session).oee_settings()


@router.put("/oee", status_code=204)
def save_oee(body: OeeSettings, session: SessionDep):
    SettingsService(session).save_oee_settings(body)


@router.get("/mail", response_model=MailOut)
def get_mail(session: SessionDep):
    return MailService(session).settings()


@router.put("/mail", status_code=204)
def save_mail(body: MailIn, session: SessionDep):
    MailService(session).save(body, datetime.now(UTC))


@router.post("/mail/send", status_code=204)
def send_mail(session: SessionDep):
    """Send yesterday's report now, to check that it arrives."""
    MailService(session).send(date.today() - timedelta(days=1), datetime.now(UTC))


@router.get("/shifts", response_model=SchedulesOut)
def get_shifts(session: SessionDep):
    return SettingsService(session).schedules(date.today())


@router.put("/shifts", status_code=204)
def save_shifts(body: ScheduleIn, session: SessionDep):
    SettingsService(session).save_schedule(body, date.today())


@router.delete("/shifts/{schedule_id}", status_code=204)
def delete_shifts(schedule_id: int, session: SessionDep):
    SettingsService(session).delete_schedule(schedule_id, date.today())


@router.get("/reasons", response_model=list[ReasonOut])
def get_reasons(session: SessionDep):
    return SettingsService(session).repository.reasons()


@router.post("/reasons", response_model=ReasonOut, status_code=201)
def add_reason(body: ReasonIn, session: SessionDep):
    return SettingsService(session).add_reason(body)


@router.put("/reasons/{reason_id}", response_model=ReasonOut)
def update_reason(reason_id: int, body: ReasonUpdate, session: SessionDep):
    return SettingsService(session).update_reason(reason_id, body)


@router.delete("/reasons/{reason_id}", status_code=204)
def delete_reason(reason_id: int, session: SessionDep):
    SettingsService(session).delete_reason(reason_id)
