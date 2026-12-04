import re
from pydantic import BaseModel, Field, field_validator


class UpdatePasswordRequest(BaseModel):
    current_password: str = Field(..., description="현재 비밀번호")
    new_password: str = Field(..., description="새로운 비밀번호")

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        # 대소문자, 숫자, 특수문자 각 1개 이상 포함, 8자리 이상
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