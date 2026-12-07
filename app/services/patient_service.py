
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
