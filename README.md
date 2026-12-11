# AI Health Web Assignment — 소아 흉부 X-Ray 폐렴 진단 지원 시스템 (3조)

> **FastAPI · 비동기 SQLAlchemy(SQLite) · PyTorch 3-백본 앙상블 AI 모델 · 정적 SPA 프론트엔드**를 연동해 구축한 사내 의료·연구·개발진용 흉부 X-Ray 폐렴 진단 지원 웹 서비스입니다.  
> 본 `README.md`는 1일차 팀 규칙 수립부터 8일차 전체 20개 API 종단 간(E2E) QA 검증까지 **프로젝트 진행 10단계**를 되돌아보며, 우리 팀이 어떤 방식으로 협업·설계·구현·검증했는지 정리하고 다가올 파이널 프로젝트의 표준 일정·협업 기준으로 삼기 위해 작성되었습니다.

---

## 목차

1. [프로젝트 개요 및 기술 스택](#1-프로젝트-개요-및-기술-스택)
2. [일차별 산출물 한눈에 보기 (`docs/`)](#2-일차별-산출물-한눈에-보기-docs)
3. [프로젝트 진행 10단계 총 정리](#3-프로젝트-진행-10단계-총-정리)
   - [Step 1. Team Rule 정의](#step-1-team-rule-정의)
   - [Step 2. 사용자 요구사항 정의 및 해석](#step-2-사용자-요구사항-정의-및-해석)
   - [Step 3. API 명세서 작성](#step-3-api-명세서-작성)
   - [Step 4. Git & GitHub Branch 전략 구성](#step-4-git--github-branch-전략-구성)
   - [Step 5. 프로젝트 세팅 및 DB 마이그레이션](#step-5-프로젝트-세팅-및-db-마이그레이션)
   - [Step 6. API 및 AI 워커 코드 작성 후 Branch 전략을 통한 코드 병합](#step-6-api-및-ai-워커-코드-작성-후-branch-전략을-통한-코드-병합)
   - [Step 7. 아키텍처 설계 및 적용](#step-7-아키텍처-설계-및-적용)
   - [Step 8. 도커 인프라 관련 파일 작성](#step-8-도커-인프라-관련-파일-작성)
   - [Step 9. AWS 배포](#step-9-aws-배포)
   - [Step 10. QA 진행 및 트러블슈팅](#step-10-qa-진행-및-트러블슈팅)
4. [파이널 프로젝트 적용을 위한 회고 및 일정관리 체크리스트](#4-파이널-프로젝트-적용을-위한-회고-및-일정관리-체크리스트)
5. [로컬 실행 및 Alembic DB 마이그레이션 가이드](#5-로컬-실행-및-alembic-db-마이그레이션-가이드)

---

## 1. 프로젝트 개요 및 기술 스택

### 핵심 구현 범위 (총 20개 REST API + AI 추론 워커 + SPA 연동)

- **인증 · 회원 · 관리자 관리 (10개 API)**: JWT Access(30분) / HttpOnly Cookie Refresh(7일) 기반 인증, `PENDING` / `STAFF` / `ADMIN` 역할 기반 접근 제어(RBAC), 관리자 회원 검색·필터·권한 승인, 마이페이지 조회·부분 수정·비밀번호 변경·회원 탈퇴
- **환자 및 진료기록 관리 (8개 API)**: 의료진 전용 환자 등록 및 진료기록 등록(`multipart/form-data` X-Ray 이미지 로컬 저장·미리보기), 이름·성별·나이 범위 필터 조회, 100자 초과 증상 `...` 생략 목록, 환자 영구 삭제 시 연관 DB·이미지·히트맵 일괄 정리
- **AI 폐렴 예측 워커 및 API (2개 API)**: 경량 3종 백본 Fold-0 앙상블(`ResNet-18` + `DenseNet-121` + `EfficientNet-B0`, `pediatric-cxr-light3-v1.0`) `lifespan` 메모리 상주, `asyncio.to_thread` 비동기 추론, CAM 히트맵 PNG 생성·서빙, 동일 모델 DB 캐시 우선 반환

### 기술 스택

| 영역 | 기술 및 도구 |
|---|---|
| **Backend** | Python 3.13+, FastAPI (`fastapi[standard]`), Uvicorn, Pydantic v2, `pydantic-settings` |
| **Database & ORM** | SQLAlchemy 2.0 (Async), `aiosqlite` (로컬 개발용 SQLite `ai_health.db`), Alembic, MySQL 8.0 (`asyncmy`, 배포/Docker 대응) |
| **Auth & Security** | PyJWT (HS256 Access/Refresh), `bcrypt` 비밀번호 해싱, HttpOnly Cookie |
| **AI Inference** | PyTorch, TorchVision, NumPy, Pillow (`worker/model.py`, 3-백본 앙상블 + 4-View TTA + CAM) |
| **Frontend** | Vanilla JS SPA (`static/index.html`, `app.js`, `pages.js`, `apis.js`, `utils.js`, `templates/*.html`) |
| **Package & Ops** | `uv` (`pyproject.toml`, `uv.lock`), Git / GitHub Flow (PR #1 ~ #43), Docker Compose (템플릿 기반) |

---

## 2. 일차별 산출물 한눈에 보기 (`docs/`)

| 일차 | 핵심 목표 | 주요 산출물 문서 | 관련 PR |
| :---: |---|---|---|
| **1일차** | 팀 협업 규칙 수립 | [`docs/1일차_team_rules.md`](./docs/1일차_team_rules.md) | 초기 커밋 |
| **2일차** | Git 브랜치 전략 비교·선정 | [`docs/2일차_git_branch_전략.md`](./docs/2일차_git_branch_전략.md) | 초기 커밋 |
| **3일차** | 프로젝트 템플릿 5개 영역 분석 | [`docs/3일차_프로젝트_뜯어보기.md`](./docs/3일차_프로젝트_뜯어보기.md) | PR #1 ~ #5 |
| **4일차** | 5개 ORM 모델 작성 & Alembic 마이그레이션 | [`docs/4일차_db_migration.md`](./docs/4일차_db_migration.md) | PR #6 ~ #13 |
| **5일차** | User · Auth · Admin API 설계 및 구현 (10개) | [`docs/5일차_USER_API_설계.md`](./docs/5일차_USER_API_설계.md) | PR #14 ~ #21 |
| **6일차** | 환자 관리 · 진료기록 · X-Ray API 설계·구현·QA (8개) | [`docs/6일차_환자관리_API_설계.md`](./docs/6일차_환자관리_API_설계.md), [`docs/6일차_환자관리_API_테스트.md`](./docs/6일차_환자관리_API_테스트.md) | PR #22 ~ #32 |
| **7일차** | AI 폐렴 예측 워커 통합 · API 설계·구현·QA (2개) | [`docs/7일차_폐렴예측_API_설계.md`](./docs/7일차_폐렴예측_API_설계.md), [`docs/7일차_폐렴예측_API_테스트.md`](./docs/7일차_폐렴예측_API_테스트.md) | PR #33 ~ #40 |
| **8일차** | 전체 20개 Endpoint 프론트엔드 실화면 검증 & 코드 실행 순서 정리 | [`docs/8일차_앱_실행화면.md`](./docs/8일차_앱_실행화면.md), [`docs/8일차_앱_실행화면_그리고_코드실행순서.md`](./docs/8일차_앱_실행화면_그리고_코드실행순서.md) | PR #41 ~ #42 |
| **부록** | 수업 기간(12/01~12/09) 핵심 기술 총정리 | [`docs/20261201_20261209_수업정리.md`](./docs/20261201_20261209_수업정리.md) | PR #43 |

---

## 3. 프로젝트 진행 10단계 총 정리

### Step 1. Team Rule 정의

- **진행 방식**: 프로젝트 착수 첫날, 코드 작성보다 먼저 3조의 소통 방식과 집중 협업 시간을 문서([`docs/1일차_team_rules.md`](./docs/1일차_team_rules.md))로 합의하고 저장소에 공유했습니다.
- **수립한 핵심 규칙**:
  1. **코어 타임 고정**: 수업 직후 `15:20 ~ 17:00`, Zep 공간에 모여 실시간 작업 분배 및 PR 리뷰 진행
  2. **쿠션어 사용**: 이슈·충돌 상황에서도 감정을 절제하고 서로를 배려하는 부드러운 언어 유지
  3. **적극적 회의 참여**: 회의 시 마이크를 켜고 의문점이나 블로커를 숨기지 않고 즉시 공유
- **배운 점**: 코어 타임에 모두가 모여 **선행 Base 브랜치 머지 → 병렬 개발 → PR 리뷰** 사이클을 맞춘 덕분에, 짧은 일일 과제 일정을 매일 빠짐없이 완주할 수 있었습니다.

---

### Step 2. 사용자 요구사항 정의 및 해석

- **진행 방식**: 이번 과제에서는 도메인별 사용자 요구사항 정의서(5일차 User, 6일차 환자·진료기록, 7일차 AI 폐렴 예측)가 제공되었으나, 단순히 문서를 읽는 데 그치지 않고 **이미 제공된 프론트엔드 코드(`static/apis.js`, `static/pages.js`, `static/app.js`)와 1:1 교차 대조**하며 모호한 부분을 먼저 확정했습니다.
- **요구사항 분석에서 도출한 핵심 계약**:
  - **기능 요구사항 (`REQ-*`)**: 총 19개 기능 ID (`REQ-USER-001~009`, `REQ-PTNT-001~005`, `REQ-MDR-001~003`, `REQ-PRED-001~002`)를 20개 REST 엔드포인트로 매핑
  - **비기능 요구사항 (`NFR-*`)**:
    - `NFR-USER-001`: JWT Access 30분 / Refresh 7일(HttpOnly Cookie), Payload 최소 식별 정보(`user_id`)만 저장
    - `NFR-USER-003` / `NFR-PTNT-001` / `NFR-MDR-001` / `NFR-PRED-002`: 모든 API 응답 3초 이내
    - `NFR-PRED-001`: AI 모델 Recall ≥ 0.90~0.95, Accuracy ≥ 0.80~0.90 충족
  - **프론트-백엔드 필드 값 일치 확인**: DB Enum(`DEV`, `MEDICAL`, `RESEARCH` / `M`, `F`)과 프론트엔드 요청·응답 문자열(`developer`, `medical team`, `researcher` / `male`, `female`) 간 변환 규칙을 초기에 통일
- **파이널 프로젝트 적용 포인트**: 다음 프로젝트에서는 요구사항 정의서를 직접 작성할 때 **(1) 권한별 접근 매트릭스(RBAC), (2) 예외 상황별 HTTP 상태 코드, (3) 정량 성능·모델 평가 기준, (4) 프론트엔드 요청/응답 필드 규격**을 반드시 처음부터 명시합니다.

---

### Step 3. API 명세서 작성

- **진행 방식**: **"구현 전 설계 선합의(Design-First)"** 원칙을 적용했습니다. 매 도메인(5·6·7일차) 코드를 한 줄도 짜기 전에 API 명세서를 작성해 `main` 브랜치에 먼저 머지(PR #14, #22, #34)한 뒤 팀원 전체가 같은 문서를 보고 개발을 시작했습니다.
- **명세서 작성 산출물**:
  - [`docs/5일차_USER_API_설계.md`](./docs/5일차_USER_API_설계.md) — Auth/User/Admin 10개 API (JWT·쿠키·RBAC·유효성 검증 규칙)
  - [`docs/6일차_환자관리_API_설계.md`](./docs/6일차_환자관리_API_설계.md) — 환자 CRUD 5개 + 진료기록·X-Ray 업로드 3개 API (`require_medical_staff` 분리, 100자 생략, Cascade 영구 삭제 규칙)
  - [`docs/7일차_폐렴예측_API_설계.md`](./docs/7일차_폐렴예측_API_설계.md) — AI 예측 수행(캐시 우선) 및 목록 조회 2개 API (워커 사양, 히트맵 저장·롤백 정책)
- **효과**: 스키마 필드명(`phone_number` vs `phone`, `xray_image_url`, `is_pneumonia`, `confidence` 백분율 변환 등)을 사전에 못 박아 둔 덕분에 여러 명이 각자 브랜치에서 작업해도 프론트엔드 연동 오류를 최소화할 수 있었습니다.

---

### Step 4. Git & GitHub Branch 전략 구성

- **진행 방식**: 2일차에 Git Flow(5종 브랜치)와 GitHub Flow(2종 브랜치)를 비교 분석([`docs/2일차_git_branch_전략.md`](./docs/2일차_git_branch_전략.md))한 뒤, 소규모·단기 집중 협업에 적합한 **GitHub Flow (`main` + 목적별 작업 브랜치 + PR 리뷰 후 병합)**를 채택했습니다.
- **브랜치 네이밍 컨벤션**:
  - `feat/<기능명>`: 신규 기능·공통 기반·모델 구현 (예: `feat/user-auth-base`, `feat/patient-list`, `feat/ai-predict`)
  - `fix/<버그명>`: 통합 QA에서 발견한 버그 수정 (예: `fix/user-password-router`, `fix/patient-update-router`, `fix/ai-analyses-list`)
  - `docs/<문서명>`: 설계서·테스트 결과서·회고 문서 (예: `docs/FastAPI_Stage7`, `docs/day7-api-test`, `docs/Docker_Stage1`)
- **우리 팀만의 충돌 최소화 핵심 전략 — "2단계 분배(Base 선병합 → 독립 파일 병렬 개발)"**:
  ```text
  [1차] 공통 기반(Base) 브랜치 작성 → PR → main 선병합
        (공통 스키마 · 권한 의존성 · 리포지토리 · DB 설정)
           │
           ▼  팀원 전원 git pull origin main 후 각자 브랜치 분기
  [2차] 팀원별 독립 파일(라우터/서비스) 병렬 개발 → PR 리뷰 → main 병합
           │
           ▼
  [3차] 통합 실행 · E2E QA → 발견된 버그 fix/* PR로 즉시 보완
  ```
- **성과**: 총 **43개 PR**을 체계적으로 운영하며 대다수 병렬 기능 PR을 충돌 없이 병합했고, `app/main.py` 라우터 등록부나 공통 서비스 파일에서 발생한 일부 충돌은 `Accept Both Changes` 원칙으로 안전하게 해결했습니다.

---

### Step 5. 프로젝트 세팅 및 DB 마이그레이션

- **진행 방식**:
  1. **템플릿 구조 완전 분석 (3일차, PR #1~#5)**: 5개 영역(디렉터리 구조, 핵심 파일, DB 연결, ORM·Alembic, API 흐름)을 팀원이 분담해 분석하고 [`docs/3일차_프로젝트_뜯어보기.md`](./docs/3일차_프로젝트_뜯어보기.md)로 통합했습니다.
  2. **개발 환경 표준화**: `uv`와 `pyproject.toml` · `uv.lock`으로 Python 3.13+ 패키지 버전을 통일하고, 민감 설정은 `.env`(`.gitignore` 제외)와 `.env.example`로 분리했습니다.
  3. **비동기 DB 전환 및 5개 테이블 마이그레이션 (4일차, PR #6~#13)**:
     - 로컬 개발 접근성을 위해 `feat/db-sqlite-setup`(#10)에서 `sqlite+aiosqlite:///./ai_health.db` 비동기 연결과 공통 Enum(`app/models/enums.py`)을 먼저 병합
     - 5개 모델(`users`, `patients`, `medical_records`, `xray_images`, `ai_analysis_results`)을 독립 브랜치(`feat/model-*`)로 병렬 구현·병합 후 `feat/db-migration`(#13)에서 `app/models/__init__.py` 등록 및 Alembic 마이그레이션(`alembic/versions/4d6b7f125c09_init_tables.py`) 적용 완료([`docs/4일차_db_migration.md`](./docs/4일차_db_migration.md))

---

### Step 6. API 및 AI 워커 코드 작성 후 Branch 전략을 통한 코드 병합

도메인별 일차에 맞춰 **공통 기반 선병합 → 병렬 기능 PR → 통합 수정** 사이클로 전체 20개 API와 AI 워커를 완성했습니다.

| 도메인 (일차) | 1차 공통 Base PR | 2차 병렬 기능 PR | 3차 QA 보완 PR |
|---|---|---|---|
| **DB 모델 (4일차)** | `feat/db-sqlite-setup` (#10) | `feat/model-patient` (#6), `user` (#7), `ai-analysis` (#9), `medical-record` (#11), `xray-image` (#12) | `feat/db-migration` (#13) |
| **User · Admin (5일차)** | `feat/user-auth-base` (#15) | `feat/admin-users` (#16), `user-me` (#17), `user-password` (#18), `user-update` (#19), `user-auth` (#20) | `fix/user-password-router` (#21) |
| **Patient · Record (6일차)** | `feat/patient-base` (#23) | `feat/patient-detail` (#24), `patient-update` (#25/#29), `medical-record-core` (#26), `patient-list` (#27), `patient-create` (#30) | `fix/patient-update-router` (#31) |
| **AI Worker · Predict (7일차)** | `feat/ai-model` (#33), `feat/ai-base` (#35) | `feat/ai-analyses-list` (#36), `feat/ai-predict` (#37), `feat/ai-realtime-predict` (#38, 평가·히트맵 정리) | `fix/ai-analyses-list` (#39) |
| **E2E 연동 정리 (8일차)** | — | `docs/Docker_Stage1` (#41, #42 — 탈퇴 후 로그아웃 수정 포함) | `docs/study-summary-...` (#43) |

- **AI 워커(`worker/model.py`, PR #33) 핵심 구현**:
  - `worker/models/`에 경량 3종 백본 가중치(`resnet18`, `densenet121`, `efficientnet_b0`, 총 85.35 MB) 배치
  - EXIF 보정 → 레터박스 크롭·음영 반전 보정 → 대비 스트레칭 → `256×256` 4-View TTA 추론 → `DEFAULT_THRESHOLD = 0.55` 판정 및 CAM 히트맵 생성
  - 5-Fold OOF(5,213장) 기준 **Accuracy `97.20%`**, **Balanced Accuracy `0.9738`**, **ROC-AUC `0.99699`** 달성 (`NFR-PRED-001` 충족)

---

### Step 7. 아키텍처 설계 및 적용

3일차에 분석한 디렉터리 구조를 실제 코드에 일관되게 적용해 **관심사 분리(Separation of Concerns)**와 **AI 추론 성능 최적화**를 동시에 달성했습니다.

```text
[Browser SPA (static/)]
  index.html ──▶ app.js(라우팅·인증가드) ──▶ pages.js(렌더링·이벤트) ──▶ apis.js(Bearer·401 자동 refresh)
                                                                              │ HTTP (/api/v1/*)
                                                                              ▼
[FastAPI Server (app/main.py — lifespan AI 모델 사전 적재, /static · /media 마운트)]
  ├── app/apis/          HTTP 라우팅 · Path/Query/Form/File 바인딩 · RBAC 의존성 주입
  ├── app/schemas/       Pydantic v2 요청 검증 · 응답 직렬화 (100자 증상 생략 · Enum 변환)
  ├── app/services/      비즈니스 로직 · 트랜잭션/파일 롤백 · AI 캐시 우선 분기
  ├── app/repositories/  SQLAlchemy AsyncSession 순수 DB CRUD 쿼리
  ├── app/models/        ORM 테이블 5종 + 관계(Cascade Delete) + Enum 정의
  ├── app/core/          config(.env) · security(JWT/bcrypt/Cookie) · dependencies(RBAC) · storage(X-Ray/Heatmap)
  └── worker/            model.py (PneumoniaPredictor 싱글턴 · asyncio.to_thread CPU 추론 격리)
```

- **적용한 핵심 설계 패턴**:
  1. **RBAC 의존성 체인 (`app/core/dependencies.py`)**: `get_current_user` → `require_staff` / `require_medical_staff` / `require_admin`으로 권한 정책 중앙화
  2. **파일-DB 정합성 롤백**: 진료기록 등록이나 AI 히트맵 저장 중 DB 오류가 발생하면 방금 디스크에 쓴 미디어 파일을 즉시 삭제(`delete_media_file`, `delete_heatmap`)해 고아 파일 방지
  3. **AI 추론 논블로킹 & 캐싱 (`app/services/ai_predict_service.py`)**: `lifespan`에서 모델을 1회만 메모리에 올리고, 추론은 `asyncio.to_thread()`로 이벤트 루프 블로킹을 방지하며, 동일 `(record_id, ai_model)` 결과가 있으면 DB 캐시를 **`11~18 ms`** 만에 즉시 반환

---

### Step 8. 도커 인프라 관련 파일 작성

- **현재 진행 현황**:
  - 저장소 루트에 기본 [`docker-compose.yml`](./docker-compose.yml) (`fastapi` 서비스 + `mysql:8.0` 서비스 + `mysql_volume` / `static_volume` / `media_volume` + `/healthcheck` 정의)과 [`app/Dockerfile`](./app/Dockerfile) 플레이스홀더가 구성되어 있습니다.
  - 본 과제 기간(1~8일차)에는 FastAPI 앱 기능 완성, AI 워커 통합, 20개 API 프론트엔드 종단 간 검증을 로컬 환경(SQLite + Uvicorn + `.venv`)에서 100% 완료하는 데 집중했으며, `app/Dockerfile` 작성 및 컨테이너 빌드 단계는 아직 착수 전입니다.
- **파이널 프로젝트 도커화 적용 절차 (체크리스트)**:
  1. **`app/Dockerfile` 작성**: Python 3.13 slim 베이스 이미지 + `uv` 기반 `pyproject.toml`/`uv.lock` 설치 + CPU 전용 PyTorch(`requirements_ai.txt`) 경량 레이어 캐싱 + `worker/models/` 포함
  2. **`.dockerignore` 구성**: `.venv`, `ai_health.db`, `.git`, `docs/images`, `__pycache__` 제외해 이미지 용량 최소화
  3. **컨테이너 볼륨·환경변수 검증**: `docker-compose.yml`에서 `.env` 주입, `media/` 영속 볼륨 마운트, `mysql` 헬스체크 완료 후 `alembic upgrade head` → `uvicorn app.main:app --host 0.0.0.0 --port 8000` 기동 확인

---

### Step 9. AWS 배포

- **현재 진행 현황**:
  - 본 저장소 단계에서는 로컬 서버(`http://127.0.0.1:8000`) 기준 전 기능 E2E 검증까지 완료했으며, 실제 AWS 클라우드 배포는 미진행 상태입니다.
- **파이널 프로젝트 AWS 배포 아키텍처 및 체크리스트**:
  1. **컴퓨팅(EC2)**: Docker + Docker Compose 설치, AI 3-백본 앙상블 메모리 상주를 고려한 적정 RAM 인스턴스 선정 및 보안 그룹(80/443, SSH 제한) 설정
  2. **데이터베이스 & 파일 스토리지**: SQLite → Amazon RDS(MySQL 8.0, `asyncmy` 드라이버) 전환, 업로드 X-Ray 및 CAM 히트맵은 EBS 영속 볼륨 또는 Amazon S3 + Presigned URL로 확장
  3. **리버스 프록시 & 보안(HTTPS)**: Nginx + Let's Encrypt SSL 적용 후 `.env`의 `COOKIE_SECURE=true` 활성화 (Refresh Token HttpOnly 쿠키 HTTPS 전송 보장) 및 `GET /healthcheck` 기반 상태 모니터링 연결

---

### Step 10. QA 진행 및 트러블슈팅

우리 팀은 단위 테스트에 머무르지 않고 **Swagger UI + 실제 Chromium 브라우저 UI + 실제 소아 흉부 X-Ray 샘플(`train_0001.png` 정상 / `train_1342.png` 폐렴) + SQLite DB · `media/` 파일 교차 검증**까지 종단 간(E2E) QA를 수행해 증빙 문서로 남겼습니다.

- **QA 검증 산출물**:
  - 6일차 환자·진료기록 통합 테스트: [`docs/6일차_환자관리_API_테스트.md`](./docs/6일차_환자관리_API_테스트.md)
  - 7일차 AI 폐렴 예측 통합 테스트: [`docs/7일차_폐렴예측_API_테스트.md`](./docs/7일차_폐렴예측_API_테스트.md) (평가 스크립트: [`scripts/evaluate_ai_model.py`](./scripts/evaluate_ai_model.py))
  - 8일차 전체 20개 Endpoint 프론트엔드 실화면 검증 (캡처 23장 + 코드 실행 순서): [`docs/8일차_앱_실행화면.md`](./docs/8일차_앱_실행화면.md), [`docs/8일차_앱_실행화면_그리고_코드실행순서.md`](./docs/8일차_앱_실행화면_그리고_코드실행순서.md)

- **QA 실측 성능 요약 (`NFR-*` 전 항목 3초 이내 충족)**:
  - 서버 기동 시 모델 3종 메모리 적재(`lifespan`): **`577 ms`**
  - 정상 X-Ray (`train_0001.png`) AI 예측: **`Negative` (`95.77%`)**, UI 왕복 `0.83 ~ 2.07 s`
  - 폐렴 X-Ray (`train_1342.png`) AI 예측 + CAM 히트맵: **`Positive` (`97.35%`)**, UI 왕복 `0.70 ~ 2.25 s`
  - 동일 진료기록 재예측 (DB 캐시 히트): **`11 ~ 18 ms`** (중복 행 0건)
  - 만료 Access Token `401` 감지 → `POST /api/v1/users/refresh (200)` → 원래 요청 자동 재시도 검증 완료

- **실제 QA 과정에서 발견하고 즉시 해결한 주요 버그 4건**:

| 발견 시점 | 브랜치 / PR | 발견된 문제 | 해결 내용 |
|---|---|---|---|
| 5일차 통합 QA | `fix/user-password-router` (#21) | 비밀번호 변경 API 라우터의 import 경로 오류 및 `main.py` 미연결 | import 경로 수정 및 `app/main.py` 라우터 등록 |
| 6일차 통합 QA | `fix/patient-update-router` (#31) | 환자 수정 API의 import·응답 스키마 불일치 및 `main.py` 미연결 | `PatientResponse` 스키마 일치화 및 `app/main.py` 연결 |
| 7일차 통합 QA | `fix/ai-analyses-list` (#39) | AI 예측 결과 목록 API의 DB 의존성·권한·응답 스키마 불일치 | `async_get_db`, `require_staff`, `list[AIAnalysisResponse]`로 정합성 통일 |
| 8일차 실화면 E2E QA | `docs/Docker_Stage1` (#41) | 회원 탈퇴(`DELETE /users/me` 204) 직후 프론트엔드가 `POST /users/logout`을 호출할 때, 삭제된 계정 조회(`get_current_user`) 실패로 `401` → `refresh(401)` → `logout()` **무한 루프** 발생 | `app/apis/auth_apis.py`의 `logout_handler`에서 `Depends(get_current_user)`를 제거해 탈퇴·만료 직후에도 쿠키를 안전히 삭제하고 `200 OK` → `/login` 정상 전환되도록 수정 |

---

## 4. 파이널 프로젝트 적용을 위한 회고 및 일정관리 체크리스트

이번 8일간의 미니 프로젝트를 통해 다음 파이널 프로젝트에서 그대로 유지할 강점과 반드시 보완할 일정을 정리했습니다.

### 잘된 점 (Keep)
- **설계서 + 공통 Base 선병합 전략**: API 명세서와 공통 스키마·의존성·리포지토리를 먼저 `main`에 합친 뒤 병렬 분배하니, 팀원 간 병합 충돌이 극적으로 줄고 코드 일관성이 높아졌습니다.
- **실화면 E2E QA 문화**: Swagger 통과에서 멈추지 않고 실제 브라우저와 실제 데이터셋으로 처음(회원가입)부터 끝(탈퇴·삭제)까지 돌려본 덕분에, 단위 테스트로는 놓치기 쉬운 **탈퇴 직후 로그아웃 401 무한 루프** 같은 실제 서비스 장애를 잡아낼 수 있었습니다.
- **단계별 문서화 습관**: 1~8일차 설계·테스트·실행 순서 문서를 꼬박꼬박 저장소에 남겨 팀 전체가 맥락을 잃지 않았습니다.

### 보완할 점 및 파이널 프로젝트 적용 계획 (Try)
- **PR 머지 전 공통 체크리스트 도입**: 병렬 PR 직후 `app/main.py` 라우터 등록 누락이나 스키마/의존성 이름 불일치로 `fix/*` PR이 3건 발생했습니다. 파이널에서는 **PR 템플릿에 "라우터 등록 / 스키마 일치 / `uvicorn` 기동 확인"** 체크 항목을 필수화합니다.
- **권한 정책의 프론트-백엔드 사전 정렬**: 요구사항상 `pending` 유저의 마이페이지 허용 여부 등 정책 세부 사항은 프론트엔드 가드(`static/app.js`)와 백엔드 의존성 간에 착수 전 합의를 끝내야 합니다.
- **초기 마일스톤에 Docker · 배포 버퍼 확보**: 기능 구현과 QA에 집중하다 보니 Docker 작성과 AWS 배포가 후반으로 밀렸습니다. 파이널 프로젝트에서는 **MVP 1차 완료 직후(중반 시점)에 Dockerfile + 배포 파이프라인을 먼저 띄우고**, 이후 기능을 점진적으로 배포하는 일정으로 관리합니다.

---

## 5. 로컬 실행 및 Alembic DB 마이그레이션 가이드

### 1. 프로젝트 클론 및 가상환경 설치

```bash
git clone https://github.com/freeviewda/Oz_codingSchool.git
cd Oz_codingSchool

# .env 파일 생성 (.env.example 참고)
cp .env.example .env

# 기본 백엔드 패키지 설치
uv sync

# AI 추론 워커(PyTorch 등) 패키지 추가 설치
uv pip install -r requirements_ai.txt
```

### 2. Alembic DB 마이그레이션

이 프로젝트는 데이터베이스 마이그레이션을 위해 Alembic을 사용합니다.

#### 마이그레이션 파일 자동 생성 (모델 `app/models/` 변경 시)
```bash
uv run alembic revision --autogenerate -m "변경 내용 설명"
```

#### 데이터베이스에 마이그레이션 반영
```bash
uv run alembic upgrade head
```

#### 이전 상태로 되돌리기 (Rollback)
```bash
uv run alembic downgrade -1
```

### 3. 로컬 서버 실행 및 접속

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- **웹 애플리케이션 (SPA)**: http://127.0.0.1:8000
- **Swagger UI (API 문서)**: http://127.0.0.1:8000/docs
- **헬스체크**: http://127.0.0.1:8000/healthcheck
