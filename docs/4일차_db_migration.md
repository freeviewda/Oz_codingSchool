# 4일차: SQLAlchemy 모델 통합 및 Alembic DB 마이그레이션

비동기 SQLite 설정(`databases.py`), 공통 Enum(`enums.py`), 그리고 5개의 SQLAlchemy ORM 모델을 `main` 브랜치에 병합한 뒤, Alembic으로 마이그레이션 파일을 자동 생성하고 실제 SQLite 데이터베이스(`ai_health.db`)에 테이블을 반영한 전체 작업 과정을 정리합니다.

---

## 전체 작업 흐름 요약

| 단계 | 작업 내용 | 브랜치 |
|---|---|---|
| 1단계 | 공통 DB 설정 및 Enum 먼저 `main` 머지 | `feat/db-sqlite-setup` → `main` |
| 2단계 | 5개 모델 브랜치 각각 PR 생성 및 `main` 머지 | `feat/model-*` → `main` |
| 3단계 | 로컬 `main` 최신화 및 마이그레이션 브랜치 생성 | `feat/db-migration` |
| 4단계 | `app/models/__init__.py` 등록 및 Alembic 마이그레이션 실행 | `feat/db-migration` |
| 5단계 | DB Viewer 및 `sqlite3` CLI로 테이블 스키마 검증·캡처 | `feat/db-migration` |
| 6단계 | `docs/4일차_db_migration.md` 작성 및 이미지 첨부 | `feat/db-migration` |
| 7단계 | 필요한 파일만 선별 커밋 후 Push → PR → `main` 머지 | `feat/db-migration` → `main` |

---

## 1단계. 베이스 브랜치 먼저 Push → PR → `main` 머지

공통 SQLite 설정(`app/core/db/databases.py`)과 Enum(`app/models/enums.py`)을 먼저 `main`에 합쳐야, 뒤이어 올릴 5개 모델 PR의 변경 내역(Diff)에 각 모델 파일 1개씩만 깔끔하게 표시됩니다.

```powershell
git push -u origin feat/db-sqlite-setup
```

