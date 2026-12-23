from datetime import datetime, time
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

Address = Annotated[str, StringConstraints(
    strip_whitespace=True, max_length=254, pattern=r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")]


class MailIn(BaseModel):
    enabled: bool = False
    send_at: time = time(7)
    recipients: list[Address] = Field([], max_length=50)

    @field_validator("send_at")
    @classmethod
    def clock_time(cls, value: time) -> time:
        return value.replace(second=0, microsecond=0, tzinfo=None)

    @model_validator(mode="after")
    def complete(self):
        self.recipients = list(dict.fromkeys(self.recipients))
        if self.enabled and not self.recipients:
            raise ValueError("Add at least one email address.")
        return self


class MailOut(MailIn):
    server: str | None  # None: no mail server in backend/.env
    sender: str | None
    last_sent: datetime | None
    error: str | None  # why the last attempt failed
