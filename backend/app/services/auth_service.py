from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotAuthenticated, NotFound, TooManyAttempts
from app.core.security import (LoginLimiter, create_token, hash_password, login_limiter,
                               read_token, verify_password)
from app.models import User
from app.repositories.user_repository import UserRepository

MIN_PASSWORD = 8


class AuthService:
    def __init__(self, session: Session, limiter: LoginLimiter = login_limiter):
        self.session = session
        self.users = UserRepository(session)
        self.limiter = limiter

    def login(self, username: str, password: str, client: str) -> tuple[User, str]:
        username = username.strip().lower()
        self._check_password(self.users.by_username(username), password, client, username,
                             "Wrong username or password.", NotAuthenticated)
        user = self.users.by_username(username)
        return user, create_token(user.id, user.token_version)

    def user_from_token(self, token: str | None) -> User:
        claims = read_token(token) if token else None
        user = self.users.get(claims[0]) if claims else None
        if user is None or not user.is_active or user.token_version != claims[1]:
            raise NotAuthenticated("Please log in.")
        return user

    def change_password(self, user: User, current: str, new: str, client: str) -> str:
        """Change the password, sign out other devices and return a new token."""
        self._check_password(user, current, client, user.username,
                             "Your current password is wrong.", AppError)
        user.password_hash = hash_password(new)
        user.token_version += 1
        self.session.commit()
        return create_token(user.id, user.token_version)

    def create_admin(self, username: str, password: str) -> User:
        return self.create_user(username, password, "admin")

    def create_user(self, username: str, password: str, role: str) -> User:
        username = username.strip().lower()
        if not username or len(password) < MIN_PASSWORD:
            raise AppError(f"Enter a username and a password of at least {MIN_PASSWORD} characters.")
        if self.users.by_username(username):
            raise Conflict(f"The user {username} already exists.")
        user = self.users.add(User(username=username, role=role,
                                   password_hash=hash_password(password)))
        self.session.commit()
        return user

    def update_user(self, user_id: int, role: str, is_active: bool, by: User) -> User:
        user = self._existing(user_id)
        if user.id == by.id and (role != "admin" or not is_active):
            raise AppError("You cannot remove your own admin access.")
        user.role, user.is_active = role, is_active
        self.session.commit()
        return user

    def reset_password(self, user_id: int, password: str) -> None:
        user = self._existing(user_id)
        user.password_hash = hash_password(password)
        user.token_version += 1  # signs the user out everywhere
        self.session.commit()

    def _existing(self, user_id: int) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("This user no longer exists.")
        return user

    def _check_password(self, user, password, client, username, message, error) -> None:
        key = (client, username)
        if self.limiter.is_blocked(key):
            raise TooManyAttempts("Too many attempts. Wait a minute and try again.")
        valid = verify_password(password, user.password_hash if user else None)
        if not valid or not user.is_active:
            self.limiter.failed(key)
            raise error(message)
        self.limiter.succeeded(key)
