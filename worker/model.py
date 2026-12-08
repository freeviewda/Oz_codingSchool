"""소아 흉부 X-ray 폐렴 예측 워커 모듈 (경량 3-백본 앙상블).

외부 절대 경로나 연구용 캐시 없이 ``worker/models/``의 Fold-0 가중치 3종
(ResNet-18, DenseNet-121, EfficientNet-B0 · 총 85.35 MB)만 메모리에 상주시켜
단일 환자 흉부 X-ray 영상(PNG/JPG/BMP/WEBP 및 선택적 DICOM)을 즉시 판독한다.

의존 패키지: torch, torchvision, numpy, Pillow (+ DICOM 처리 시 pydicom 선택)
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
from PIL import Image, ImageOps

MODELS_DIR = Path(__file__).resolve().parent / "models"
MODEL_VERSION = "pediatric-cxr-light3-v1.0"
DEFAULT_THRESHOLD = 0.55

IMAGENET_MEAN = torch.tensor([0.485, 0.456, 0.406], dtype=torch.float32).view(1, 3, 1, 1)
IMAGENET_STD = torch.tensor([0.229, 0.224, 0.225], dtype=torch.float32).view(1, 3, 1, 1)

# 학습 시 확정된 백본별 체크포인트 파일, OOF 로짓 스케일 보정값, 앙상블 가중치
MODEL_SPECS: dict[str, dict[str, Any]] = {
    "resnet18": {
        "file": "resnet18_thorax_fold0.pt",
        "logit_scale": 0.8949238409719952,
        "ensemble_weight": 0.40,
    },
    "densenet121": {
        "file": "densenet121_thorax_fold0.pt",
        "logit_scale": 0.8058232294659653,
        "ensemble_weight": 0.35,
    },
    "efficientnet_b0": {
        "file": "efficientnet_b0_thorax_fold0.pt",
        "logit_scale": 0.9355466804106174,
        "ensemble_weight": 0.25,
    },
}


def _sigmoid(x: float) -> float:
    x_c = float(np.clip(x, -30.0, 30.0))
    return float(1.0 / (1.0 + np.exp(-x_c)))


def _build_backbone(name: str) -> nn.Module:
    if name == "resnet18":
        m = torchvision.models.resnet18(weights=None)
        m.fc = nn.Sequential(nn.Dropout(0.25), nn.Linear(m.fc.in_features, 1))
        return m
    if name == "densenet121":
        m = torchvision.models.densenet121(weights=None)
        m.classifier = nn.Sequential(nn.Dropout(0.25), nn.Linear(m.classifier.in_features, 1))
        return m
    if name == "efficientnet_b0":
        m = torchvision.models.efficientnet_b0(weights=None)
        m.classifier = nn.Sequential(nn.Dropout(0.30), nn.Linear(m.classifier[1].in_features, 1))
        return m
    raise ValueError(f"지원하지 않는 백본 이름입니다: {name}")


def load_image_bytes(raw_bytes: bytes, filename: str = "") -> Image.Image:
    """바이트 데이터를 메모리상에서 그레이스케일 PIL Image로 디코딩한다 (PHI 저장 없음)."""
    is_dcm = filename.lower().endswith(".dcm") or (len(raw_bytes) > 132 and raw_bytes[128:132] == b"DICM")
    if is_dcm:
        try:
            import pydicom  # 선택 의존성: DICOM 파일 입력 시에만 필요
        except ImportError as exc:
            raise RuntimeError("DICOM(.dcm) 파일을 읽으려면 'pydicom' 패키지가 필요합니다.") from exc

        ds = pydicom.dcmread(io.BytesIO(raw_bytes), force=True)
        arr = ds.pixel_array.astype(np.float32)
        if arr.ndim == 3:
            arr = arr[..., :3].mean(axis=-1) if arr.shape[-1] in (3, 4) else arr[0]
        slope = float(getattr(ds, "RescaleSlope", 1.0) or 1.0)
        intercept = float(getattr(ds, "RescaleIntercept", 0.0) or 0.0)
        arr = arr * slope + intercept
        if str(getattr(ds, "PhotometricInterpretation", "MONOCHROME2")).upper() == "MONOCHROME1":
            arr = arr.max() - arr
        lo, hi = np.percentile(arr, [0.5, 99.5])
        arr_u8 = np.clip((arr - lo) / max(float(hi - lo), 1e-5) * 255.0, 0.0, 255.0).astype(np.uint8)
        return Image.fromarray(arr_u8, mode="L")

    pil_im = Image.open(io.BytesIO(raw_bytes))
    return ImageOps.exif_transpose(pil_im).convert("L")


def strip_letterbox_and_fix_inversion(im: Image.Image) -> tuple[np.ndarray, bool]:
    """검은 레터박스 여백을 잘라내고 배경-폐 음영 반전(MONOCHROME1 유사 영상)을 보정한다."""
    arr = np.asarray(ImageOps.exif_transpose(im).convert("L"), dtype=np.uint8)
    row_active = np.percentile(arr, 98, axis=1) > 12
    col_active = np.percentile(arr, 98, axis=0) > 12
    if row_active.sum() > arr.shape[0] * 0.25 and col_active.sum() > arr.shape[1] * 0.25:
        r0, r1 = int(np.where(row_active)[0][0]), int(np.where(row_active)[0][-1]) + 1
        c0, c1 = int(np.where(col_active)[0][0]), int(np.where(col_active)[0][-1]) + 1
        arr = arr[r0:r1, c0:c1]

    h, w = arr.shape
    bh, bw = max(1, int(h * 0.03)), max(1, int(w * 0.03))
    border = np.concatenate([arr[:bh, :].ravel(), arr[-bh:, :].ravel(), arr[:, :bw].ravel(), arr[:, -bw:].ravel()])
    center = arr[
        int(h * 0.20) : max(int(h * 0.20) + 1, int(h * 0.80)),
        int(w * 0.20) : max(int(w * 0.20) + 1, int(w * 0.80)),
    ]
    inv_fixed = bool(np.median(border) > np.median(center) + 35)
    if inv_fixed:
        arr = (255 - arr).astype(np.uint8)
    return arr, inv_fixed


def detect_kv_signature(im: Image.Image) -> bool:
    """우측 하단 저관전압(KV) 이동형 촬영기 표식 여부를 감지한다."""
    arr = np.asarray(im.convert("L"), dtype=np.float32)
    h, w = arr.shape
    if h > 300 and w > 300:
        br = arr[max(0, h - 58) :, max(0, w - 155) :]
        n_hi = int((br >= 245).sum())
        sharp_tr = int((np.abs(np.diff(br, axis=1)) > 110).sum())
        return bool((450 <= n_hi <= 1500) and (sharp_tr >= 80))
    return False


def canonicalize_xray_256(arr: np.ndarray, target_ar: float = 1.38) -> np.ndarray:
    """종횡비 정규화 크롭, 50/50 [1%, 99%] 대비 스트레칭 후 256x256으로 리사이즈한다."""
    h, w = arr.shape
    ar = float(w) / float(max(h, 1))
    if ar < target_ar:
        new_h = max(int(round(w / target_ar)), int(round(h * 0.84)))
        top = int(round(max(0, h - new_h) * 0.52))
        arr = arr[top : top + new_h, :]
    elif ar > target_ar:
        new_w = max(int(round(h * target_ar)), int(round(w * 0.88)))
        left = max(0, w - new_w) // 2
        arr = arr[:, left : left + new_w]

    f = arr.astype(np.float32)
    lo, hi = np.percentile(f, [1.0, 99.0])
    stretched = np.clip((f - lo) / max(float(hi - lo), 10.0) * 255.0, 0.0, 255.0)
    blended = np.clip(0.5 * f + 0.5 * stretched, 0.0, 255.0).astype(np.uint8)
    c256 = Image.fromarray(blended, mode="L").resize((256, 256), Image.Resampling.BILINEAR)
    return np.asarray(c256, dtype=np.uint8)


def mask_corner_artifacts(img256_u8: np.ndarray, corner_frac: float = 0.14) -> np.ndarray:
    """네 모서리 텍스트/마커 아티팩트를 영상 중앙 중앙값으로 마스킹한다."""
    out = np.array(img256_u8, copy=True, dtype=np.uint8)
    h, w = out.shape
    ch, cw = max(1, int(h * corner_frac)), max(1, int(w * corner_frac))
    rw = max(cw, int(w * (corner_frac + 0.04)))
    med = np.uint8(np.median(out[int(h * 0.15) : int(h * 0.85), int(w * 0.15) : int(w * 0.85)]))
    out[:ch, :cw] = med
    out[:ch, w - rw :] = med
    out[h - ch :, :cw] = med
    out[h - ch :, w - rw :] = med
    return out


def _render_cam_b64(cam_7x7: np.ndarray) -> str:
    """7x7 양성 클래스 CAM을 256x256 RGBA 히트맵 PNG Data-URL로 인코딩한다 (순수 NumPy)."""
    cam_t = torch.from_numpy(cam_7x7[None, None].astype(np.float32))
    cam_256 = F.interpolate(cam_t, size=(256, 256), mode="bilinear", align_corners=False)[0, 0].numpy()
    pos = np.maximum(cam_256, 0.0)
    hi = float(np.percentile(pos, 98.5))
    if hi <= 1e-6:
        rgba = np.zeros((256, 256, 4), dtype=np.uint8)
    else:
        norm = np.power(np.clip(pos / hi, 0.0, 1.0), 1.15)
        # 5-stop 컬러맵: blue(0.0) -> cyan(0.25) -> green(0.5) -> yellow(0.75) -> red(1.0)
        xp = np.array([0.0, 0.25, 0.50, 0.75, 1.0], dtype=np.float32)
        r = np.interp(norm, xp, [30, 34, 74, 250, 239]).astype(np.uint8)
        g = np.interp(norm, xp, [64, 211, 222, 204, 68]).astype(np.uint8)
        b = np.interp(norm, xp, [175, 238, 128, 21, 68]).astype(np.uint8)
        a = np.where(norm > 0.20, np.clip((norm - 0.20) / 0.80 * 210.0, 0.0, 210.0), 0.0).astype(np.uint8)
        rgba = np.stack([r, g, b, a], axis=-1)

    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class PneumoniaPredictor:
    """메모리 상주형 경량 3-백본 소아 폐렴 예측기."""

    def __init__(self, models_dir: str | Path | None = None, n_threads: int | None = None) -> None:
        self.models_dir = Path(models_dir) if models_dir else MODELS_DIR
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if self.device.type == "cpu":
            torch.set_num_threads(n_threads or min(8, os.cpu_count() or 4))

        self.mean_t = IMAGENET_MEAN.to(self.device)
        self.std_t = IMAGENET_STD.to(self.device)
        self.models: dict[str, nn.Module] = {}

        for name, spec in MODEL_SPECS.items():
            ckpt_path = self.models_dir / spec["file"]
            if not ckpt_path.is_file():
                raise FileNotFoundError(f"모델 가중치 파일을 찾을 수 없습니다: {ckpt_path}")
            model = _build_backbone(name)
            ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
            state = ckpt["model_state"] if isinstance(ckpt, dict) and "model_state" in ckpt else ckpt
            model.load_state_dict(state, strict=True)
            model.to(self.device).eval()
            self.models[name] = model

    def _prepare_4view_batch(self, img256_u8: np.ndarray) -> torch.Tensor:
        masked = mask_corner_artifacts(img256_u8, corner_frac=0.14)
        full_t = torch.from_numpy(masked.astype(np.float32) / 255.0).unsqueeze(0).unsqueeze(0)
        h, w = img256_u8.shape
        core_t = full_t[:, :, int(round(0.05 * h)) : int(round(0.95 * h)), int(round(0.07 * w)) : int(round(0.93 * w))]

        v1 = F.interpolate(full_t, size=(224, 224), mode="bilinear", align_corners=False)
        v2 = F.interpolate(core_t, size=(224, 224), mode="bilinear", align_corners=False)
        batch4 = torch.cat([v1, v2, torch.flip(v1, dims=[3]), torch.flip(v2, dims=[3])], dim=0).to(self.device)
        return (batch4.expand(-1, 3, -1, -1) - self.mean_t) / self.std_t

    def _compute_cam_overlay(self, rgb4: torch.Tensor) -> str:
        x0 = rgb4[0:1]
        r18 = self.models["resnet18"]
        zz = r18.maxpool(r18.relu(r18.bn1(r18.conv1(x0))))
        feat_r18 = r18.layer4(r18.layer3(r18.layer2(r18.layer1(zz))))
        w_r18 = r18.fc[-1].weight.detach().view(1, -1, 1, 1)
        cam_r18 = (feat_r18 * w_r18).sum(dim=1)[0].detach().cpu().numpy()

        dn = self.models["densenet121"]
        feat_dn = F.relu(dn.features(x0), inplace=False)
        w_dn = dn.classifier[-1].weight.detach().view(1, -1, 1, 1)
        cam_dn = (feat_dn * w_dn).sum(dim=1)[0].detach().cpu().numpy()

        return _render_cam_b64(0.5 * cam_r18 + 0.5 * cam_dn)

    @torch.inference_mode()
    def predict_bytes(
        self,
        raw_bytes: bytes,
        filename: str = "upload.png",
        threshold: float = DEFAULT_THRESHOLD,
        include_cam: bool = False,
    ) -> dict[str, Any]:
        """업로드된 이미지 바이트를 받아 폐렴 확률과 판독 결과를 반환한다."""
        t0 = time.perf_counter()
        pil_im = load_image_bytes(raw_bytes, filename=filename)
        kv_detected = detect_kv_signature(pil_im)
        arr_clean, inv_fixed = strip_letterbox_and_fix_inversion(pil_im)
        img256 = canonicalize_xray_256(arr_clean, target_ar=1.38)
        rgb4 = self._prepare_4view_batch(img256)

        model_scores: dict[str, float] = {}
        ens_logit = 0.0
        for name, spec in MODEL_SPECS.items():
            logits4 = self.models[name](rgb4).squeeze(-1).detach().cpu().numpy()
            raw_logit = float(0.30 * logits4[0] + 0.30 * logits4[1] + 0.20 * logits4[2] + 0.20 * logits4[3])
            scaled_logit = raw_logit * float(spec["logit_scale"])
            model_scores[name] = round(_sigmoid(scaled_logit), 4)
            ens_logit += float(spec["ensemble_weight"]) * scaled_logit

        prob = _sigmoid(ens_logit)
        label = int(prob >= threshold)
        if 0.45 <= prob <= 0.60:
            triage = "BORDERLINE_REVIEW"
        elif label == 1:
            triage = "PNEUMONIA_SUSPECT"
        else:
            triage = "NORMAL"

        cam_b64 = self._compute_cam_overlay(rgb4) if include_cam else None
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        return {
            "prediction": "PNEUMONIA" if label == 1 else "NORMAL",
            "label": label,
            "probability": round(prob, 4),
            "confidence": round(prob if label == 1 else (1.0 - prob), 4),
            "triage_level": triage,
            "threshold": float(threshold),
            "model_scores": model_scores,
            "kv_marker_detected": kv_detected,
            "inversion_fixed": inv_fixed,
            "elapsed_ms": elapsed_ms,
            "model_version": MODEL_VERSION,
            "cam_overlay_b64": cam_b64,
        }

    def predict_image(
        self,
        image_path: str | Path,
        threshold: float = DEFAULT_THRESHOLD,
        include_cam: bool = False,
    ) -> dict[str, Any]:
        """로컬 이미지 파일 경로를 받아 폐렴 확률과 판독 결과를 반환한다."""
        p = Path(image_path)
        return self.predict_bytes(p.read_bytes(), filename=p.name, threshold=threshold, include_cam=include_cam)


_PREDICTOR_LOCK = threading.Lock()
_PREDICTOR_SINGLETON: PneumoniaPredictor | None = None


def get_predictor(models_dir: str | Path | None = None) -> PneumoniaPredictor:
    """FastAPI 등 백엔드 서버에서 모델을 1회만 메모리에 올리기 위한 스레드 안전 싱글턴."""
    global _PREDICTOR_SINGLETON
    if _PREDICTOR_SINGLETON is None:
        with _PREDICTOR_LOCK:
            if _PREDICTOR_SINGLETON is None:
                _PREDICTOR_SINGLETON = PneumoniaPredictor(models_dir=models_dir)
    return _PREDICTOR_SINGLETON


def predict_bytes(
    raw_bytes: bytes,
    filename: str = "upload.png",
    threshold: float = DEFAULT_THRESHOLD,
    include_cam: bool = False,
) -> dict[str, Any]:
    """단축 함수: 바이트 입력으로 즉시 예측 수행."""
    return get_predictor().predict_bytes(raw_bytes, filename=filename, threshold=threshold, include_cam=include_cam)


def predict_image(
    image_path: str | Path,
    threshold: float = DEFAULT_THRESHOLD,
    include_cam: bool = False,
) -> dict[str, Any]:
    """단축 함수: 파일 경로 입력으로 즉시 예측 수행."""
    return get_predictor().predict_image(image_path, threshold=threshold, include_cam=include_cam)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python worker/model.py <xray_image_path>")
        sys.exit(1)
    result = predict_image(sys.argv[1], include_cam=False)
    print(json.dumps(result, ensure_ascii=False, indent=2))
