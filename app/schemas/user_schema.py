from datetime import datetime
import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import DepartmentEnum, GenderEnum, RoleEnum

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
SPECIAL_CHAR_REGEX = re.compile(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?~`]")
PASSWORD_RULE_ERROR = (
    "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
)

_DEPT_TO_FRONTEND = {
    DepartmentEnum.DEV: "developer",
    DepartmentEnum.MEDICAL: "medical team",
    DepartmentEnum.RESEARCH: "researcher",
}

_ROLE_TO_FRONTEND = {
    RoleEnum.PENDING: "pending",
    RoleEnum.STAFF: "staff",
    RoleEnum.ADMIN: "admin",
}


def validate_email_rule(value: str) -> str:
    email = value.strip()
    if len(email) > 255 or not EMAIL_REGEX.match(email):
        raise ValueError("올바른 이메일 형식이 아닙니다.")
    return email


def validate_password_rule(value: str) -> str:
    """대문자, 소문자, 숫자, 특수문자를 각 1개 이상 포함한 8자리 이상인지 검증합니다."""
    if (
        len(value) < 8
        or not re.search(r"[A-Z]", value)
        or not re.search(r"[a-z]", value)
        or not re.search(r"[0-9]", value)
        or not SPECIAL_CHAR_REGEX.search(value)
    ):
        raise ValueError(PASSWORD_RULE_ERROR)
    return value


def normalize_phone_number(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if not (9 <= len(digits) <= 11):
        raise ValueError("전화번호는 숫자 9~11자리여야 합니다. (예: 01012345678)")
    return digits


def parse_gender(value: GenderEnum | str) -> GenderEnum:
    if isinstance(value, GenderEnum):
        return value
    normalized = str(value).strip().upper()
    if normalized in ("M", "MALE"):
        return GenderEnum.M
    if normalized in ("F", "FEMALE"):
        return GenderEnum.F
    raise ValueError("성별은 'male', 'female', 'M', 'F' 중 하나여야 합니다.")


def format_gender(value: GenderEnum | str) -> str:
    if isinstance(value, GenderEnum):
        return "male" if value == GenderEnum.M else "female"
    normalized = str(value).strip().upper()
    if normalized in ("M", "MALE"):
        return "male"
    if normalized in ("F", "FEMALE"):
        return "female"
    return str(value)


def parse_department(value: DepartmentEnum | str | None) -> Optional[DepartmentEnum]:
    if value is None or value == "":
        return None
    if isinstance(value, DepartmentEnum):
        return value
    normalized = str(value).strip().lower()
    mapping = {
        "dev": DepartmentEnum.DEV,
        "developer": DepartmentEnum.DEV,
        "medical": DepartmentEnum.MEDICAL,
        "medical team": DepartmentEnum.MEDICAL,
        "research": DepartmentEnum.RESEARCH,
        "researcher": DepartmentEnum.RESEARCH,
    }
    if normalized in mapping:
        return mapping[normalized]
    raise ValueError(
        "부서는 'developer', 'medical team', 'researcher' (또는 DEV/MEDICAL/RESEARCH) 중 하나여야 합니다."
    )


def format_department(value: DepartmentEnum | str) -> str:
    if isinstance(value, DepartmentEnum):
        return _DEPT_TO_FRONTEND[value]
    parsed = parse_department(value)
    return _DEPT_TO_FRONTEND[parsed] if parsed is not None else str(value)


def parse_role(value: RoleEnum | str) -> RoleEnum:
    if isinstance(value, RoleEnum):
        return value
    normalized = str(value).strip().upper()
    try:
        return RoleEnum(normalized)
    except ValueError as exc:
        raise ValueError("권한은 'pending', 'staff', 'admin' 중 하나여야 합니다.") from exc


def format_role(value: RoleEnum | str) -> str:
    if isinstance(value, RoleEnum):
        return _ROLE_TO_FRONTEND[value]
    return str(value).strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    department: str
    gender: str
    phone_number: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("department", mode="before")
    @classmethod
    def serialize_department(cls, v: DepartmentEnum | str) -> str:
        return format_department(v)

    @field_validator("gender", mode="before")
    @classmethod
    def serialize_gender(cls, v: GenderEnum | str) -> str:
        return format_gender(v)

    @field_validator("role", mode="before")
    @classmethod
    def serialize_role(cls, v: RoleEnum | str) -> str:
        return format_role(v)


class UserSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: str

    @field_validator("role", mode="before")
    @classmethod
    def serialize_role(cls, v: RoleEnum | str) -> str:
        return format_role(v)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = Field(default="bearer")
    expires_in: int = Field(default=1800)
    user: Optional[UserSummaryResponse] = None


class MessageResponse(BaseModel):
    message: str


class UpdatePasswordRequest(BaseModel):
    current_password: str = Field(..., description="현재 비밀번호")
    new_password: str = Field(..., description="새로운 비밀번호")

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError(
                "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
            )
        if not re.search(r"[A-Z]", v):
            raise ValueError(
                "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
            )
        if not re.search(r"[a-z]", v):
            raise ValueError(
                "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
            )
        if not re.search(r"\d", v):
            raise ValueError(
                "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
            )
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            raise ValueError(
                "비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."
            )
        return v