# 5일차: User API 설계 명세서

사용자 요구사항 정의서(`REQ-USER-001` ~ `REQ-USER-009`, `NFR-USER-001` ~ `NFR-USER-003`), DB 모델(`app/models/user.py`, `app/models/enums.py`), 그리고 프론트엔드 호출 규격(`static/apis.js`, `static/app.js`, `static/pages.js`)을 기준으로 **User / Admin 도메인 API 전체 설계**를 정리합니다.

---

## 1. 요구사항 ↔ API 매핑 요약

공통 Prefix: `/api/v1`

| 요구사항 ID | 기능 요약 | Method | Endpoint | 인증 필요 | 허용 권한 |
|---|---|---|---|---|---|
| `REQ-USER-001` | 회원가입 | `POST` | `/api/v1/users/signup` | ❌ | 전체 |
| `REQ-USER-002` | 로그인 | `POST` | `/api/v1/users/login` | ❌ | 전체 |
| `NFR-USER-001` | Access Token 재발급 | `POST` | `/api/v1/users/refresh` | Cookie (Refresh) | 로그인 유저 |
| `REQ-USER-003` | 로그아웃 | `POST` | `/api/v1/users/logout` | ✅ (Bearer) | 전체 로그인 유저 |
| `REQ-USER-004` | 전체 회원 목록 조회·검색 | `GET` | `/api/v1/admin/users` | ✅ (Bearer) | `ADMIN` |
| `REQ-USER-005` | 회원 권한 변경 | `PATCH` | `/api/v1/admin/users/role` | ✅ (Bearer) | `ADMIN` |
| `REQ-USER-006` | 마이페이지(내 정보) 조회 | `GET` | `/api/v1/users/me` | ✅ (Bearer) | `PENDING`, `STAFF`, `ADMIN` |
| `REQ-USER-007` | 내 정보 수정 (Partial) | `PATCH` | `/api/v1/users/me` | ✅ (Bearer) | `PENDING`, `STAFF`, `ADMIN` |
| `REQ-USER-008` | 비밀번호 변경 | `PATCH` | `/api/v1/users/me/password` | ✅ (Bearer) | `PENDING`, `STAFF`, `ADMIN` |
| `REQ-USER-009` | 회원 탈퇴 (DB 즉시 삭제) | `DELETE` | `/api/v1/users/me` | ✅ (Bearer) | `PENDING`, `STAFF`, `ADMIN` |

---

## 2. 인증·인가 및 비기능 요구사항 설계

### 2-1. JWT 인증/인가 (`NFR-USER-001`)

| 항목 | 설계 기준 |
|---|---|
| **Access Token** | 만료 **30분**, 로그인/리프레시 응답 JSON Body(`access_token`)로 반환, 요청 시 `Authorization: Bearer <token>` 헤더 사용 |
| **Refresh Token** | 만료 **7일**, 클라이언트 JS 접근 불가하도록 **`HttpOnly` Cookie** (`refresh_token`, `samesite="lax"`, `path="/api/v1/users"`)로 전달 |
| **JWT Payload** | 최소 식별 정보인 **`user_id`**(및 표준 만료 시각 `exp`, 토큰 구분용 `type` 선택)만 저장 (이메일·역할 등 민감/가변 정보 미저장 → 매 요청 시 `user_id`로 DB에서 최신 `role`·`is_active` 조회) |
| **토큰 만료 흐름** | Access 만료(`401`) → 프론트(`static/apis.js`)가 자동으로 `POST /api/v1/users/refresh` 호출 → Refresh 유효 시 새 Access 발급 / Refresh 만료 시 `401` 반환 후 로그아웃·재로그인 유도 |

```text
[Client] ── POST /api/v1/users/login (FormData: username, password) ──▶ [FastAPI]
[Client] ◀── 200 OK: { access_token, token_type: "bearer" }
             + Set-Cookie: refresh_token=<JWT>; HttpOnly; Max-Age=604800 ── [FastAPI]

[Client] ── GET /api/v1/users/me (Authorization: Bearer <access>) ───▶ [FastAPI]
            └─ 만료 시 401 반환
[Client] ── POST /api/v1/users/refresh (Cookie: refresh_token) ──────▶ [FastAPI]
[Client] ◀── 200 OK: { access_token, token_type: "bearer" } ─────────── [FastAPI]
```

