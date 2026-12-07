# 6일차: 환자 관리 및 진료기록 API 설계 명세서

사용자 요구사항 정의서(`REQ-PTNT-001` ~ `REQ-PTNT-005`, `REQ-MDR-001` ~ `REQ-MDR-003`, `NFR-PTNT-001`, `NFR-MDR-001`), DB 모델(`app/models/patient.py`, `app/models/medical_record.py`, `app/models/xray_image.py`, `app/models/enums.py`), 그리고 프론트엔드 호출 규격(`static/apis.js`, `static/pages.js`, `static/templates/patient-*.html`, `static/templates/record-*.html`)을 기준으로 **환자 관리(Patients) 및 진료기록(Medical Records) 도메인 API 전체 설계**를 정리합니다.

---

## 1. 요구사항 ↔ API 매핑 요약

공통 Prefix: `/api/v1`

| 요구사항 ID | 도메인 | 기능 요약 | Method | Endpoint | 인증 필요 | 허용 권한 |
|---|---|---|---|---|---|---|
| `REQ-PTNT-001` | 환자 관리 | 환자 정보 등록 | `POST` | `/api/v1/patients` | ✅ (Bearer) | `STAFF(MEDICAL)`, `ADMIN` |
| `REQ-PTNT-002` | 환자 관리 | 환자 목록 조회 (검색·필터) | `GET` | `/api/v1/patients` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-PTNT-003` | 환자 관리 | 환자 정보 상세 조회 | `GET` | `/api/v1/patients/{patient_id}` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-PTNT-004` | 환자 관리 | 환자 정보 수정 (Partial) | `PATCH` | `/api/v1/patients/{patient_id}` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-PTNT-005` | 환자 관리 | 환자 정보 영구 삭제 (연관 데이터 포함) | `DELETE` | `/api/v1/patients/{patient_id}` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-MDR-001` | 진료기록 | 진료기록 등록 (X-Ray 이미지 업로드) | `POST` | `/api/v1/medical-records` | ✅ (Bearer) | `STAFF(MEDICAL)`, `ADMIN` |
| `REQ-MDR-002` | 진료기록 | 환자별 진료기록 목록 조회 | `GET` | `/api/v1/patients/{patient_id}/medical-records` | ✅ (Bearer) | `STAFF`, `ADMIN` |
| `REQ-MDR-003` | 진료기록 | 진료기록 상세 조회 | `GET` | `/api/v1/medical-records/{record_id}` | ✅ (Bearer) | `STAFF`, `ADMIN` |

---

## 2. 인증·인가 및 비기능 요구사항 설계

### 2-1. 권한별 접근 제어 (RBAC)

모든 환자 관리 및 진료기록 API는 `Authorization: Bearer <access_token>` 인증이 필수이며, 승인 대기(`PENDING`) 유저는 접근할 수 없습니다(`403 Forbidden`).

| 의존성 (`app/core/dependencies.py`) | 허용 조건 | 적용 API |
|---|---|---|
| `require_staff` *(기존 구현)* | `role in (STAFF, ADMIN)` (개발진·의료진·연구진) | `REQ-PTNT-002~005`, `REQ-MDR-002~003` |
| `require_medical_staff` *(신규 추가)* | `role == ADMIN` 또는 (`role == STAFF` and `department == MEDICAL`) | `REQ-PTNT-001` (환자 등록), `REQ-MDR-001` (진료기록 등록) |

- 토큰 만료/누락/위조 시 `401 Unauthorized` 반환 → 프론트엔드(`static/apis.js`)가 `/api/v1/users/refresh`로 자동 갱신 후 재시도합니다.
- `PENDING` 유저 또는 의료진(`MEDICAL`) 외 부서가 등록 API 호출 시 `403 Forbidden` 반환합니다.

### 2-2. X-Ray 이미지 로컬 저장소 설계 (`REQ-MDR-001`)

| 항목 | 설계 기준 |
|---|---|
| **저장 위치** | 프로젝트 루트 기준 `media/xrays/` (`app/main.py`에서 `/media` 경로로 `StaticFiles` 마운트 완료) |
| **파일명 규칙** | 원본 파일명 충돌 및 경로 탐색 공격 방지를 위해 UUID 기반 생성: `{uuid4().hex}{ext}` |
| **DB 저장 URL** | `xray_images.image_url`에 `/media/xrays/{uuid4().hex}{ext}` 저장 → 프론트 `<img id="xray-img" src="...">`에서 즉시 렌더링 |
| **허용 파일 검증** | 이미지 확장자(`.jpg`, `.jpeg`, `.png`, `.webp`) 및 `Content-Type`(`image/*`) 검증, 최대 용량 제한(예: 10MB) |
| **삭제 시 정리** | 환자 삭제(`REQ-PTNT-005`) 시 DB 레코드 영구 삭제와 함께 로컬 `media/xrays/`에 저장된 실제 이미지 파일도 정리 |

