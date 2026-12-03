from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.databases import Base
from app.models.enums import DepartmentEnum, GenderEnum, RoleEnum

if TYPE_CHECKING:
    from app.models.xray_image import XrayImage


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(20), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    gender: Mapped[GenderEnum] = mapped_column(
        SAEnum(GenderEnum, values_callable=lambda obj: [e.value for e in obj], name="gender_enum"),
        nullable=False,
    )
    department: Mapped[DepartmentEnum] = mapped_column(
        SAEnum(DepartmentEnum, values_callable=lambda obj: [e.value for e in obj], name="department_enum"),
        nullable=False,
    )
    role: Mapped[RoleEnum] = mapped_column(
        SAEnum(RoleEnum, values_callable=lambda obj: [e.value for e in obj], name="role_enum"),
        default=RoleEnum.PENDING,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=func.now())

    xray_images: Mapped[list[XrayImage]] = relationship(
        "XrayImage",
        back_populates="uploader",
        passive_deletes=True,
    )
