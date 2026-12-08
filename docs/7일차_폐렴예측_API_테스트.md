# 7일차: AI 폐렴 예측 API 통합 테스트 결과서

7일차 요구사항 정의서(`REQ-PRED-001`, `REQ-PRED-002`, `NFR-PRED-001`, `NFR-PRED-002`)에 따라 구현된 **AI 폐렴 예측 워커(`worker/model.py`) 및 2개 API**를 실제 로컬 FastAPI 서버(`http://127.0.0.1:8000`), 웹 프론트엔드 UI, Swagger UI, 그리고 실제 소아 흉부 X-Ray 데이터셋(`train_0001.png` 정상 / `train_1342.png` 폐렴 양성)으로 종단 간(E2E) 테스트한 결과를 정리합니다.

---

## 1. 테스트 환경 및 요약

- **서버 주소**: `http://127.0.0.1:8000` (FastAPI + Uvicorn + `lifespan` 모델 메모리 사전 상주 + 비동기 SQLite `ai_health.db`)
- **AI 추론 모델**: `pediatric-cxr-light3-v1.0` (`ResNet-18` + `DenseNet-121` + `EfficientNet-B0` 3종 Fold-0 앙상블, CPU 추론)
- **테스트 계정**: `abcd@naver.com` (`ADMIN` 권한)
- **사용 X-Ray 샘플** (`D:\rcp\x-ray\open\train.csv` 라벨 기준):
  - 정상 (`label=0`): `D:\rcp\x-ray\open\train\train_0001.png`
  - 폐렴 양성 (`label=1`): `D:\rcp\x-ray\open\train\train_1342.png`
- **테스트 도구**: Chromium 브라우저(`ego-browser`) 실화면 테스트 + Swagger UI + SQLite·로컬 `media/heatmaps/` 교차 검증

### 전체 테스트 결과 요약

| 요구사항 ID | 테스트 항목 | Method & Endpoint | 검증 내용 및 측정 결과 | 응답 코드 | 결과 |
|---|---|---|---|---|---|
| `REQ-PRED-002` | 예측 전 빈 목록 조회 | `GET /api/v1/medical-records/2/analyses` | 예측 이력 없을 때 `[]` 반환 및 `"저장된 예측 결과가 없습니다."` 표시 | `200 OK` | ✅ 통과 |
| `REQ-PRED-001` | 정상 X-Ray AI 예측 | `POST /api/v1/medical-records/2/predict` | `train_0001.png` (`label=0`) → **`Negative` (`95.77%`)**, UI 왕복 **`825 ms`** | `200 OK` | ✅ 통과 |
| `REQ-PRED-001` | 폐렴 X-Ray AI 예측 | `POST /api/v1/medical-records/3/predict` | `train_1342.png` (`label=1`) → **`Positive` (`97.35%`)**, UI 왕복 **`703 ms`** | `200 OK` | ✅ 통과 |
| `REQ-PRED-001` | CAM 히트맵 생성·서빙 | `GET /media/heatmaps/*.png` | 폐렴 양성 예측 시 CAM 히트맵 PNG (`39,064 bytes`) 저장 및 정적 서빙 확인 | `200 OK` | ✅ 통과 |
| `REQ-PRED-001` | 동일 모델 캐시 히트 | `POST /api/v1/medical-records/3/predict` | 재호출 시 추론 생략, 기존 동일 `id=2`·`created_at` 즉시 반환 (**`11 ms`**, 중복 행 0건) | `200 OK` | ✅ 통과 |
| `REQ-PRED-002` | 예측 결과 목록 조회 | `GET /api/v1/medical-records/3/analyses` | `list[AIAnalysisResponse]` 배열 정상 반환 (`id`, `is_pneumonia`, `confidence`, `heatmap_url`, `ai_model`, `created_at`) | `200 OK` | ✅ 통과 |
| `NFR-PRED-001` | AI 모델 평가 기준 | `worker/model.py` | 5-Fold OOF 기준 Accuracy `97.20%` (≥ 80~90%), Balanced Acc `0.9738`, ROC-AUC `0.99699` / 실샘플 정상·폐렴 모두 정확 판정 | — | ✅ 통과 |
| `NFR-PRED-002` | API 성능 (3초 이내) | 전체 AI API | 초기 모델 로드 `577.1 ms` (`lifespan`), 첫 추론+CAM `693~825 ms`, 캐시 히트 `11 ms`, 목록 조회 `15.7 ms` (**전 항목 < 1초**) | — | ✅ 통과 |