### 2-3. API 성능 요구사항 (`NFR-PTNT-001`, `NFR-MDR-001`)

- **목표**: 모든 환자 관리 및 진료기록 API는 **최대 3초 이내**에 로직 처리 및 응답을 완료합니다.
- **성능 확보 방안**:
  - `AsyncSession` 기반 비동기 SQLAlchemy I/O 사용
  - `medical_records.patient_id` (`ix_medical_records_patient_id`), `xray_images.record_id` (`ix_xray_images_record_id`), `ai_analysis_results.record_id` (`ix_ai_analysis_results_record_id`) 인덱스 활용
  - 진료기록 상세 조회 시 `selectinload(MedicalRecord.xray_images)`로 N+1 쿼리 방지
  - 이미지 업로드는 스트리밍 청크 쓰기 또는 파일 크기 제한(10MB 이하)으로 I/O 지연 방지

---

## 3. DB 모델 ↔ API/프론트엔드 필드 매핑 규칙

기존 ORM 모델과 `static/pages.js` 필드명이 일부 다르므로 Pydantic 스키마 계층에서 일관되게 매핑합니다.

| 도메인 | DB 컬럼 (`app/models/`) | API / 프론트엔드 필드명 (`static/pages.js`) | 비고 |
|---|---|---|---|
| **Patient** | `patients.phone` (`String(11)`) | `phone_number` | 하이픈(`-`) 제거 후 숫자 9~11자리 검증 |
| **Patient** | `patients.gender` (`GenderEnum`: `M`, `F`) | `gender` (`"male"`, `"female"`) | 5일차 `User`와 동일한 양방향 Enum 변환 적용 (`M`/`F` 입력도 호환) |
| **MedicalRecord + XrayImage** | `xray_images.image_url` | `xray_image_url` | 진료기록 상세 응답에 대표 X-Ray 이미지 URL을 평탄화(flatten)하여 포함 |
| **MedicalRecord (목록)** | `medical_records.symptoms` (`Text`) | `symptoms` | 목록 조회(`REQ-MDR-002`) 시 100자 초과하면 `symptoms[:100] + "..."`로 생략 반환 |

---

## 4. API별 상세 명세

