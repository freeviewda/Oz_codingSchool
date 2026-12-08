from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_analysis_result import AIAnalysisResult
from app.repositories.ai_analysis_repository import AIAnalysisRepository
from app.repositories.medical_record_repository import MedicalRecordRepository


class AIAnalysisListService:
    @staticmethod
    async def get_analyses(
        db: AsyncSession,
        record_id: int,
    ) -> list[AIAnalysisResult]:
        """특정 진료기록(record_id)에 저장된 AI 폐렴 예측 결과 목록을 최신순으로 조회합니다 [REQ-PRED-002]."""
        record = await MedicalRecordRepository.get_by_id(db, record_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="진료 기록을 찾을 수 없습니다.",
            )

        return await AIAnalysisRepository.get_list_by_record_id(db, record_id)


async def get_medical_record_analyses(
    db: AsyncSession,
    record_id: int,
) -> list[AIAnalysisResult]:
    return await AIAnalysisListService.get_analyses(db=db, record_id=record_id)