### 2-2. 권한별 접근 제어 (RBAC)

| 역할 (`RoleEnum`) | 프론트 값 | 설명 및 접근 범위 |
|---|---|---|
| `PENDING` | `pending` | 가입 직후 기본값. **마이페이지(`/users/me*`) 및 로그아웃만 허용**, 환자·진료·AI·관리자 API 접근 시 `403 Forbidden` |
| `STAFF` | `staff` | 내부 직원. 마이페이지 + 흉부 X-ray/환자/진료기록/AI 예측 API 접근 허용 |
| `ADMIN` | `admin` | 시스템 관리자. 위 권한 + `/api/v1/admin/*` 회원 관리 API 접근 허용 |

### 2-3. 비밀번호 정책 및 비기능 요구사항 (`NFR-USER-002`, `NFR-USER-003`)

- **비밀번호 규칙** (`static/apis.js`, `static/pages.js` 기준):
  - **대문자, 소문자, 숫자, 특수문자를 각 1개 이상 포함한 8자리 이상**
  - 위반 시 `400` 또는 `422` 응답 메시지: `"비밀번호는 대소문자, 특수문자, 숫자를 각 1개씩 포함한 8자리 이상이어야 합니다."`
  - DB 저장 시 평문 저장 금지 → 단방향 해싱(`bcrypt` / `pwdlib`) 후 `users.hashed_password`에 저장
- **`NFR-USER-002` (비밀번호 입력 보안)**:
  - 프론트엔드 로그인(`login.html`), 회원가입(`signup.html`), 비밀번호 변경(`my-page.html`)의 모든 `<input type="password">`에 마스킹 처리 + 비밀번호 보기/숨기기 토글 아이콘 적용
- **`NFR-USER-003` (API 성능 — 최대 3초 이내 응답)**:
  - `AsyncSession` 비동기 DB I/O 사용
  - `users.email` 인덱스(`ix_users_email`) 및 `users.phone_number` 유니크 제약 활용
  - 해싱 cost factor를 표준 기본값(bcrypt rounds=12, 약 100~250ms)으로 유지하여 보안과 3초 이내 응답을 동시에 충족

---

## 3. DB Enum ↔ 프론트엔드 값 매핑 규칙

`app/models/enums.py`의 DB 저장 값과 `static/` 템플릿·JS 값이 다르므로 Pydantic 스키마 계층에서 양방향 변환합니다.

| 구분 | DB Enum (`enums.py`) | 프론트엔드 (`static/*.html`, `pages.js`) |
|---|---|---|
| **성별 (`GenderEnum`)** | `M`, `F` | `male`, `female` |
| **부서 (`DepartmentEnum`)** | `DEV`, `MEDICAL`, `RESEARCH` | `developer`, `medical team`, `researcher` |
| **권한 (`RoleEnum`)** | `PENDING`, `STAFF`, `ADMIN` | `pending`, `staff`, `admin` |

---

## 4. API별 상세 명세

### 4-1. 회원가입 — `REQ-USER-001`
- **Endpoint**: `POST /api/v1/users/signup`
- **Request Body** (`application/json`):
  ```json
  {
    "email": "doctor@clinic.kr",
    "password": "Password1!",
    "name": "홍길동",
    "department": "medical team",
    "gender": "male",
    "phone_number": "01012345678"
  }
  ```
- **처리 로직**:
  1. 이메일 형식·비밀번호 규칙·전화번호(숫자 9~11자리) 검증
  2. `email` 및 `phone_number` 중복 검사 (중복 시 `409 Conflict`)
  3. 비밀번호 해싱 후 `role=RoleEnum.PENDING`, `is_active=True`로 `users` 테이블에 저장
- **Response** (`201 Created`):
  ```json
  {
    "id": 1,
    "email": "doctor@clinic.kr",
    "name": "홍길동",
    "department": "medical team",
    "gender": "male",
    "phone_number": "01012345678",
    "role": "pending",
    "is_active": true,
    "created_at": "2026-12-04T15:00:00"
  }
  ```
