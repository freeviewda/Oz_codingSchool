from datetime import datetime
from typing import Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.models.enums import GenderEnum
from app.schemas.user_schema import (
    format_gender,
    normalize_phone_number,
    parse_gender,
)


def parse_optional_gender(value: GenderEnum | str | None) -> Optional[GenderEnum]:
    """성별 필터 입력값을 GenderEnum으로 변환합니다. 빈 값/None이면 None을 반환합니다."""
    if value is None or str(value).strip() == "":
        return None
    return parse_gender(value)


def validate_patient_name(value: str) -> str:
    """환자 이름(공백 제거 후 1~30자)을 검증합니다."""
    name = value.strip()
    if not (1 <= len(name) <= 30):
        raise ValueError("환자 이름은 1자 이상 30자 이하여야 합니다.")
    return name


def validate_patient_age(value: int) -> int:
    """환자 나이(0~150세)를 검증합니다."""
    if not (0 <= value <= 150):
        raise ValueError("환자 나이는 0세 이상 150세 이하여야 합니다.")
    return value


class PatientCreateRequest(BaseModel):
    """환자 등록 요청 스키마."""

    name: str = Field(..., description="환자 이름")
    age: int = Field(..., description="환자 나이")
    gender: GenderEnum = Field(..., description="성별 (M/F)")
    phone_number: str = Field(..., description="전화번호")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return validate_patient_name(value)

    @field_validator("age")
    @classmethod
    def validate_age(cls, value: int) -> int:
        return validate_patient_age(value)

    @field_validator("gender", mode="before")
    @classmethod
    def validate_gender(cls, value):
        return parse_gender(value)

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone_number(value)



class PatientResponse(BaseModel):
    """환자 조회·등록·수정 공통 응답 스키마 (DB `phone` → API `phone_number` 매핑)."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str
    age: int
    gender: Optional[str] = None
    phone_number: str = Field(
        ...,
        validation_alias=AliasChoices("phone", "phone_number"),
    )
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("gender", mode="before")
    @classmethod
    def serialize_gender(cls, v: GenderEnum | str | None) -> Optional[str]:
        if v is None:
            return None
        return format_gender(v)


__all__ = [
    "PatientCreateRequest",
    "PatientResponse",
    "format_gender",
    "normalize_phone_number",
    "parse_gender",
    "parse_optional_gender",
    "validate_patient_age",
    "validate_patient_name",
]
