from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.models.medical_record import MedicalRecord

SYMPTOMS_PREVIEW_MAX_LENGTH = 100


def truncate_symptoms(
    value: str,
    max_length: int = SYMPTOMS_PREVIEW_MAX_LENGTH,
) -> str:
    """증상 문자열이 max_length자를 초과하면 '...'으로 생략합니다."""
    if len(value) > max_length:
        return f"{value[:max_length]}..."
    return value


class MedicalRecordListItemResponse(BaseModel):
    """환자별 진료기록 목록 조회 응답 스키마 [REQ-MDR-002] (증상 100자 초과 시 생략)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    chart_number: str
    symptoms: str
    created_at: datetime

    @field_validator("symptoms", mode="before")
    @classmethod
    def format_symptoms_preview(cls, v: str) -> str:
        return truncate_symptoms(str(v))


class MedicalRecordDetailResponse(BaseModel):
    """진료기록 등록·상세 조회 응답 스키마 [REQ-MDR-001 / REQ-MDR-003]."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    chart_number: str
    symptoms: str
    xray_image_url: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @model_validator(mode="before")
    @classmethod
    def extract_xray_image_url(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return data

        if isinstance(data, MedicalRecord):
            # selectinload로 미리 로드된 경우에만 접근하여 비동기 lazy-load 예외 방지
            xray_images = data.__dict__.get("xray_images") or []
            xray_url = xray_images[-1].image_url if xray_images else None
            return {
                "id": data.id,
                "patient_id": data.patient_id,
                "chart_number": data.chart_number,
                "symptoms": data.symptoms,
                "xray_image_url": xray_url,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }

        return data

    @classmethod
    def from_orm_record(cls, record: MedicalRecord) -> "MedicalRecordDetailResponse":
        return cls.model_validate(record)


__all__ = [
    "SYMPTOMS_PREVIEW_MAX_LENGTH",
    "MedicalRecordDetailResponse",
    "MedicalRecordListItemResponse",
    "truncate_symptoms",
]
