from datetime import date, time
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def _whole_minute(value: time) -> time:
    if value.second or value.microsecond or value.tzinfo:
        raise ValueError("Use hours and minutes only")
    return value


ClockTime = Annotated[time, AfterValidator(_whole_minute)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
ReasonText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class OeeSettings(BaseModel):
    shutdown_reduces_oee: bool
    andon_after_min: int = Field(5, ge=0, le=480)  # a stop this long raises an alert; 0 for never


class BreakIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: Name
    start_time: ClockTime
    end_time: ClockTime


class ShiftIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: Name
    start_time: ClockTime
    end_time: ClockTime
    working_days: int = Field(ge=0, le=127)
    breaks: list[BreakIn] = Field(max_length=20)


class ScheduleIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    effective_from: date
    shifts: list[ShiftIn] = Field(min_length=1, max_length=20)


class ScheduleOut(ScheduleIn):
    id: int


class SchedulesOut(BaseModel):
    current: ScheduleOut | None
    upcoming: list[ScheduleOut]
    earliest: date  # first date new shift times can start


Category = Literal["machine", "material", "method", "manpower"]


class ReasonUpdate(BaseModel):
    text: ReasonText
    category: Category | None = None
    is_active: bool = True


class ReasonIn(ReasonUpdate):
    kind: Literal["breakdown", "reject"]
    code: int = Field(ge=1, le=32767)
    plc_id: int | None = None


class ReasonOut(ReasonIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
