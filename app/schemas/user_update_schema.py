from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.enums import DepartmentEnum
from app.schemas.user_schema import normalize_phone_number, parse_department


class UserUpdateRequest(BaseModel):
    """내 정보 수정 요청 스키마"""

    model_config = ConfigDict(extra="forbid")

    department: Optional[DepartmentEnum] = None
    phone_number: Optional[str] = None

    @field_validator("department", mode="before")
    @classmethod
    def validate_department(cls, value):
        if value is None:
            return None
        return parse_department(value)

    @field_validator("phone_number", mode="before")
    @classmethod
    def validate_phone_number(cls, value):
        if value is None:
            return None
        return normalize_phone_number(value)