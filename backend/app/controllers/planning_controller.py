from datetime import date

from fastapi import APIRouter, Depends

from app.schemas.planning import PartIn, PartOut, PlanIn, PlanOut
from app.services.planning_service import PlanningService

from .dependencies import SessionDep, require_admin

router = APIRouter(prefix="/api/planning", tags=["planning"], dependencies=[Depends(require_admin)])


@router.get("/parts", response_model=list[PartOut])
def get_parts(session: SessionDep):
    return PlanningService(session).repository.parts()


@router.post("/parts", response_model=PartOut, status_code=201)
def add_part(body: PartIn, session: SessionDep):
    return PlanningService(session).save_part(body)


@router.put("/parts/{part_id}", response_model=PartOut)
def update_part(part_id: int, body: PartIn, session: SessionDep):
    return PlanningService(session).save_part(body, part_id)


@router.delete("/parts/{part_id}", status_code=204)
def delete_part(part_id: int, session: SessionDep):
    PlanningService(session).delete_part(part_id)


@router.get("/plan/{day}", response_model=PlanOut)
def get_plan(day: date, session: SessionDep):
    return PlanningService(session).plan(day)


@router.get("/plan/{day}/last", response_model=PlanOut)
def last_plan(day: date, session: SessionDep):
    """The newest plan before a day, to copy from."""
    return PlanningService(session).last_plan(day)


@router.put("/plan/{day}", status_code=204)
def save_plan(day: date, body: PlanIn, session: SessionDep):
    PlanningService(session).save_plan(day, body)
