from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import User


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def by_username(self, username: str) -> User | None:
        return self.session.scalar(select(User).where(User.username == username))

    def all(self) -> list[User]:
        return list(self.session.scalars(select(User).order_by(User.role, User.username)))

    def admin_exists(self) -> bool:
        return self.session.scalar(
            select(exists().where(User.role == "admin", User.is_active)))

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user
