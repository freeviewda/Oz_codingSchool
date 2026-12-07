from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.patient import Patient
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient_schema import PatientCreateRequest, PatientResponse
from app.schemas.patient_update_schema import PatientUpdateRequest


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


async def update_patient_info(
    db: AsyncSession,
    patient_id: int,
    body: PatientUpdateRequest,
) -> Patient:
    """환자 이름 또는 연락처를 부분 수정(Partial Update)합니다."""
    patient = await PatientRepository.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="환자를 찾을 수 없습니다.",
        )

    update_data = body.model_dump(exclude_unset=True)

    if "name" in update_data and update_data["name"] is not None:
        patient.name = update_data["name"]

    if "phone_number" in update_data and update_data["phone_number"] is not None:
        patient.phone = update_data["phone_number"]

    return await PatientRepository.save(db, patient)
