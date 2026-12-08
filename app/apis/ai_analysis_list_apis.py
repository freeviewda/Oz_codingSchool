from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.schemas.ai_analysis_schema import AIAnalysisResponse
from app.services.ai_analyses_list_service import AIAnalysisListService

router = APIRouter(
    prefix="/api/v1/medical-records",
    tags=["AI Prediction"],
)


@router.get(
    "/{record_id}/analyses",
    response_model=list[AIAnalysisResponse],
    status_code=status.HTTP_200_OK,
    summary="AI 폐렴 예측 결과 목록 조회 [REQ-PRED-002]",
    description="특정 진료기록(record_id)에 대해 수행된 모든 AI 폐렴 예측 결과 목록을 최신순으로 조회합니다.",
)
async def list_medical_record_analyses(
    record_id: int = Path(..., ge=1, description="진료기록 고유 ID"),
    _current_user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
) -> list[AIAnalysisResponse]:
    return await AIAnalysisListService.get_analyses(db=db, record_id=record_id)
