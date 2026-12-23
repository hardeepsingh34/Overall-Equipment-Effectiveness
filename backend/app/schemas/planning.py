from datetime import date, time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class PartIn(BaseModel):
    number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    ideal_cycle_sec: float = Field(gt=0, le=86400, allow_inf_nan=False)
    plc_id: int | None = None  # None: any line can make it
    is_active: bool = True


class PartOut(PartIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class PlanRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    plc_id: int
    shift_start: time
    quantity: int = Field(ge=1, le=10_000_000)
    part_id: int | None = None


class PlanShift(BaseModel):
    name: str
    start: time
    end: time


class PlanOut(BaseModel):
    day: date
    shifts: list[PlanShift]
    rows: list[PlanRow]


class PlanIn(BaseModel):
    rows: list[PlanRow] = Field(max_length=2000)


class PartChange(BaseModel):
    part_id: int | None