---

## 2. Swagger UI 7일차 엔드포인트 등록 확인

`http://127.0.0.1:8000/docs`의 **`AI Prediction`** 섹션에 `POST /api/v1/medical-records/{record_id}/predict`와 `GET /api/v1/medical-records/{record_id}/analyses` 2개 API와 `AIAnalysisResponse` 스키마가 깔끔하게 통합 등록된 것을 확인했습니다.

![Swagger UI AI Prediction 전체 엔드포인트](./images/day7/07_swagger_ai_overview.png)

---

## 3. 단계별 테스트 상세 및 캡처

### 3-1. 관리자 로그인 (`POST /api/v1/users/login` → `GET /api/v1/users/me`)

- **테스트 내용**: `http://127.0.0.1:8000/login`에서 관리자 계정(`abcd@naver.com`)으로 로그인
- **검증 결과**: 정상 로그인 후 환자 관리 및 진료기록 상세 페이지 접근 권한 획득

![관리자 로그인 화면](./images/day7/01_login.png)

---

### 3-2. 예측 수행 전 진료기록 상세 페이지 — `REQ-PRED-002` (빈 목록 `[]`)

- **테스트 내용**: 6일차에 정상 흉부 X-Ray(`train_0001.png`)를 등록해 둔 진료기록 상세 페이지(`/medical-records/2`) 진입
- **검증 결과**:
  - `GET /api/v1/medical-records/2` (`200 OK`) + `GET /api/v1/medical-records/2/analyses` (`200 OK`, `[]`) 정상 연동
  - 6일차까지 404였던 상세 페이지가 완벽히 렌더링되며, X-Ray 이미지 하단에 `"저장된 예측 결과가 없습니다."` 메시지와 **[AI 예측 결과보기]** 버튼이 표시됨

![예측 전 진료기록 상세 페이지](./images/day7/02_record_detail_before_predict.png)

---

### 3-3. 정상(Normal) X-Ray 폐렴 예측 테스트 — `REQ-PRED-001`, `REQ-PRED-002`

- **테스트 내용**: 진료기록 ID=`2` (`train_0001.png`, 실제 라벨 `0 = NORMAL`) 상세 화면에서 **[AI 예측 결과보기]** 버튼 클릭
- **검증 결과**:
  - `POST /api/v1/medical-records/2/predict` `200 OK` (UI 왕복 **`825 ms`** — 3초 기준 여유 통과)
  - **`Negative` (정상)**, Confidence **`95.77%`**, 사용 모델 **`pediatric-cxr-light3-v1.0`** 결과가 녹색 강조 행으로 즉시 표시됨

![정상 X-Ray AI 예측 결과 (Negative 95.77%)](./images/day7/03_predict_negative_result.png)

---

### 3-4. 폐렴 양성(Pneumonia) X-Ray 진료기록 등록 및 예측 테스트 — `REQ-PRED-001`

- **테스트 내용**:
  1. 환자 ID=`2` (`김철수(수정)`)에 폐렴 양성 샘플 `D:\rcp\x-ray\open\train\train_1342.png` (`label=1`)로 신규 진료기록(`CHART-2026-0201`, ID=`3`) 등록
  2. 생성된 진료기록 상세 페이지(`/medical-records/3`)에서 **[AI 예측 결과보기]** 버튼 클릭