### 4-1. 환자 정보 등록 — `REQ-PTNT-001`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자 정보 등록 API |
| 설명 | 사내 의료인(`MEDICAL` 부서 `STAFF`) 또는 `ADMIN`이 신규 환자 정보를 등록한다. |
| 엔드포인트 | `/api/v1/patients` |
| 메서드 | `POST` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, 의료진/관리자 전용) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "name": "김환자",
    "age": 45,
    "gender": "male",
    "phone_number": "01012345678"
  }
  ```
- **필드 명세**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `name` | string | Y | 환자 이름 (1~30자) |
  | `age` | integer | Y | 환자 나이 (`0 <= age <= 150`) |
  | `gender` | string | Y | 성별 (`"male"` / `"female"`, DB에는 `M`/`F` 저장) |
  | `phone_number` | string | Y | 연락처 (숫자만 9~11자리, 하이픈 포함 입력 시 숫자만 추출 가능) |

#### 3. 응답 (Response)
- **성공 (`201 Created`)**:
  ```json
  {
    "id": 1,
    "name": "김환자",
    "age": 45,
    "gender": "male",
    "phone_number": "01012345678",
    "created_at": "2026-12-07T14:30:00",
    "updated_at": null
  }
  ```
- **실패**:
  - `401 Unauthorized`: 인증 토큰 누락·만료
  - `403 Forbidden`: `PENDING` 유저이거나 사내 의료인(`MEDICAL`)/관리자(`ADMIN`) 권한이 없는 경우
  - `422 Unprocessable Entity`: 필수 필드 누락, 나이 범위 오류, 잘못된 성별/전화번호 형식

---

### 4-2. 환자 목록 조회 — `REQ-PTNT-002`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자 목록 조회 API |
| 설명 | 로그인된 사내 직원(`STAFF`, `ADMIN`)이 환자 목록을 조회하고, 이름 검색 및 성별·나이 범위 필터링을 수행한다. |
| 엔드포인트 | `/api/v1/patients` |
| 메서드 | `GET` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Query Parameters**:
  | 쿼리 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `name` | string | N | 환자 이름 부분 일치 검색 (`Patient.name.contains(name)`) |
  | `gender` | string | N | 성별 필터 (`"male"` 또는 `"female"`) |
  | `min_age` | integer | N | 최소 나이 (`Patient.age >= min_age`, `>= 0`) |
  | `max_age` | integer | N | 최대 나이 (`Patient.age <= max_age`, `>= 0`) |

- **유효성 검증**: `min_age`와 `max_age`가 모두 주어졌을 때 `min_age > max_age`이면 `400 Bad Request` 반환.

#### 3. 응답 (Response)
- **성공 (`200 OK`)**: `list[PatientResponse]` (최신 등록순 또는 ID 오름차순 정렬)
  ```json
  [
    {
      "id": 1,
      "name": "김환자",
      "age": 45,
      "gender": "male",
      "phone_number": "01012345678",
      "created_at": "2026-12-07T14:30:00",
      "updated_at": null
    }
  ]
  ```
- **실패**:
  - `400 Bad Request`: 잘못된 성별 필터 값 또는 `min_age > max_age`
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근

---

### 4-3. 환자 정보 상세 조회 — `REQ-PTNT-003`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자 정보 상세 조회 API |
| 설명 | 특정 `patient_id`에 해당하는 환자의 상세 정보를 조회한다. |
| 엔드포인트 | `/api/v1/patients/{patient_id}` |
| 메서드 | `GET` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `patient_id` | integer | Y | 조회할 환자의 고유 ID (`>= 1`) |

#### 3. 응답 (Response)
- **성공 (`200 OK`)**:
  ```json
  {
    "id": 1,
    "name": "김환자",
    "age": 45,
    "gender": "male",
    "phone_number": "01012345678",
    "created_at": "2026-12-07T14:30:00",
    "updated_at": null
  }
  ```
- **실패**:
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근
  - `404 Not Found`: `{ "detail": "환자를 찾을 수 없습니다." }`

---

### 4-4. 환자 정보 수정 (Partial) — `REQ-PTNT-004`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자 정보 수정 API |
| 설명 | 특정 환자의 이름 및 연락처를 부분 수정(Partial Update)한다. |
| 엔드포인트 | `/api/v1/patients/{patient_id}` |
| 메서드 | `PATCH` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Path Parameters**: `patient_id` (integer, 필수)
- **Request Body** (`name`, `phone_number` 중 최소 1개 이상 전달):
  ```json
  {
    "name": "김수정",
    "phone_number": "01099998888"
  }
  ```
- **필드 명세**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `name` | string | N | 수정할 환자 이름 (1~30자) |
  | `phone_number` | string | N | 수정할 연락처 (숫자 9~11자리) |

#### 3. 응답 (Response)
- **성공 (`200 OK`)**: 수정된 `PatientResponse` 반환 (`updated_at` 갱신)
  ```json
  {
    "id": 1,
    "name": "김수정",
    "age": 45,
    "gender": "male",
    "phone_number": "01099998888",
    "created_at": "2026-12-07T14:30:00",
    "updated_at": "2026-12-07T15:10:00"
  }
  ```
- **실패**:
  - `400 Bad Request`: 수정할 항목이 하나도 전달되지 않은 경우
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근
  - `404 Not Found`: 해당 `patient_id`의 환자가 없는 경우
  - `422 Unprocessable Entity`: 이름 길이 또는 전화번호 형식 오류

---

### 4-5. 환자 정보 삭제 — `REQ-PTNT-005`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자 정보 삭제 API |
| 설명 | 환자와 연관된 모든 진료기록(`medical_records`), X-Ray 이미지(`xray_images` 및 로컬 파일), AI 분석 결과(`ai_analysis_results`)를 영구 삭제한다. |
| 엔드포인트 | `/api/v1/patients/{patient_id}` |
| 메서드 | `DELETE` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**: `patient_id` (integer, 필수)

#### 3. 처리 로직
1. `patient_id`로 환자 조회 (연관 `medical_records` 및 `xray_images` 함께 로드; 미존재 시 `404 Not Found`).
2. 삭제 대상 `xray_images`의 로컬 파일 경로 목록 수집.
3. ORM `await db.delete(patient)` 및 `await db.commit()` 실행 → `cascade="all, delete-orphan"`에 따라 `medical_records`, `xray_images`, `ai_analysis_results` 일괄 영구 삭제.
   - *(주의: SQLite는 `PRAGMA foreign_keys=ON`이 기본 비활성화이므로 ORM 계층의 관계 로드 후 삭제 또는 DB 연결 이벤트에서 `PRAGMA foreign_keys=ON` 활성화 병행)*
4. DB 커밋 성공 후 수집된 로컬 `media/xrays/` 이미지 파일 삭제 (파일이 이미 없더라도 예외 없이 안전하게 처리).

#### 4. 응답 (Response)
- **성공 (`204 No Content`)**: 응답 본문 없음 (`static/apis.js` 115라인에서 `204`일 때 `null` 반환 처리 지원)
- **실패**:
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근
  - `404 Not Found`: 대상 환자 없음

---

### 4-6. 진료기록 등록 — `REQ-MDR-001`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 진료기록 등록 API |
| 설명 | 사내 의료인(`MEDICAL` 부서 `STAFF`) 또는 `ADMIN`이 특정 환자의 진료기록과 흉부 X-Ray 이미지를 함께 등록한다. |
| 엔드포인트 | `/api/v1/medical-records` |
| 메서드 | `POST` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, 의료진/관리자 전용) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: multipart/form-data`
- **Form Data 필드** (`static/pages.js` `handleRecordCreate` 규격):
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `patient_id` | integer (Form) | Y | 대상 환자 고유 ID |
  | `chart_number` | string (Form) | Y | 진료 차트 넘버 (1~50자, 중복 불가 `UNIQUE`) |
  | `symptoms` | string (Form) | Y | 진료된 증상 내용 |
  | `xray_image` | file (`UploadFile`) | Y | 촬영된 흉부 X-Ray 이미지 파일 (`image/*`) |

