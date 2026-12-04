from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DepartmentEnum
from app.models.user import User


class UserRepository:
    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await db.execute(stmt)
        return result.scalar()

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email)
        result = await db.execute(stmt)
        return result.scalar()

    @staticmethod
    async def get_by_phone(db: AsyncSession, phone_number: str) -> Optional[User]:
        stmt = select(User).where(User.phone_number == phone_number)
        result = await db.execute(stmt)
        return result.scalar()

    @staticmethod
    async def get_all(
        db: AsyncSession,
        query: Optional[str] = None,
        department: Optional[DepartmentEnum] = None,
    ) -> list[User]:
        stmt = select(User)

        if query:
            stmt = stmt.where(
                or_(
                    User.name.contains(query),
                    User.email.contains(query),
                )
            )
        if department is not None:
            stmt = stmt.where(User.department == department)

        stmt = stmt.order_by(User.id.asc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create(db: AsyncSession, user: User) -> User:
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def save(db: AsyncSession, user: User) -> User:
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def delete(db: AsyncSession, user: User) -> None:
        await db.delete(user)
        await db.commit()