- GitHub에서 `feat/db-sqlite-setup` → `main` PR 생성 (#10) → 리뷰 후 Merge 완료
- 비동기 SQLite 연결 주소 설정: `sqlite+aiosqlite:///./ai_health.db`

---

## 2단계. 5개 모델 브랜치 Push → PR 5개 생성 → 리뷰 & `main` 머지

```powershell
git push -u origin feat/model-user feat/model-patient feat/model-medical-record feat/model-ai-analysis feat/model-xray-image
```

각 모델이 독립된 파일에 작성되어 있어 **Merge 충돌 0건**으로 모든 PR이 `main`에 병합되었습니다.

| 브랜치 | 모델 파일 | 테이블명 | PR |
|---|---|---|---|
| `feat/model-user` | `app/models/user.py` | `users` | #7 |
| `feat/model-patient` | `app/models/patient.py` | `patients` | #6 |
| `feat/model-medical-record` | `app/models/medical_record.py` | `medical_records` | #11 |
| `feat/model-ai-analysis` | `app/models/ai_analysis_result.py` | `ai_analysis_results` | #9 |
| `feat/model-xray-image` | `app/models/xray_image.py` | `xray_images` | #12 |

---

## 3단계. 로컬 `main` 최신화 & 마이그레이션용 브랜치 생성

5개 모델 PR이 모두 머지된 후, 로컬 `main`을 최신화하고 마이그레이션 작업을 위한 새 브랜치를 생성했습니다.

```powershell
git switch main
git pull origin main
git switch -c feat/db-migration
```

이 시점에 `app/models/` 폴더에 `enums.py`와 5개 모델 파일이 모두 모이게 됩니다.

---

## 4단계. `app/models/__init__.py` 등록 & Alembic 마이그레이션 실행

### 1) `app/models/__init__.py`에 5개 모델 등록

`alembic/env.py`에서 `from app import models`를 통해 `Base.metadata`가 5개 테이블을 모두 인식할 수 있도록 모든 모델을 import합니다.

```python
from app.models.user import User
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.ai_analysis_result import AIAnalysisResult
from app.models.xray_image import XrayImage

__all__ = [
    "User",
    "Patient",
    "MedicalRecord",
    "AIAnalysisResult",
    "XrayImage",
]
```

### 2) 가상환경 준비 및 Alembic 마이그레이션 실행

가상환경(`.venv`) 활성화 후 필수 패키지(`alembic`, `sqlalchemy[asyncio]`, `aiosqlite`)를 설치하고, 마이그레이션 파일 생성 및 DB 적용을 순서대로 실행했습니다.

```powershell
# 가상환경 활성화 및 패키지 설치
.\.venv\Scripts\Activate.ps1
pip install alembic "sqlalchemy[asyncio]" aiosqlite

# ① 마이그레이션 파일 자동 생성 (alembic/versions/ 안에 새 .py 파일 생성)
alembic revision --autogenerate -m "init tables"

# ② 실제 SQLite DB(ai_health.db)에 5개 테이블 생성 적용
alembic upgrade head
```

### 3) 생성 결과 확인

- 마이그레이션 스크립트 생성 완료: `alembic/versions/4d6b7f125c09_init_tables.py`
- SQLite DB 파일 생성 완료: `ai_health.db` (`alembic_version` = `4d6b7f125c09`)

---

## 5단계. DB 스키마 및 테이블 생성 확인

### 1) SQLite Viewer로 테이블 목록 확인

`ai_health.db`에 5개 모델 테이블과 `alembic_version`까지 총 6개 테이블이 정상 생성된 것을 확인했습니다.

![SQLite Viewer 테이블 확인](./images/db_viewer_tables.png)

### 2) 터미널(`sqlite3`)에서 전체 스키마(`.schema`) 확인

PowerShell에서 `sqlite3 ai_health.db ".schema"` 명령어를 실행해 각 테이블의 컬럼 타입, `PRIMARY KEY`, `UNIQUE`, `INDEX`, `FOREIGN KEY` 제약조건이 의도대로 생성되었는지 검증했습니다.

![sqlite3 전체 스키마 확인](./images/db_schema_terminal.jpg)

### 3) 생성된 테이블 요약

| 테이블명 | 주요 컬럼 | 주요 제약조건 / 관계 |
|---|---|---|
| `users` | `id`, `email`, `hashed_password`, `name`, `phone_number`, `gender`, `department`, `role`, `is_active`, `created_at`, `updated_at` | `email` UNIQUE INDEX, `phone_number` UNIQUE |
| `patients` | `id`, `name`, `age`, `gender`, `phone`, `created_at`, `updated_at` | `id` PK |
| `medical_records` | `id`, `patient_id`, `chart_number`, `symptoms`, `created_at`, `updated_at` | `patient_id` → `patients(id)` (`ON DELETE CASCADE`), `chart_number` UNIQUE |
| `ai_analysis_results` | `id`, `record_id`, `is_pneumonia`, `confidence`, `heatmap_url`, `ai_model`, `created_at`, `updated_at` | `record_id` → `medical_records(id)` (`ON DELETE CASCADE`) |
| `xray_images` | `id`, `record_id`, `uploader_id`, `image_url`, `shooting_datetime`, `created_at` | `record_id` → `medical_records(id)` (`ON DELETE CASCADE`), `uploader_id` → `users(id)` (`ON DELETE SET NULL`) |
| `alembic_version` | `version_num` | 현재 리비전 `4d6b7f125c09` 기록 |

---

## 6단계. 마이그레이션 + 4일차 문서 커밋 → Push → PR

> **주의**: 로컬에 생성된 `ai_health.db` 파일은 바이너리 DB 파일이므로 `git add .` 대신 아래처럼 추적할 파일만 정확히 지정하여 커밋합니다.

```powershell
git add app/models/__init__.py alembic/versions/ docs/4일차_db_migration.md docs/images/
git commit -m "feat: 5개 모델 Alembic 마이그레이션 및 4일차 문서 작성"
git push -u origin feat/db-migration
```

이후 GitHub에서 `feat/db-migration` → `main` PR을 생성하고 리뷰 후 머지하여 4일차 작업을 마무리합니다.
