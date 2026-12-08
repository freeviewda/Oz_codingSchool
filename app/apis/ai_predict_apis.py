from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.schemas.ai_analysis_schema import AIAnalysisResponse
from app.services.ai_predict_service import AIPredictService

router = APIRouter(prefix="/api/v1/medical-records", tags=["AI Prediction"])


# ── AI 폐렴 예측 수행 ──  POST /api/v1/medical-records/1/predict
@router.post(
    "/{record_id}/predict",
    summary="AI 폐렴 예측 수행 (캐시 우선) [REQ-PRED-001]",
    response_model=AIAnalysisResponse,
)
async def predict_pneumonia_handler(
    record_id: int = Path(ge=1, description="진료기록 고유 ID"),
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    return await AIPredictService.predict(db, record_id=record_id)