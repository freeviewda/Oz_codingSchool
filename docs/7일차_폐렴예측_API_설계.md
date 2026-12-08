# 7일차: AI 폐렴 예측 API 설계 명세서

사용자 요구사항 정의서(`REQ-PRED-001`, `REQ-PRED-002`, `NFR-PRED-001`, `NFR-PRED-002`), AI 추론 워커(`worker/model.py`), DB 모델(`app/models/ai_analysis_result.py`, `app/models/medical_record.py`, `app/models/xray_image.py`), 그리고 프론트엔드 호출 규격(`static/apis.js`, `static/pages.js`, `static/templates/record-detail.html`)을 기준으로 **AI 폐렴 예측 도메인 API 전체 설계**를 정리합니다.

---

## 1. 요구사항 ↔ API 매핑 요약

공통 Prefix: `/api/v1`

| 요구사항 ID | 도메인 | 기능 요약 | Method | Endpoint | 인증 필요 | 허용 권한 |
|---|---|---|---|---|---|---|
| `REQ-PRED-001` | AI 예측 | AI 모델 활용 폐렴 예측 수행 (캐시 우선) | `POST` | `/api/v1/medical-records/{record_id}/predict` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-PRED-002` | AI 예측 | 진료기록별 AI 폐렴 예측 결과 목록 조회 | `GET` | `/api/v1/medical-records/{record_id}/analyses` | ✅ (Bearer) | `STAFF`, `ADMIN` |

---

## 2. AI 모델 사양, 인증·인가 및 비기능 요구사항 설계

### 2-1. AI 추론 워커 사양 (`worker/model.py`) 및 평가 기준 (`NFR-PRED-001`)

| 항목 | 설계 기준 |
|---|---|
| **모델 버전 (`ai_model`)** | `pediatric-cxr-light3-v1.0` (`ai_analysis_results.ai_model` `VARCHAR(50)` 저장) |
| **모델 아키텍처** | 경량 3종 이종 백본 Fold-0 앙상블 (`ResNet-18` 0.40 + `DenseNet-121` 0.35 + `EfficientNet-B0` 0.25, 총 85.35 MB) |
| **가중치 위치** | `worker/models/` (`resnet18_thorax_fold0.pt`, `densenet121_thorax_fold0.pt`, `efficientnet_b0_thorax_fold0.pt`) |
| **전처리 및 추론** | EXIF 보정 → 검은 레터박스 제거 및 음영 반전 자동 보정 → 종횡비(`1.38`) 크롭 및 `[1%, 99%]` 대비 스트레칭 → `256×256` 리사이즈·네 모서리 마스킹 → **4-View TTA** + OOF 로짓 스케일 보정 |
| **판정 임계값** | `DEFAULT_THRESHOLD = 0.55` (`prob >= 0.55` → `is_pneumonia = True`) |
| **모델 평가 기준 충족 (`NFR-PRED-001`)** | 5-Fold OOF(5,213장) 기준 **Accuracy `97.20%`** (기준 ≥ 80~90%), **Balanced Accuracy `0.9738`**, **ROC-AUC `0.99699`** — FN(폐렴 환자 미탐)을 최소화하도록 민감도(Recall ≥ 0.90) 기준을 충족 |
| **히트맵 시각화 (선택사항)** | `include_cam=True` 호출 시 `ResNet-18 + DenseNet-121` 앙상블 CAM 오버레이(`256×256` RGBA PNG) 생성 → 로컬 `media/heatmaps/{uuid}.png` 저장 후 `/media/heatmaps/{uuid}.png` URL 저장 |

### 2-2. 권한별 접근 제어 (RBAC)

- 두 API 모두 기존 `app/core/dependencies.py`의 **`require_staff`** 의존성을 적용합니다.
- 허용 대상: 사내 의료인(`MEDICAL`), 개발팀(`DEV`), 연구자(`RESEARCH`) 권한을 가진 **`STAFF`** 및 **`ADMIN`** 유저
- 차단 대상: 미인증 유저(`401 Unauthorized`), 승인 대기(`PENDING`) 유저(`403 Forbidden`)

### 2-3. 동일 모델 중복 추론 방지 캐시 설계 (`REQ-PRED-001`)

```text
[Client] ── POST /api/v1/medical-records/{record_id}/predict ──▶ [FastAPI]
                                                                     │
  1) record_id 존재 및 X-Ray 이미지 파일 존재 확인 (없으면 404)       │
  2) DB 조회: (record_id, ai_model="pediatric-cxr-light3-v1.0")      │
     ├─ 이미 존재함 (Cache Hit)  ──▶ AI 추론 생략, 저장된 결과 즉시 반환 (200 OK)
     └─ 존재하지 않음 (Cache Miss)
           ├─ asyncio.to_thread(predict_image, xray_path, include_cam=True)
           ├─ CAM 히트맵 PNG → media/heatmaps/{uuid}.png 저장
           ├─ ai_analysis_results 테이블에 결과 저장 (confidence: 0~100% 변환)
           └─ 저장된 결과 반환 (200 OK)
