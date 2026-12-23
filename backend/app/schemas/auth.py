from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NewPassword = Annotated[str, Field(min_length=8, max_length=200)]
Role = Literal["admin", "operator"]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: NewPassword


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str


class UserDetails(UserOut):
    is_active: bool


class UserIn(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    password: NewPassword
    role: Role


class UserUpdate(BaseModel):
    role: Role
    is_active: bool


class PasswordReset(BaseModel):
    password: NewPassword
