from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient_schema import parse_optional_gender


class PatientListService:

    # [REQ-PTNT-002] 환자 목록 조회 (이름 검색 + 성별·나이 범위 필터)
    @staticmethod
    async def get_patients(
        db: AsyncSession,
        name: Optional[str] = None,
        gender: Optional[str] = None,
        min_age: Optional[int] = None,
        max_age: Optional[int] = None,
    ) -> list[Patient]:
        # 1) 성별 값 변환: "male" → GenderEnum.M / 빈 값이면 None / 잘못된 값이면 400
        try:
            gender_enum = parse_optional_gender(gender)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        # 2) 나이 범위 검사: 최소 나이가 최대 나이보다 크면 400
        if min_age is not None and max_age is not None and min_age > max_age:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="최소 나이는 최대 나이보다 클 수 없습니다.",
            )

        # 3) 공통 리포지토리로 조건에 맞는 환자 목록 조회
        return await PatientRepository.get_list(
            db,
            name=name,
            gender=gender_enum,
            min_age=min_age,
            max_age=max_age,
        )

    # [REQ-MDR-002] 환자별 진료기록 목록 조회 (최신순, 증상 100자 생략은 스키마에서 처리)
    @staticmethod
    async def get_patient_medical_records(
        db: AsyncSession,
        patient_id: int,
    ) -> list[MedicalRecord]:
        # 1) 환자 존재 확인: 없으면 404
        patient = await PatientRepository.get_by_id(db, patient_id)
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="존재하지 않는 환자입니다.",
            )

        # 2) 해당 환자의 진료기록 목록 조회 (최신순)
        return await MedicalRecordRepository.get_by_patient_id(db, patient_id)