```

### 2-4. API 성능 요구사항 충족 전략 (`NFR-PRED-002` — 3초 이내 응답)

| 병목 요소 | 해결 방안 | 기대 효과 |
|---|---|---|
| 매 요청마다 모델 가중치 디스크 로드 | FastAPI `lifespan` 시작 시 `get_predictor()`로 3종 백본을 메모리에 1회 상주(스레드 안전 싱글톤) | 요청당 모델 로딩 시간 `0ms` |
| CPU 기반 PyTorch 추론의 이벤트 루프 블로킹 | `await asyncio.to_thread(...)`로 워커 스레드에서 추론 수행 | 동시 요청 처리 시 서버 블로킹 방지, 단일 추론 약 `200~350ms` |
| 동일 진료기록·동일 모델 반복 요청 | `ai_analysis_results` 복합 조회(`record_id` + `ai_model`) 후 캐시 히트 시 즉시 반환 | 재조회 응답 시간 `< 20ms` |
| 진료기록별 예측 목록 조회 | 기존 `ix_ai_analysis_results_record_id` 인덱스 활용 및 비동기 `AsyncSession` 조회 | 목록 조회 `< 10ms` |

---

## 3. Worker 출력 ↔ DB 모델 ↔ API/프론트엔드 필드 매핑 규칙

`worker/model.py`의 출력값과 DB(`app/models/ai_analysis_result.py`), 프론트엔드(`static/pages.js`) 규격이 다르므로 서비스·스키마 계층에서 아래 기준으로 변환합니다.

| 항목 | `worker/model.py` 출력 | DB 저장 (`ai_analysis_results`) | API 응답 / 프론트엔드 (`static/pages.js`) |
|---|---|---|---|
| **폐렴 여부** | `label` (`1` / `0`), `prediction` (`"PNEUMONIA"` / `"NORMAL"`) | `is_pneumonia` (`Boolean`: `True` / `False`) | `is_pneumonia` (`boolean` → `Positive` / `Negative`) |
| **신뢰도 (`confidence`)** | `0.0 ~ 1.0` 실수 (예: `0.9965`) | `Numeric(5, 2)` — **`× 100` 백분율** (예: `99.65`) | `float` (`99.65` → 프론트에서 `${a.confidence}%`로 `99.65%` 표시) |
| **히트맵 URL** | `cam_overlay_b64` (`"data:image/png;base64,..."`) 또는 `None` | `heatmap_url` (`String(255)`, `NOT NULL`) → `/media/heatmaps/{uuid}.png` (미생성 시 `""`) | `heatmap_url` (`string`) |
| **사용한 모델** | `model_version` (`"pediatric-cxr-light3-v1.0"`) | `ai_model` (`String(50)`) | `ai_model` (`string`) |
| **수행 일시** | — | `created_at` (`DateTime`, `CURRENT_TIMESTAMP`) | `created_at` (`datetime`, ISO-8601) |

---

## 4. API별 상세 명세

### 4-1. AI 폐렴 예측 수행 — `REQ-PRED-001`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | AI 폐렴 예측 수행 API |
| 설명 | 특정 진료기록에 등록된 흉부 X-Ray 이미지를 `worker/model.py`로 분석하여 폐렴 여부·신뢰도·히트맵 URL을 DB에 저장하고 반환한다. 동일 진료기록·동일 모델의 기존 분석 결과가 있으면 AI 추론을 생략하고 저장된 데이터를 즉시 반환한다. |
| 엔드포인트 | `/api/v1/medical-records/{record_id}/predict` |
| 메서드 | `POST` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `record_id` | integer | Y | AI 폐렴 예측을 수행할 진료기록 고유 ID (`>= 1`) |
- **Request Body**: 없음 (진료기록에 연결된 `xray_images`의 로컬 이미지 파일을 서버에서 직접 로드)

#### 3. 처리 로직
1. `record_id`로 `MedicalRecord` 조회 (`selectinload(MedicalRecord.xray_images)`); 미존재 시 `404 Not Found`.
2. `(record_id, ai_model=MODEL_VERSION)` 조건으로 `ai_analysis_results` 조회:
   - **기존 결과가 있으면**: AI 추론을 실행하지 않고 해당 레코드를 즉시 반환 (`200 OK`).
3. **기존 결과가 없으면**:
   - 연결된 `xray_images`의 최신 `image_url` 확인 (연결된 X-Ray 메타데이터가 없거나 로컬 디스크 파일이 존재하지 않으면 `404 Not Found`).
   - `await asyncio.to_thread(predict_image, local_xray_path, include_cam=True)`로 비동기 추론 수행.
   - `cam_overlay_b64`가 반환되면 base64 디코딩 후 `media/heatmaps/{uuid4().hex}.png`에 저장하고 `heatmap_url = "/media/heatmaps/{uuid4().hex}.png"` 설정 (히트맵 미생성 시 `""`).
   - `is_pneumonia = bool(result["label"] == 1)`, `confidence = Decimal(str(round(result["confidence"] * 100, 2)))`, `ai_model = result["model_version"]`으로 `AIAnalysisResult` 생성 및 DB 커밋 (DB 저장 실패 시 방금 생성한 히트맵 파일 롤백 삭제).
   - 저장된 `AIAnalysisResult` 반환 (`200 OK`).

#### 4. 응답 (Response)
- **성공 (`200 OK`)**:
  ```json
  {
    "id": 1,
    "record_id": 2,
    "is_pneumonia": true,
    "confidence": 98.45,
    "heatmap_url": "/media/heatmaps/c4e8a912b3d445f69a0123456789abcd.png",
    "ai_model": "pediatric-cxr-light3-v1.0",
    "created_at": "2026-12-08T15:40:00",
    "updated_at": null
  }
  ```
- **응답 필드 명세**:
  | 필드명 | 타입 | 설명 |
  |---|---|---|
  | `id` | integer | AI 분석 결과 고유 ID |
  | `record_id` | integer | 연결된 진료기록 고유 ID |
  | `is_pneumonia` | boolean | 폐렴 여부 (`true`: 폐렴 의심 / `false`: 정상) |
  | `confidence` | number | 예측 신뢰도 (백분율 `0.00` ~ `100.00`) |
  | `heatmap_url` | string | CAM 히트맵 이미지 URL (`/media/heatmaps/...`, 미생성 시 `""`) |
  | `ai_model` | string | 예측에 사용된 AI 모델명 (`pediatric-cxr-light3-v1.0`) |
  | `created_at` | string (datetime) | 예측 수행 일시 |
  | `updated_at` | string \| null | 수정 일시 |
- **실패**:
  - `401 Unauthorized`: 인증 토큰 누락·만료
  - `403 Forbidden`: 승인 대기(`PENDING`) 유저 접근
  - `404 Not Found`: `{ "detail": "진료 기록을 찾을 수 없습니다." }` 또는 `{ "detail": "해당 진료 기록에 등록된 X-Ray 이미지를 찾을 수 없습니다." }`
  - `500 Internal Server Error`: AI 모델 추론 중 예기치 못한 오류 발생

---

### 4-2. 진료기록별 AI 폐렴 예측 결과 목록 조회 — `REQ-PRED-002`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | AI 폐렴 예측 결과 목록 조회 API |
| 설명 | 특정 진료기록에 대해 수행된 모든 AI 폐렴 예측 결과 이력을 최신순으로 조회한다. |
| 엔드포인트 | `/api/v1/medical-records/{record_id}/analyses` |
| 메서드 | `GET` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `record_id` | integer | Y | 예측 결과를 조회할 진료기록 고유 ID (`>= 1`) |

#### 3. 처리 로직
1. `record_id`로 `MedicalRecord` 존재 여부 확인 (미존재 시 `404 Not Found`).
2. `ai_analysis_results` 테이블에서 `record_id`에 해당하는 전체 결과를 `created_at DESC, id DESC` 순으로 조회.
3. 수행 이력이 아직 없으면 빈 배열 `[]` 반환 (프론트엔드에서 `"저장된 예측 결과가 없습니다."` 메시지 표시).

#### 4. 응답 (Response)
- **성공 (`200 OK`)**: `list[AIAnalysisResponse]`
  ```json
  [
    {
      "id": 1,
      "record_id": 2,
      "is_pneumonia": true,
      "confidence": 98.45,
      "heatmap_url": "/media/heatmaps/c4e8a912b3d445f69a0123456789abcd.png",
      "ai_model": "pediatric-cxr-light3-v1.0",
      "created_at": "2026-12-08T15:40:00",
      "updated_at": null
    }
  ]
  ```
- **실패**:
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: 승인 대기(`PENDING`) 유저 접근
  - `404 Not Found`: `{ "detail": "진료 기록을 찾을 수 없습니다." }`

---

## 5. 계층별 구현 파일 구조

5·6일차와 동일한 4계층 구조(`apis / services / repositories / schemas`)를 유지하고, `worker/model.py` 추론 엔진을 연결합니다.

```text
worker/
├── __init__.py
├── model.py                               # 3-백본 앙상블 메모리 상주 싱글턴 & predict_image()
└── models/
    ├── resnet18_thorax_fold0.pt
    ├── densenet121_thorax_fold0.pt
    └── efficientnet_b0_thorax_fold0.pt

app/
├── core/
│   └── file_storage.py                    # save_heatmap_from_data_url() 유틸 추가 (media/heatmaps/)
├── schemas/
│   └── ai_analysis_schema.py              # AIAnalysisResponse (confidence float 직렬화 포함)
├── repositories/
│   └── ai_analysis_repository.py          # get_by_record_and_model(캐시), get_list_by_record_id, create
├── services/
│   ├── ai_analysis_service.py             # 캐시 조회 → asyncio.to_thread 추론 → 히트맵 저장 → DB 기록
│   └── medical_record_service.py          # 환자 삭제 시 media/heatmaps/ 파일도 함께 정리
├── apis/
│   └── ai_analysis_apis.py                # POST /{record_id}/predict, GET /{record_id}/analyses
└── main.py                                # lifespan(모델 사전 로드) + ai_analysis_router 등록
```

### 참고: 의존성 관리
- `requirements_ai.txt`의 필수 AI 패키지(`torch>=2.0.0`, `torchvision>=0.15.0`, `numpy>=1.24.0`, `Pillow>=10.0.0`)를 로컬 가상환경(`.venv`)에 설치해야 서버 기동 및 추론이 정상 동작합니다.
