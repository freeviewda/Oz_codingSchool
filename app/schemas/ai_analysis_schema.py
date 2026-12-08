from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator


def to_confidence_percent(score: float | Decimal) -> Decimal:
    """0.0~1.0 범위의 모델 신뢰도를 DB Numeric(5, 2)용 백분율(0.00~100.00) Decimal로 변환합니다."""
    clamped = max(0.0, min(1.0, float(score)))
    return Decimal(f"{clamped * 100:.2f}")


class AIAnalysisResponse(BaseModel):
    """AI 폐렴 예측 수행 및 결과 목록 조회 공통 응답 스키마 [REQ-PRED-001 / REQ-PRED-002]."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: int
    is_pneumonia: bool
    confidence: float
    heatmap_url: str
    ai_model: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("confidence", mode="before")
    @classmethod
    def serialize_confidence(cls, v: Decimal | float | int | str) -> float:
        return round(float(v), 2)


__all__ = [
    "AIAnalysisResponse",
    "to_confidence_percent",
]