#### 3. 처리 로직
1. `patient_id`에 해당하는 환자 존재 여부 확인 (없으면 `404 Not Found`).
2. `chart_number` 중복 여부 확인 (중복 시 `409 Conflict`).
3. `xray_image`의 MIME 타입(`image/*`), 확장자, 용량 검증 (실패 시 `400 Bad Request`).
4. `media/xrays/` 디렉터리 생성(없을 경우) 후 `{uuid4().hex}{ext}` 이름으로 로컬 저장소에 파일 저장.
5. 하나의 트랜잭션 내에서:
   - `medical_records` 레코드 생성 (`patient_id`, `chart_number`, `symptoms`)
   - `xray_images` 레코드 생성 (`record_id`, `uploader_id=current_user.id`, `image_url="/media/xrays/{filename}"`, `shooting_datetime=현재시각`)
   - DB 저장 실패 시 방금 저장한 로컬 이미지 파일 롤백 삭제.

#### 4. 응답 (Response)
- **성공 (`201 Created`)**:
  ```json
  {
    "id": 10,
    "patient_id": 1,
    "chart_number": "CHART-2026-0001",
    "symptoms": "3일 전부터 기침과 발열이 지속되며 흉통을 호소함.",
    "xray_image_url": "/media/xrays/a1b2c3d4e5f6478990123456789abcde.png",
    "created_at": "2026-12-07T15:00:00",
    "updated_at": null
  }
  ```
- **실패**:
  - `400 Bad Request`: 지원하지 않는 이미지 형식 또는 파일 크기 초과
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: 사내 의료인(`MEDICAL`)/관리자(`ADMIN`) 권한 없음
  - `404 Not Found`: 대상 환자를 찾을 수 없음
  - `409 Conflict`: 이미 존재하는 `chart_number`
  - `422 Unprocessable Entity`: 필수 Form 필드 또는 파일 누락

---

### 4-7. 환자별 진료기록 목록 조회 — `REQ-MDR-002`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 환자별 진료기록 목록 조회 API |
| 설명 | 특정 환자의 진료기록 목록을 최신순으로 조회한다. 증상이 100자를 초과하면 `...`으로 생략하여 반환한다. |
| 엔드포인트 | `/api/v1/patients/{patient_id}/medical-records` |
| 메서드 | `GET` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `patient_id` | integer | Y | 조회할 환자의 고유 ID |

#### 3. 처리 로직
1. `patient_id`에 해당하는 환자 존재 여부 확인 (없으면 `404 Not Found`).
2. 해당 환자의 `medical_records`를 `created_at DESC` 순으로 조회.
3. 각 항목의 `symptoms` 길이가 100자를 초과할 경우 앞 100자 뒤에 `"..."`을 붙여 반환 (`len(s) > 100` → `s[:100] + "..."`).

#### 4. 응답 (Response)
- **성공 (`200 OK`)**: `list[MedicalRecordListItemResponse]`
  ```json
  [
    {
      "id": 10,
      "chart_number": "CHART-2026-0001",
      "symptoms": "3일 전부터 기침과 발열이 지속되며 흉통을 호소함...",
      "created_at": "2026-12-07T15:00:00"
    }
  ]
  ```
