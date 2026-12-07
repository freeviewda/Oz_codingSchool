from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.patient_schema import normalize_phone_number, validate_patient_name


class PatientUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=30, description="환자 이름")
    phone_number: Optional[str] = Field(None, description="연락처 (숫자만 9~11자리)")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_patient_name(v)

    @field_validator("phone_number")
    @classmethod
    def validate_and_normalize_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_phone_number(v)

    def model_post_init(self, __context) -> None:
        # name과 phone_number 중 최소 1개 이상은 전달되어야 함 (Partial Update 검증)
        if self.name is None and self.phone_number is None:
            raise ValueError("수정할 항목(이름 또는 연락처)을 최소 1개 이상 입력해주세요.")
