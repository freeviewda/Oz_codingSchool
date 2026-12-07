from fastapi import APIRouter, Depends, File, Form, Path, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_medical_staff, require_staff
from app.models.user import User
from app.schemas.medical_record_schema import MedicalRecordDetailResponse
from app.services.medical_record_service import MedicalRecordService

router = APIRouter(prefix="/api/v1/medical-records", tags=["Medical Records"])


@router.post(
    "",
    summary="진료기록 등록 API [REQ-MDR-001]",
    response_model=MedicalRecordDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_medical_record_handler(
    patient_id: int = Form(..., ge=1, description="환자 고유 ID"),
    chart_number: str = Form(..., min_length=1, max_length=50, description="진료 차트 넘버"),
    symptoms: str = Form(..., min_length=1, description="진료된 증상"),
    xray_image: UploadFile = File(..., description="촬영된 흉부 X-Ray 이미지"),
    current_user: User = Depends(require_medical_staff),
    db: AsyncSession = Depends(async_get_db),
):
    return await MedicalRecordService.create_medical_record(
        db=db,
        current_user=current_user,
        patient_id=patient_id,
        chart_number=chart_number,
        symptoms=symptoms,
        xray_image=xray_image,
    )


@router.get(
    "/{record_id}",
    summary="진료기록 상세 조회 API [REQ-MDR-003]",
    response_model=MedicalRecordDetailResponse,
)
async def get_medical_record_detail_handler(
    record_id: int = Path(..., ge=1, description="진료기록 고유 ID"),
    _current_user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    return await MedicalRecordService.get_medical_record_detail(
        db=db,
        record_id=record_id,
    )
