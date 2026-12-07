from typing import Optional

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_staff
from app.models.user import User
from app.schemas.medical_record_schema import MedicalRecordListItemResponse
from app.schemas.patient_schema import PatientResponse
from app.services.patient_list_service import PatientListService

# /api/v1/patients 로 시작하는 환자 관련 API (Swagger에서 "Patients" 묶음으로 표시)
router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


# ── 1. 환자 목록 조회 ──  GET /api/v1/patients?name=김&gender=male&min_age=20&max_age=60
@router.get(
    "",
    summary="환자 목록 조회 (검색·필터) [REQ-PTNT-002]",
    response_model=list[PatientResponse],
)
async def get_patients_handler(
    name: Optional[str] = Query(default=None, description="환자 이름 검색어 (부분 일치)"),
    gender: Optional[str] = Query(default=None, description="성별 필터 (male / female)"),
    min_age: Optional[int] = Query(default=None, ge=0, description="최소 나이 (이상)"),
    max_age: Optional[int] = Query(default=None, ge=0, description="최대 나이 (이하)"),
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    return await PatientListService.get_patients(
        db,
        name=name,
        gender=gender,
        min_age=min_age,
        max_age=max_age,
    )


# ── 2. 환자별 진료기록 목록 조회 ──  GET /api/v1/patients/1/medical-records
@router.get(
    "/{patient_id}/medical-records",
    summary="환자별 진료기록 목록 조회 [REQ-MDR-002]",
    response_model=list[MedicalRecordListItemResponse],
)
async def get_patient_medical_records_handler(
    patient_id: int = Path(ge=1, description="환자 고유 ID"),
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(async_get_db),
):
    return await PatientListService.get_patient_medical_records(db, patient_id=patient_id)