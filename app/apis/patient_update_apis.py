from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_staff  # 프로젝트 공통 권한 의존성
from app.models.user import User
from app.schemas.patient_update_schema import PatientUpdateRequest
# 아래 임포트는 서비스 파일 경로에 맞춰 조정해 주세요
from app.services.patient_service import update_patient_info

router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.patch("/{patient_id}", status_code=status.HTTP_200_OK)
async def update_patient(
    patient_id: int,
    body: PatientUpdateRequest,
    current_user: User = Depends(require_staff),  # STAFF 또는 ADMIN 권한 필수
    db: AsyncSession = Depends(get_db),
):
    """REQ-PTNT-004: 환자 정보 부분 수정 (Partial Update)"""
    return await update_patient_info(db=db, patient_id=patient_id, body=body)
# 충돌 방지