from datetime import UTC, datetime

from fastapi import APIRouter

from app.schemas.operator import (BreakdownReason, OperatorMachine, OperatorShift, RejectIn,
                                  ShiftChoice)
from app.services.operator_service import OperatorService

from .dependencies import CurrentUser, SessionDep

router = APIRouter(prefix="/api/operator", tags=["operator"])


@router.get("/machines", response_model=list[OperatorMachine])
def machines(_: CurrentUser, session: SessionDep):
    return OperatorService(session).machines(datetime.now(UTC))


@router.get("/machines/{plc_id}", response_model=OperatorShift)
def machine_shift(plc_id: int, _: CurrentUser, session: SessionDep, shift: ShiftChoice = "current"):
    return OperatorService(session).shift(plc_id, shift, datetime.now(UTC))


@router.put("/breakdowns/{breakdown_id}", status_code=204)
def set_reason(breakdown_id: int, body: BreakdownReason, user: CurrentUser, session: SessionDep):
    OperatorService(session).set_breakdown_reason(breakdown_id, body.reason_id, user, datetime.now(UTC))


@router.post("/machines/{plc_id}/rejects", status_code=204)
def add_reject(plc_id: int, body: RejectIn, user: CurrentUser, session: SessionDep):
    OperatorService(session).add_reject(plc_id, body, user, datetime.now(UTC))


@router.delete("/rejects/{entry_id}", status_code=204)
def delete_reject(entry_id: int, _: CurrentUser, session: SessionDep):
    OperatorService(session).delete_reject(entry_id, datetime.now(UTC))
