from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.schemas.patient_schema import PatientResponse
from app.schemas.patient_update_schema import PatientUpdateRequest
from app.services.patient_service import update_patient_info

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.patch(
    "/{patient_id}",
    summary="환자 정보 수정 API [REQ-PTNT-004]",
    response_model=PatientResponse,
    status_code=status.HTTP_200_OK,
)
async def update_patient(
    body: PatientUpdateRequest,
    patient_id: int = Path(..., ge=1, description="수정할 환자 고유 ID"),
    current_user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    """REQ-PTNT-004: 환자 정보 부분 수정 (Partial Update)"""
    return await update_patient_info(db=db, patient_id=patient_id, body=body)
