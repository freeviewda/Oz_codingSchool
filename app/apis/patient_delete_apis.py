from fastapi import APIRouter, Depends, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.services.medical_record_service import MedicalRecordService

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.delete(
    "/{patient_id}",
    summary="환자 정보 영구 삭제 API [REQ-PTNT-005]",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_patient_handler(
    patient_id: int = Path(..., ge=1, description="삭제할 환자 고유 ID"),
    _current_user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    await MedicalRecordService.delete_patient(db=db, patient_id=patient_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
