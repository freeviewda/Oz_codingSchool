
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_medical_staff
from app.models.user import User
from app.schemas.patient_schema import PatientCreateRequest, PatientResponse
from app.services.patient_service import create_patient

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.post(
    "",
    summary="환자 정보 등록 API [REQ-PTNT-001]",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient_handler(
    body: PatientCreateRequest,
    current_user: User = Depends(require_medical_staff),
    db: AsyncSession = Depends(async_get_db),
) -> PatientResponse:
    """의료진 또는 관리자가 새로운 환자를 등록합니다."""
    return await create_patient(db=db, body=body)
