from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.models import Role, User


class UserRepository:

    @staticmethod
    def get_by_email(
        db: Session,
        email: str,
    ) -> User | None:

        statement = (
            select(User)
            .options(
                joinedload(User.role)
                .selectinload(Role.permissions)
            )
            .where(User.email == email.strip().lower())
        )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def get_by_id(
        db: Session,
        user_id: int,
    ) -> User | None:

        statement = (
            select(User)
            .options(
                joinedload(User.role)
                .selectinload(Role.permissions)
            )
            .where(User.id == user_id)
        )

        return db.scalars(statement).one_or_none()