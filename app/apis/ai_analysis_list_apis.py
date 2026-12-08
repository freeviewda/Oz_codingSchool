from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.ai_analyses_list_service import get_medical_record_analyses

router = APIRouter(
    prefix="/api/v1/medical-records",
    tags=["AI Analyses"],
)


class AnalysisListItem(BaseModel):
    id: int | None = None
    record_id: int
    prediction: str | None = None
    label: int | None = None
    probability: float | None = None
    confidence: float | None = None
    triage_level: str | None = None
    threshold: float | None = None
    model_version: str | None = None
    created_at: datetime | Any | None = None


class AnalysisListResponse(BaseModel):
    record_id: int
    total: int = Field(..., ge=0)
    items: list[AnalysisListItem] = Field(default_factory=list)


async def _get_db_session():
    """프로젝트의 DB 세션 의존성을 찾아 반환한다."""
    try:
        from app.core.db.databases import get_db as project_get_db  # type: ignore

        async for session in project_get_db():
            yield session
        return
    except Exception:
        pass

    try:
        from app.db.session import get_db as fallback_get_db  # type: ignore

        async for session in fallback_get_db():
            yield session
        return
    except Exception:
        pass

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="데이터베이스 세션 의존성(get_db)을 찾을 수 없습니다.",
    )


@router.get(
    "/{record_id}/analyses",
    response_model=AnalysisListResponse,
    status_code=status.HTTP_200_OK,
    summary="AI 예측 결과 목록 조회",
    description="진료 기록(record_id)에 저장된 AI 폐렴 예측 결과 목록을 조회합니다.",
)
async def list_medical_record_analyses(
    record_id: int = Path(..., ge=1, description="진료 기록 ID"),
    db: AsyncSession = Depends(_get_db_session),
) -> AnalysisListResponse:
    data = await get_medical_record_analyses(db=db, record_id=record_id)
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"진료 기록(id={record_id})을 찾을 수 없습니다.",
        )
    return AnalysisListResponse(**data)