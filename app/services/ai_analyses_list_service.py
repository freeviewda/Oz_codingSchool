from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def get_medical_record_analyses(
    db: AsyncSession,
    record_id: int,
) -> dict[str, Any] | None:
    """특정 진료 기록(record_id)에 저장된 AI 예측 결과 목록을 조회한다.

    진료 기록 자체가 존재하지 않으면 None을 반환한다.
    """
    # TODO: 프로젝트의 실제 ORM 모델명으로 import 및 컬럼명을 맞춰주세요.
    # 예시:
    # from app.models.medical_record import MedicalRecord
    # from app.models.ai_analysis import AiAnalysis
    try:
        import app.models as models  # noqa: F401
    except ImportError:
        models = None

    medical_record_model = getattr(models, "MedicalRecord", None) if models else None
    analysis_model = (
        getattr(models, "AiAnalysis", None)
        or getattr(models, "AIAnalysis", None)
        or getattr(models, "PneumoniaAnalysis", None)
        if models
        else None
    )

    # 1) 진료 기록 존재 여부 확인 (ORM 모델이 있는 경우)
    if medical_record_model is not None:
        record_stmt = select(medical_record_model).where(medical_record_model.id == record_id)
        record_result = await db.execute(record_stmt)
        record = record_result.scalar_one_or_none()
        if record is None:
            return None

    # 2) 해당 진료 기록의 AI 예측 결과 목록 조회
    items: list[dict[str, Any]] = []
    if analysis_model is not None:
        fk_col = (
            getattr(analysis_model, "medical_record_id", None)
            or getattr(analysis_model, "record_id", None)
        )
        if fk_col is not None:
            order_col = (
                getattr(analysis_model, "created_at", None)
                or getattr(analysis_model, "id", None)
            )
            stmt = select(analysis_model).where(fk_col == record_id)
            if order_col is not None:
                stmt = stmt.order_by(order_col.desc())

            result = await db.execute(stmt)
            rows = result.scalars().all()

            for row in rows:
                items.append(
                    {
                        "id": getattr(row, "id", None),
                        "record_id": record_id,
                        "prediction": getattr(row, "prediction", None),
                        "label": getattr(row, "label", None),
                        "probability": getattr(row, "probability", None),
                        "confidence": getattr(row, "confidence", None),
                        "triage_level": getattr(row, "triage_level", None),
                        "threshold": getattr(row, "threshold", None),
                        "model_version": getattr(row, "model_version", None),
                        "created_at": getattr(row, "created_at", None),
                    }
                )

    return {
        "record_id": record_id,
        "total": len(items),
        "items": items,
    }