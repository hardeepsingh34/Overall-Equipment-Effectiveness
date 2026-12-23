from fastapi import APIRouter

from app.schemas.auth import PasswordReset, UserDetails, UserIn, UserUpdate
from app.services.auth_service import AuthService

from .dependencies import AdminUser, SessionDep

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserDetails])
def list_users(_: AdminUser, session: SessionDep):
    return AuthService(session).users.all()


@router.post("", response_model=UserDetails, status_code=201)
def add_user(body: UserIn, _: AdminUser, session: SessionDep):
    return AuthService(session).create_user(body.username, body.password, body.role)


@router.put("/{user_id}", response_model=UserDetails)
def update_user(user_id: int, body: UserUpdate, admin: AdminUser, session: SessionDep):
    return AuthService(session).update_user(user_id, body.role, body.is_active, admin)


@router.post("/{user_id}/password", status_code=204)
def reset_password(user_id: int, body: PasswordReset, _: AdminUser, session: SessionDep):
    AuthService(session).reset_password(user_id, body.password)
