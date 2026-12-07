from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import GenderEnum
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient


class PatientRepository:
    @staticmethod
    async def get_by_id(db: AsyncSession, patient_id: int) -> Optional[Patient]:
        stmt = select(Patient).where(Patient.id == patient_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id_with_records(
        db: AsyncSession,
        patient_id: int,
    ) -> Optional[Patient]:
        """환자와 연관된 진료기록, X-Ray 이미지, AI 분석 결과를 함께 조회합니다."""
        stmt = (
            select(Patient)
            .where(Patient.id == patient_id)
            .options(
                selectinload(Patient.medical_records).selectinload(
                    MedicalRecord.xray_images
                ),
                selectinload(Patient.medical_records).selectinload(
                    MedicalRecord.ai_analysis_results
                ),
            )
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_list(
        db: AsyncSession,
        name: Optional[str] = None,
        gender: Optional[GenderEnum] = None,
        min_age: Optional[int] = None,
        max_age: Optional[int] = None,
    ) -> list[Patient]:
        stmt = select(Patient)

        if name:
            stmt = stmt.where(Patient.name.contains(name.strip()))
        if gender is not None:
            stmt = stmt.where(Patient.gender == gender)
        if min_age is not None:
            stmt = stmt.where(Patient.age >= min_age)
        if max_age is not None:
            stmt = stmt.where(Patient.age <= max_age)

        stmt = stmt.order_by(Patient.id.asc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create(db: AsyncSession, patient: Patient) -> Patient:
        db.add(patient)
        await db.commit()
        await db.refresh(patient)
        return patient

    @staticmethod
    async def save(db: AsyncSession, patient: Patient) -> Patient:
        await db.commit()
        await db.refresh(patient)
        return patient

    @staticmethod
    async def delete(db: AsyncSession, patient: Patient) -> None:
        await db.delete(patient)
        await db.commit()