- **에러 코드**: `400`/`422` (유효성 검증 실패), `409` (이메일 또는 전화번호 중복)

---

### 4-2. 로그인 — `REQ-USER-002`, `NFR-USER-001`
- **Endpoint**: `POST /api/v1/users/login`
- **Request Body** (`multipart/form-data` 또는 `application/x-www-form-urlencoded`, FastAPI `OAuth2PasswordRequestForm` 규격):
  - `username`: 가입된 이메일
  - `password`: 비밀번호
- **처리 로직**:
  1. `username`(이메일)으로 유저 조회
  2. 유저 미존재 / `is_active == False` / 해싱 비밀번호 불일치 시 `401 Unauthorized`
  3. `user_id`를 담은 Access Token(30분) + Refresh Token(7일) 생성
  4. Refresh Token을 `HttpOnly` 쿠키(`refresh_token`)로 설정하고 Access Token을 JSON 반환
- **Response** (`200 OK`):
  - Header: `Set-Cookie: refresh_token=<JWT>; HttpOnly; SameSite=Lax; Max-Age=604800; Path=/api/v1/users`
  - Body:
    ```json
    {
      "access_token": "<JWT>",
      "token_type": "bearer"
    }
    ```
- **에러 코드**: `401` (이메일 또는 비밀번호 불일치)

---

### 4-3. 토큰 갱신 — `NFR-USER-001`
- **Endpoint**: `POST /api/v1/users/refresh`
- **Request**: Cookie `refresh_token`
- **처리 로직**:
  1. 쿠키에서 `refresh_token` 추출 (없거나 서명 오류·만료 시 `401 Unauthorized`)
  2. payload의 `user_id`로 유저 존재·활성 여부 확인 (없으면 `401`)
  3. 새로운 Access Token(30분) 발급 반환
- **Response** (`200 OK`):
  ```json
  {
    "access_token": "<NEW_JWT>",
    "token_type": "bearer"
  }
  ```
- **에러 코드**: `401` (리프레시 토큰 누락/위조/만료)

---

### 4-4. 로그아웃 — `REQ-USER-003`
- **Endpoint**: `POST /api/v1/users/logout`
- **Headers**: `Authorization: Bearer <access_token>`
- **처리 로직**:
  - `refresh_token` 쿠키 삭제 (`response.delete_cookie("refresh_token", path="/api/v1/users")`)
- **Response** (`200 OK`):
  ```json
  {
    "message": "로그아웃되었습니다."
  }
  ```

---

### 4-5. 마이페이지 조회 — `REQ-USER-006`
- **Endpoint**: `GET /api/v1/users/me`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response** (`200 OK`):
  ```json
  {
    "id": 1,
    "email": "doctor@clinic.kr",
    "name": "홍길동",
    "department": "medical team",
    "gender": "male",
    "phone_number": "01012345678",
    "role": "pending",
    "is_active": true,
    "created_at": "2026-12-04T15:00:00",
    "updated_at": null
  }
  ```
- **에러 코드**: `401` (미인증 또는 토큰 만료)

---

### 4-6. 내 정보 수정 (Partial) — `REQ-USER-007`
- **Endpoint**: `PATCH /api/v1/users/me`
- **Headers**: `Authorization: Bearer <access_token>`
- **Request Body** (둘 중 하나만 보내도 가능 — Partial Update):
  ```json
  {
    "department": "researcher",
    "phone_number": "01098765432"
  }
  ```
- **처리 로직**:
  1. 전달된 필드(`department`, `phone_number`)만 선택적으로 갱신
  2. `phone_number` 변경 시 다른 유저와 중복되면 `409 Conflict`
- **Response** (`200 OK`): 수정된 `UserResponse` 반환
- **에러 코드**: `400`/`422` (형식 오류), `401` (미인증), `409` (전화번호 중복)

---

### 4-7. 비밀번호 변경 — `REQ-USER-008`
- **Endpoint**: `PATCH /api/v1/users/me/password`
- **Headers**: `Authorization: Bearer <access_token>`
- **Request Body** (`static/pages.js` 기준):
  ```json
  {
    "current_password": "Password1!",
    "new_password": "NewPassword2@"
  }
  ```