- **실패**:
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근
  - `404 Not Found`: 대상 환자가 없는 경우

---

### 4-8. 진료기록 상세 조회 — `REQ-MDR-003`

#### 1. API 개요
| 항목 | 내용 |
|---|---|
| API 이름 | 진료기록 상세 조회 API |
| 설명 | 특정 진료기록의 전체 증상 내용과 연결된 흉부 X-Ray 이미지 URL을 포함한 상세 정보를 조회한다. |
| 엔드포인트 | `/api/v1/medical-records/{record_id}` |
| 메서드 | `GET` |
| 인증 필요 여부 | `Y` (`Authorization: Bearer <access_token>`, `STAFF`/`ADMIN`) |

#### 2. 요청 (Request)
- **Headers**: `Authorization: Bearer <access_token>`
- **Path Parameters**:
  | 파라미터명 | 타입 | 필수 | 설명 |
  |---|---|---|---|
  | `record_id` | integer | Y | 조회할 진료기록 고유 ID |

#### 3. 처리 로직
1. `record_id`로 `MedicalRecord` 조회 (`selectinload(MedicalRecord.xray_images)`로 X-Ray 이미지 함께 로드).
2. 미존재 시 `404 Not Found`.
3. `symptoms` 전문(생략 없음)과 가장 최근 `xray_images[0].image_url`을 `xray_image_url` 필드로 매핑하여 반환 (`patient_id`는 프론트엔드 "진료 목록으로" 이동 버튼에 필요하므로 함께 포함).

#### 4. 응답 (Response)
- **성공 (`200 OK`)**:
  ```json
  {
    "id": 10,
    "patient_id": 1,
    "chart_number": "CHART-2026-0001",
    "symptoms": "3일 전부터 기침과 발열이 지속되며 흉통을 호소함. 청진 시 우측 하엽에서 수포음이 관찰되어 흉부 X-Ray 촬영을 진행함.",
    "xray_image_url": "/media/xrays/a1b2c3d4e5f6478990123456789abcde.png",
    "created_at": "2026-12-07T15:00:00",
    "updated_at": null
  }
  ```
- **실패**:
  - `401 Unauthorized`: 인증 실패
  - `403 Forbidden`: `PENDING` 권한 접근
  - `404 Not Found`: `{ "detail": "진료 기록을 찾을 수 없습니다." }`

---

## 5. 계층별 구현 파일 구조 및 협업 분배 가이드

5일차 User 도메인과 동일한 4계층 구조(`apis / services / repositories / schemas`)를 유지합니다.

```text
app/
├── core/
│   ├── dependencies.py                  # require_medical_staff 의존성 추가
│   └── file_storage.py                  # X-Ray 이미지 검증·로컬 저장(media/xrays/)·삭제 유틸
├── schemas/
│   ├── patient_schema.py                # PatientCreateRequest, PatientUpdateRequest, PatientResponse
│   └── medical_record_schema.py         # MedicalRecordListItemResponse, MedicalRecordDetailResponse
├── repositories/
│   ├── patient_repository.py            # create, get_by_id, get_list(검색/필터), update, delete
│   └── medical_record_repository.py     # create_with_xray, get_by_patient_id, get_by_id, get_by_chart_number
├── services/
│   ├── patient_service.py               # 환자 등록·조회·수정·삭제(로컬 파일 정리 포함) 비즈니스 로직
│   └── medical_record_service.py        # 진료기록 등록(이미지 저장+트랜잭션)·목록(100자 생략)·상세 조회 로직
├── apis/
│   ├── patient_apis.py                  # /api/v1/patients/* (환자 CRUD + 환자별 진료기록 목록)
│   └── medical_record_apis.py           # /api/v1/medical-records/* (진료기록 등록·상세 조회)
└── main.py                              # patient_router, medical_record_router 등록
```

### 팀원 간 충돌 최소화 분배 예시
1. **공통 베이스 먼저 머지 (`feat/patient-base`)**: `require_medical_staff`, `file_storage.py`, 스키마·리포지토리 기본 뼈대
2. **도메인/API 단위 병렬 PR → `main` 머지**:
   - **환자 등록/목록/상세 (`REQ-PTNT-001~003`)**: `POST/GET /api/v1/patients`, `GET /api/v1/patients/{patient_id}`
   - **환자 수정/삭제 (`REQ-PTNT-004~005`)**: `PATCH/DELETE /api/v1/patients/{patient_id}`
   - **진료기록 등록/목록/상세 (`REQ-MDR-001~003`)**: `POST /api/v1/medical-records`, `GET /api/v1/patients/{patient_id}/medical-records`, `GET /api/v1/medical-records/{record_id}`
