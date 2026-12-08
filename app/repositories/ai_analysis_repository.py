from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_analysis_result import AIAnalysisResult


class AIAnalysisRepository:
    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        analysis_id: int,
    ) -> Optional[AIAnalysisResult]:
        stmt = select(AIAnalysisResult).where(AIAnalysisResult.id == analysis_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_record_and_model(
        db: AsyncSession,
        record_id: int,
        ai_model: str,
    ) -> Optional[AIAnalysisResult]:
        """동일 진료기록·동일 모델의 기존 예측 결과(캐시)를 조회합니다 [REQ-PRED-001]."""
        stmt = (
            select(AIAnalysisResult)
            .where(
                AIAnalysisResult.record_id == record_id,
                AIAnalysisResult.ai_model == ai_model,
            )
            .order_by(AIAnalysisResult.created_at.desc(), AIAnalysisResult.id.desc())
            .limit(1)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_list_by_record_id(
        db: AsyncSession,
        record_id: int,
    ) -> list[AIAnalysisResult]:
        """특정 진료기록의 모든 AI 예측 결과 목록을 최신순으로 조회합니다 [REQ-PRED-002]."""
        stmt = (
            select(AIAnalysisResult)
            .where(AIAnalysisResult.record_id == record_id)
            .order_by(AIAnalysisResult.created_at.desc(), AIAnalysisResult.id.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create(
        db: AsyncSession,
        analysis: AIAnalysisResult,
    ) -> AIAnalysisResult:
        """AI 예측 결과를 DB에 저장하고 반환합니다."""
        try:
            db.add(analysis)
            await db.commit()
            await db.refresh(analysis)
            return analysis
        except Exception:
            await db.rollback()
            raise
