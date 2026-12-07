from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.medical_record import MedicalRecord
from app.models.xray_image import XrayImage


class MedicalRecordRepository:
    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        record_id: int,
    ) -> Optional[MedicalRecord]:
        return await MedicalRecordRepository.get_by_id_with_xrays(db, record_id)

    @staticmethod
    async def get_by_id_with_xrays(
        db: AsyncSession,
        record_id: int,
    ) -> Optional[MedicalRecord]:
        """진료기록과 연결된 X-Ray 이미지를 함께 조회합니다."""
        stmt = (
            select(MedicalRecord)
            .where(MedicalRecord.id == record_id)
            .options(selectinload(MedicalRecord.xray_images))
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_chart_number(
        db: AsyncSession,
        chart_number: str,
    ) -> Optional[MedicalRecord]:
        stmt = select(MedicalRecord).where(MedicalRecord.chart_number == chart_number)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_patient_id(
        db: AsyncSession,
        patient_id: int,
    ) -> list[MedicalRecord]:
        """특정 환자의 진료기록 목록을 최신순으로 조회합니다."""
        stmt = (
            select(MedicalRecord)
            .where(MedicalRecord.patient_id == patient_id)
            .order_by(MedicalRecord.created_at.desc(), MedicalRecord.id.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_with_xray(
        db: AsyncSession,
        record: MedicalRecord,
        xray_image: XrayImage,
    ) -> MedicalRecord:
        """진료기록과 X-Ray 이미지 메타데이터를 단일 트랜잭션으로 저장합니다."""
        try:
            db.add(record)
            await db.flush()

            xray_image.record_id = record.id
            db.add(xray_image)

            await db.commit()
        except Exception:
            await db.rollback()
            raise

        created = await MedicalRecordRepository.get_by_id_with_xrays(db, record.id)
        assert created is not None
        return created
