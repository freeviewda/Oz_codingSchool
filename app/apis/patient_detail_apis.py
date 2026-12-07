from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient_schema import PatientResponse

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


# REQ-PTNT-003 환자 정보 상세 조회
@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="환자 정보 상세 조회",
)
async def get_patient_detail(
    patient_id: int = Path(..., ge=1, description="조회할 환자 ID (1 이상)"),
    _: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    patient = await PatientRepository.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="환자를 찾을 수 없습니다.",
        )
    return patient
