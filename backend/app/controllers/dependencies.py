"""Shared pieces the controllers ask FastAPI for."""

from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import NotAllowed
from app.core.security import COOKIE_NAME
from app.models import User
from app.services.auth_service import AuthService

SessionDep = Annotated[Session, Depends(get_session)]


def current_user(session: SessionDep,
                 token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None) -> User:
    return AuthService(session).user_from_token(token)


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise NotAllowed("Only an admin can do this.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
