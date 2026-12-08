import asyncio

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.file_storage import resolve_media_path
from app.core.heatmap_storage import delete_heatmap, save_heatmap_from_data_url
from app.models.ai_analysis_result import AIAnalysisResult
from app.repositories.ai_analysis_repository import AIAnalysisRepository
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.schemas.ai_analysis_schema import to_confidence_percent
from worker.model import MODEL_VERSION, get_predictor


class AIPredictService:

    # [REQ-PRED-001] AI 폐렴 예측 수행 (캐시 우선)
    @staticmethod
    async def predict(db: AsyncSession, record_id: int) -> AIAnalysisResult:
        # 1) 진료기록 + 연결된 X-Ray 조회: 없으면 404
        record = await MedicalRecordRepository.get_by_id_with_xrays(db, record_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="진료 기록을 찾을 수 없습니다.",
            )

        # 2) 캐시 확인: 같은 진료기록 + 같은 모델의 결과가 있으면 추론 없이 바로 반환
        cached = await AIAnalysisRepository.get_by_record_and_model(db, record_id, MODEL_VERSION)
        if cached is not None:
            return cached

        # 3) X-Ray 이미지 파일 찾기 (가장 최근에 등록된 이미지 사용)
        xray = max(record.xray_images, key=lambda x: x.id, default=None)
        xray_path = resolve_media_path(xray.image_url) if xray is not None else None
        if xray_path is None or not xray_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="해당 진료 기록에 등록된 X-Ray 이미지를 찾을 수 없습니다.",
            )

        # 4) AI 추론: CPU를 오래 쓰는 작업이라 별도 스레드에서 실행 (서버가 멈추지 않도록)
        predictor = get_predictor()  # lifespan에서 이미 메모리에 올려 둔 모델을 재사용
        try:
            result = await asyncio.to_thread(predictor.predict_image, xray_path, include_cam=True)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI 모델 추론 중 오류가 발생했습니다.",
            ) from exc

        # 5) CAM 히트맵 PNG 저장 → URL (없으면 "")
        heatmap_url = save_heatmap_from_data_url(result.get("cam_overlay_b64"))

        # 6) DB 저장 (실패하면 방금 만든 히트맵 파일을 지워 롤백)
        analysis = AIAnalysisResult(
            record_id=record_id,
            is_pneumonia=bool(result["label"] == 1),
            confidence=to_confidence_percent(result["confidence"]),  # 0.9845 → 98.45
            heatmap_url=heatmap_url,
            ai_model=result["model_version"],
        )
        try:
            return await AIAnalysisRepository.create(db, analysis)
        except Exception:
            delete_heatmap(heatmap_url)
            raise