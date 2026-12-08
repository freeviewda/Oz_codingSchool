from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.file_storage import delete_media_file, save_xray_image
from app.models.medical_record import MedicalRecord
from app.models.user import User
from app.models.xray_image import XrayImage
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.repositories.patient_repository import PatientRepository
from app.schemas.medical_record_schema import MedicalRecordDetailResponse


class MedicalRecordService:
    @staticmethod
    async def create_medical_record(
        db: AsyncSession,
        current_user: User,
        patient_id: int,
        chart_number: str,
        symptoms: str,
        xray_image: UploadFile,
    ) -> MedicalRecordDetailResponse:
        """진료기록과 X-Ray 이미지를 등록합니다. DB 저장 실패 시 업로드된 파일을 롤백 삭제합니다."""
        cleaned_chart = chart_number.strip()
        cleaned_symptoms = symptoms.strip()

        if not (1 <= len(cleaned_chart) <= 50):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="차트 번호는 1자 이상 50자 이하여야 합니다.",
            )
        if not cleaned_symptoms:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="증상 내용을 입력해주세요.",
            )

        patient = await PatientRepository.get_by_id(db, patient_id)
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="환자를 찾을 수 없습니다.",
            )

        existing = await MedicalRecordRepository.get_by_chart_number(db, cleaned_chart)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 존재하는 차트 번호입니다.",
            )

        image_url = await save_xray_image(xray_image)

        record = MedicalRecord(
            patient_id=patient_id,
            chart_number=cleaned_chart,
            symptoms=cleaned_symptoms,
        )
        xray_entity = XrayImage(
            uploader_id=current_user.id,
            image_url=image_url,
            shooting_datetime=datetime.now(timezone.utc),
        )

        try:
            created = await MedicalRecordRepository.create_with_xray(
                db=db,
                record=record,
                xray_image=xray_entity,
            )
        except IntegrityError as exc:
            delete_media_file(image_url)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 존재하는 차트 번호입니다.",
            ) from exc
        except Exception:
            delete_media_file(image_url)
            raise

        return MedicalRecordDetailResponse.from_orm_record(created)

    @staticmethod
    async def get_medical_record_detail(
        db: AsyncSession,
        record_id: int,
    ) -> MedicalRecordDetailResponse:
        """진료기록 상세 정보(전체 증상 + X-Ray 이미지 URL)를 조회합니다."""
        record = await MedicalRecordRepository.get_by_id_with_xrays(db, record_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="진료 기록을 찾을 수 없습니다.",
            )
        return MedicalRecordDetailResponse.from_orm_record(record)

    @staticmethod
    async def delete_patient(
        db: AsyncSession,
        patient_id: int,
    ) -> None:
        """환자 및 연관된 진료기록·X-Ray 이미지(DB + 로컬 파일)·AI 분석 결과를 영구 삭제합니다."""
        patient = await PatientRepository.get_by_id_with_records(db, patient_id)
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="환자를 찾을 수 없습니다.",
            )

        xray_urls = [
            xray.image_url
            for record in patient.medical_records
            for xray in record.xray_images
        ]

        heatmap_urls = [
            result.heatmap_url
            for record in patient.medical_records
            for result in record.ai_analysis_results
        ]

        await PatientRepository.delete(db, patient)

        for url in xray_urls + heatmap_urls:
            delete_media_file(url)