- **처리 로직**:
  1. `current_password`가 DB의 `hashed_password`와 일치하는지 검증 (불일치 시 `400 Bad Request`)
  2. `new_password` 복잡도 규칙 검증 및 기존 비밀번호와 동일 여부 확인
  3. `new_password` 해싱 후 DB 업데이트
- **Response** (`200 OK`):
  ```json
  {
    "message": "비밀번호가 변경되었습니다."
  }
  ```
- **에러 코드**: `400` (현재 비밀번호 불일치 또는 새 비밀번호 규칙 위반), `401` (미인증)

---

### 4-8. 회원 탈퇴 — `REQ-USER-009`
- **Endpoint**: `DELETE /api/v1/users/me`
- **Headers**: `Authorization: Bearer <access_token>`
- **처리 로직**:
  1. DB `users` 테이블에서 현재 유저 레코드 즉시 삭제 (`await db.delete(current_user)`)
     - 연관된 `xray_images.uploader_id`는 모델 FK(`ondelete="SET NULL"`) 정책에 따라 안전하게 처리
  2. `refresh_token` 쿠키 삭제
- **Response** (`204 No Content`)
- **에러 코드**: `401` (미인증)

---

### 4-9. 전체 회원 목록 조회 (관리자 전용) — `REQ-USER-004`
- **Endpoint**: `GET /api/v1/admin/users`
- **Headers**: `Authorization: Bearer <access_token>` (`ADMIN` 권한 필수)
- **Query Parameters**:
  - `query` (optional): 이름 또는 이메일 부분 일치 검색 (`or_(User.name.contains(query), User.email.contains(query))`)
  - `department` (optional): 부서 필터 (`developer` / `medical team` / `researcher`)
- **Response** (`200 OK`): `list[AdminUserResponse]`
- **에러 코드**: `400` (잘못된 부서 값), `401` (미인증), `403` (관리자 권한 없음)

---

### 4-10. 회원 권한 변경 (관리자 전용) — `REQ-USER-005`
- **Endpoint**: `PATCH /api/v1/admin/users/role`
- **Headers**: `Authorization: Bearer <access_token>` (`ADMIN` 권한 필수)
- **Request Body** (`static/pages.js` 기준):
  ```json
  {
    "user_id": 2,
    "new_role": "staff"
  }
  ```
- **처리 로직**:
  1. 본인(`current_user.id == body.user_id`) 권한 변경 차단 (`400 Bad Request`)
  2. 대상 유저 미존재 시 `404 Not Found`
  3. 대상 유저의 `role`을 `PENDING` / `STAFF` / `ADMIN`으로 업데이트
- **Response** (`200 OK`): 변경된 `AdminUserResponse`
- **에러 코드**: `400` (본인 권한 변경 시도 또는 잘못된 권한 값), `401` (미인증), `403` (관리자 권한 없음), `404` (대상 유저 없음)

---

## 5. 계층별 구현 파일 구조 (User 도메인)

```text
app/
├── core/
│   ├── config.py             # JWT_SECRET_KEY, ALGORITHM, 만료시간(30분/7일) 설정
│   ├── security.py           # 비밀번호 해싱/검증(bcrypt), JWT 생성/디코딩
│   └── dependencies.py       # get_current_user, require_staff, require_admin (Depends)
├── schemas/
│   ├── user_schema.py        # Signup, Token, UserResponse, UpdateMe, UpdatePassword
│   └── admin_schema.py       # AdminUserResponse, AdminUpdateUserRoleRequest
├── repositories/
│   ├── user_repository.py    # get_by_id, get_by_email, get_by_phone, create, save, delete
│   └── admin_repository.py   # get_users(검색/필터), update_user_role
├── services/
│   ├── user_service.py       # 회원가입/로그인/리프레시/내정보/비번변경/탈퇴 로직
│   └── admin_service.py      # 회원 목록 조회 및 권한 변경 로직
└── apis/
    ├── user_apis.py          # /api/v1/users/* 라우터
    └── admin_apis.py         # /api/v1/admin/* 라우터 (require_admin 적용)
```
