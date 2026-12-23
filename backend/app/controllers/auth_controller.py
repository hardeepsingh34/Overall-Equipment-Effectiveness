from fastapi import APIRouter, Request, Response

from app.core.config import get_settings
from app.core.security import COOKIE_NAME
from app.schemas.auth import LoginRequest, PasswordChange, UserOut
from app.services.auth_service import AuthService

from .dependencies import CurrentUser, SessionDep

router = APIRouter(prefix="/api/auth", tags=["auth"])


def set_session_cookie(response: Response, token: str) -> None:
    # Scripts cannot read it, and other websites cannot make the browser send it.
    response.set_cookie(COOKIE_NAME, token, max_age=get_settings().session_hours * 3600,
                        httponly=True, samesite="strict")


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, request: Request, response: Response, session: SessionDep):
    user, token = AuthService(session).login(body.username, body.password, request.client.host)
    set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="strict")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post("/password", status_code=204)
def change_password(body: PasswordChange, user: CurrentUser, request: Request, response: Response,
                    session: SessionDep):
    token = AuthService(session).change_password(user, body.current_password, body.new_password,
                                                 request.client.host)
    set_session_cookie(response, token)