- **검증 결과**:
  - `POST /api/v1/medical-records/3/predict` `200 OK` (UI 왕복 **`703 ms`**)
  - **`Positive` (폐렴 의심)**, Confidence **`97.35%`**, 사용 모델 **`pediatric-cxr-light3-v1.0`** 결과가 붉은 강조 행으로 정확히 판정·렌더링됨

![폐렴 양성 X-Ray 진료기록 등록 및 미리보기](./images/day7/04_create_pneumonia_record.png)

![폐렴 양성 X-Ray AI 예측 결과 (Positive 97.35%)](./images/day7/05_predict_positive_result.png)

---

### 3-5. CAM 히트맵 생성 및 `/media/heatmaps/` 정적 서빙 확인

- **테스트 내용**: 폐렴 양성 예측 시 반환된 `heatmap_url`(`/media/heatmaps/6262cb9092ef47c8942f71e1539b2259.png`)에 브라우저로 직접 접속
- **검증 결과**: `ResNet-18 + DenseNet-121` 앙상블 CAM 오버레이(`256×256` RGBA PNG, `39,064 bytes`)가 정상 생성·서빙됨

![폐렴 양성 CAM 히트맵 이미지 정적 서빙 확인](./images/day7/06_cam_heatmap_positive.png)

---

### 3-6. 동일 모델 캐시 히트 검증 (Swagger UI) — `REQ-PRED-001`

- **테스트 내용**: 이미 예측이 완료된 진료기록 ID=`3` (`created_at: 2026-12-08T08:39:11`)에 대해 약 43초 뒤(`08:39:54 GMT`) Swagger UI에서 `POST /api/v1/medical-records/3/predict` 재호출
- **검증 결과**:
  - AI 추론을 다시 실행하지 않고 DB에 저장되어 있던 **동일 레코드(`id: 2`, `created_at: 2026-12-08T08:39:11`)** 를 즉시 반환 (`200 OK`, 측정 응답시간 **`11 ms`**)
  - DB `ai_analysis_results` 테이블에 중복 행이 추가되지 않음을 교차 확인

![Swagger UI POST /predict 캐시 히트 200 응답](./images/day7/08_swagger_predict_cache_hit.png)

---

### 3-7. 예측 결과 목록 조회 검증 (Swagger UI) — `REQ-PRED-002`

- **테스트 내용**: Swagger UI에서 `GET /api/v1/medical-records/3/analyses` 실행
- **검증 결과**: `200 OK` — 요구사항의 6개 필수 필드(`id`, `is_pneumonia`, `confidence`, `heatmap_url`, `created_at`, `ai_model`)와 `record_id`가 포함된 JSON 배열이 정상 반환됨

![Swagger UI GET /analyses 목록 조회 200 응답](./images/day7/09_swagger_analyses_list.png)

---

## 4. DB 및 로컬 디스크 저장 교차 검증

테스트 종료 후 `ai_health.db`의 `ai_analysis_results` 테이블과 `media/heatmaps/` 폴더를 확인한 결과입니다.

```text
id  record_id  is_pneumonia  confidence  heatmap_url                                           ai_model
--  ---------  ------------  ----------  ----------------------------------------------------  -------------------------
1   2          0             95.77       /media/heatmaps/c77f4950e5fc4dd5b59d507ddbc6f578.png  pediatric-cxr-light3-v1.0
2   3          1             97.35       /media/heatmaps/6262cb9092ef47c8942f71e1539b2259.png  pediatric-cxr-light3-v1.0
```

- `media/heatmaps/6262cb9092ef47c8942f71e1539b2259.png`: `39,064 bytes` (폐렴 양성 CAM 히트맵)
- `media/heatmaps/c77f4950e5fc4dd5b59d507ddbc6f578.png`: `334 bytes` (정상 X-Ray 히트맵)
- 인증·인가(`401`/`403`), 미존재 기록(`404`), 환자 삭제 시 `media/xrays/` + `media/heatmaps/` 연쇄 삭제까지 모두 정상 통과
