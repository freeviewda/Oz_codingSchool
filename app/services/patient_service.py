
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.patient import Patient
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient_schema import PatientCreateRequest, PatientResponse


async def create_patient(
    db: AsyncSession,
    body: PatientCreateRequest,
) -> PatientResponse:
    """새로운 환자 정보를 등록합니다."""

    patient = Patient(
        name=body.name,
        age=body.age,
        gender=body.gender,
        phone=body.phone_number,
    )

    created_patient = await PatientRepository.create(db, patient)

    return PatientResponse.model_validate(created_patient)
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.patient import Patient
from app.schemas.patient_update_schema import PatientUpdateRequest


async def update_patient_info(
    db: AsyncSession, patient_id: int, body: PatientUpdateRequest
) -> Patient:
    # 1. 환자 존재 여부 확인
    patient = await db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="환자를 찾을 수 없습니다.",
        )

    # 2. 전달된 필드만 Partial Update 반영
    update_data = body.model_dump(exclude_unset=True)
    
    if "name" in update_data and update_data["name"] is not None:
        patient.name = update_data["name"]
        
    if "phone_number" in update_data and update_data["phone_number"] is not None:
        patient.phone = update_data["phone_number"]  # DB 컬럼명이 phone인 경우 매핑

    db.add(patient)
    await db.commit()
    await db.refresh(patient)

    return patient

#
