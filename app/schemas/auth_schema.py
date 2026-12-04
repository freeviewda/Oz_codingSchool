from pydantic import BaseModel, Field, field_validator

from app.models.enums import DepartmentEnum, GenderEnum
from app.schemas.user_schema import (
    normalize_phone_number,
    parse_department,
    parse_gender,
    validate_email_rule,
    validate_password_rule,
)


class UserSignupRequest(BaseModel):
    email: str = Field(..., examples=["doctor@clinic.kr"])
    password: str = Field(..., examples=["Password1!"])
    name: str = Field(..., min_length=1, max_length=20, examples=["홍길동"])
    department: DepartmentEnum = Field(..., examples=["medical team"])
    gender: GenderEnum = Field(..., examples=["male"])
    phone_number: str = Field(..., examples=["01012345678"])

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_rule(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_rule(v)

    @field_validator("department", mode="before")
    @classmethod
    def check_department(cls, v: DepartmentEnum | str) -> DepartmentEnum:
        parsed = parse_department(v)
        if parsed is None:
            raise ValueError("부서를 선택해 주세요.")
        return parsed

    @field_validator("gender", mode="before")
    @classmethod
    def check_gender(cls, v: GenderEnum | str) -> GenderEnum:
        return parse_gender(v)

    @field_validator("phone_number")
    @classmethod
    def check_phone_number(cls, v: str) -> str:
        return normalize_phone_number(v)
