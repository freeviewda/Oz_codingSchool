# 6일차: 환자 관리 및 진료기록 API 통합 테스트 결과서

6일차 요구사항 정의서(`REQ-PTNT-001` ~ `REQ-PTNT-005`, `REQ-MDR-001` ~ `REQ-MDR-003`, `NFR-PTNT-001`, `NFR-MDR-001`)에 따라 구현된 **8개 API 전체**를 실제 로컬 FastAPI 서버(`http://127.0.0.1:8000`), 웹 프론트엔드 UI, Swagger UI, 그리고 실제 흉부 X-Ray 데이터셋(`train_0001.png`, `train_0002.png`)으로 종단 간(E2E) 테스트한 결과를 정리합니다.

---

## 1. 테스트 환경 및 요약

- **서버 주소**: `http://127.0.0.1:8000` (FastAPI + Uvicorn + 비동기 SQLite `ai_health.db`)
- **테스트 계정**: `abcd@naver.com` (`ADMIN` 권한)
- **사용 X-Ray 이미지**: `D:\rcp\x-ray\open\train\train_0001.png`, `train_0002.png` (224×224 PNG, 23,604 bytes)
- **테스트 도구**: Chromium 브라우저(`ego-browser`) 실화면 테스트 + Swagger UI + SQLite/디스크 교차 검증

### 전체 테스트 결과 요약 (8/8 API 통과)

| 요구사항 ID | 기능명 | Method & Endpoint | 테스트 시나리오 | 응답 코드 | 결과 |
|---|---|---|---|---|---|
| `REQ-PTNT-001` | 환자 정보 등록 | `POST /api/v1/patients` | 신규 환자 2명(`김철수`, `이영희`) 등록 | `201 Created` | ✅ 통과 |
| `REQ-PTNT-002` | 환자 목록 조회 | `GET /api/v1/patients` | 전체 조회 + 이름·성별·나이(45~60세) 복합 필터 | `200 OK` | ✅ 통과 |
| `REQ-PTNT-003` | 환자 상세 조회 | `GET /api/v1/patients/{patient_id}` | `김철수`(ID=2) 상세 페이지 조회 | `200 OK` | ✅ 통과 |
| `REQ-PTNT-004` | 환자 정보 수정 | `PATCH /api/v1/patients/{patient_id}` | 모달로 이름(`김철수(수정)`), 연락처(`010-9999-8888`) 수정 | `200 OK` | ✅ 통과 |
| `REQ-PTNT-005` | 환자 정보 삭제 | `DELETE /api/v1/patients/{patient_id}` | `이영희`(ID=3) 삭제 → 진료기록 + 로컬 X-Ray 파일 연쇄 삭제 | `204 No Content` | ✅ 통과 |
| `REQ-MDR-001` | 진료기록 등록 | `POST /api/v1/medical-records` | 100자 초과 증상 + `train_0001.png` 업로드·미리보기·저장 | `201 Created` | ✅ 통과 |
| `REQ-MDR-002` | 진료기록 목록 조회 | `GET /api/v1/patients/{patient_id}/medical-records` | 환자 상세 하단 목록 조회 및 증상 100자 초과 `...` 생략 확인 | `200 OK` | ✅ 통과 |
| `REQ-MDR-003` | 진료기록 상세 조회 | `GET /api/v1/medical-records/{record_id}` | 증상 전문 반환 + `/media/xrays/*.png` 정적 서빙 확인 | `200 OK` | ✅ 통과 |
| `NFR-PTNT/MDR-001` | API 성능 | 전체 8개 API | 모든 요청 1초 미만 응답 확인 (목표: 최대 3초 이내) | - | ✅ 통과 |

---

## 2. Swagger UI 전체 엔드포인트 등록 확인

`http://127.0.0.1:8000/docs`에서 6일차 환자 관리(`Patients`, 6개) 및 진료기록(`Medical Records`, 2개) 총 8개 엔드포인트가 누락 없이 등록되어 있음을 확인했습니다.

![Swagger UI 6일차 전체 엔드포인트](./images/day6/14_swagger_day6_overview.png)

---

## 3. 단계별 테스트 상세 및 캡처

### 3-1. 관리자 로그인 (`POST /api/v1/users/login` → `GET /api/v1/users/me`)

- **테스트 내용**: `http://127.0.0.1:8000/login`에서 관리자 계정(`abcd@naver.com`)으로 로그인
- **검증 결과**: `POST /api/v1/users/login` `200 OK`, `GET /api/v1/users/me` `200 OK` 후 상단 네비게이션에 `환자 관리`, `회원 관리` 메뉴가 정상 노출되며 환자 목록 페이지로 이동

![관리자 로그인 화면](./images/day6/01_login.png)

---

### 3-2. 환자 정보 등록 — `REQ-PTNT-001` (`POST /api/v1/patients`)

- **테스트 내용**: 환자 등록 화면(`/patients/create`)에서 이름(`김철수`), 나이(`52`), 연락처(`010-2222-3333`), 성별(`남성`) 입력 후 등록 (필터·삭제 테스트를 위해 `이영희`, 34세, 여성, `010-4444-5555` 추가 등록)
- **검증 결과**: `201 Created` 응답, 하이픈 제거 후 DB `patients.phone`에 숫자 저장 및 응답 `phone_number`·`gender: "male"` 정상 매핑

![환자 정보 등록 화면](./images/day6/02_patient_create.png)

---

### 3-3. 환자 목록 조회 및 검색·필터링 — `REQ-PTNT-002` (`GET /api/v1/patients`)

- **테스트 내용**:
  1. 전체 환자 목록 조회 (`테스트환자`, `김철수`, `이영희` 3명 노출 확인)
  2. 복합 조건 필터링: 이름=`김철수`, 성별=`남성`, 최소 나이=`45`, 최대 나이=`60`
- **검증 결과**: `GET /api/v1/patients?name=김철수&gender=male&min_age=45&max_age=60` `200 OK` → 조건에 일치하는 `김철수`(ID=2) 1건만 정확히 필터링됨

![전체 환자 목록 조회](./images/day6/03_patient_list_all.png)

![환자 검색 및 성별·나이 복합 필터링 결과](./images/day6/04_patient_list_filter.png)

---

### 3-4. 환자 정보 상세 조회 — `REQ-PTNT-003` (`GET /api/v1/patients/{patient_id}`)

- **테스트 내용**: 목록에서 `김철수`(ID=2)의 **[상세보기]** 버튼 클릭 (`/patients/2`)
- **검증 결과**: `200 OK` — 이름, 성별, 나이, 연락처(`010-2222-3333`) 및 하단 진료 기록 목록 섹션 정상 렌더링

![환자 정보 상세 조회 화면](./images/day6/05_patient_detail.png)

---

### 3-5. 환자 정보 수정 (Partial Update) — `REQ-PTNT-004` (`PATCH /api/v1/patients/{patient_id}`)

- **테스트 내용**: 상세 페이지 우측 상단 **[정보 수정]** 모달에서 이름을 `김철수(수정)`, 연락처를 `010-9999-8888`로 수정 후 저장
- **검증 결과**: `PATCH /api/v1/patients/2` `200 OK` → 화면 상단 환자명과 연락처가 즉시 반영됨

![환자 정보 수정 모달](./images/day6/06_patient_update_modal.png)

![환자 정보 수정 반영 결과](./images/day6/07_patient_updated.png)

---

### 3-6. 진료기록 등록 및 흉부 X-Ray 업로드·미리보기 — `REQ-MDR-001` (`POST /api/v1/medical-records`)

- **테스트 내용**: `김철수(수정)` 상세 페이지에서 **[진료 기록 등록]** 이동 후 차트 번호(`CHART-2026-0101`), 100자 초과 증상 텍스트 입력, `D:\rcp\x-ray\open\train\train_0001.png` 첨부
- **검증 결과**:
  - 업로드 직후 화면 하단에 흉부 X-Ray 미리보기 이미지 정상 출력
  - 등록 클릭 시 `POST /api/v1/medical-records` `201 Created`
  - 로컬 저장소 `media/xrays/b0588301767b4dcda5262fd52639a4f2.png` (23,604 bytes) 저장 및 `medical_records`, `xray_images` 테이블 동시 기록 확인

![진료기록 등록 및 X-Ray 미리보기](./images/day6/08_record_create_xray_preview.png)

---

### 3-7. 환자별 진료기록 목록 조회 (100자 초과 생략) — `REQ-MDR-002` (`GET /api/v1/patients/{patient_id}/medical-records`)

- **테스트 내용**: 진료기록 등록 직후 환자 상세 페이지(`/patients/2`)의 진료 기록 목록 확인
- **검증 결과**: `200 OK` — ID(`2`), 차트 번호(`CHART-2026-0101`), 등록일시와 함께 100자를 초과하는 증상 문자열이 `...`으로 정상 생략되어 표시됨

![진료기록 목록 조회 및 증상 100자 생략 확인](./images/day6/09_record_list_truncated.png)

---

### 3-8. 진료기록 상세 조회 및 X-Ray 정적 서빙 — `REQ-MDR-003` (`GET /api/v1/medical-records/{record_id}`)

- **테스트 내용**: Swagger UI에서 `Authorize` 로그인 후 `GET /api/v1/medical-records/2` 실행 및 반환된 `xray_image_url`(`/media/xrays/b0588301767b4dcda5262fd52639a4f2.png`) 직접 브라우저 접근
- **검증 결과**:
  - `GET /api/v1/medical-records/2` `200 OK` — 생략 없는 **증상 전문**과 **`xray_image_url`** 정상 반환
  - `/media/xrays/b0588301767b4dcda5262fd52639a4f2.png` 접근 시 업로드한 224×224 X-Ray PNG 이미지 정상 서빙 확인

![Swagger UI 진료기록 상세 조회 200 응답](./images/day6/10_swagger_record_detail.png)

![업로드된 X-Ray 이미지 /media/xrays 정적 서빙 확인](./images/day6/11_xray_media_served.png)

> **참고 (웹 상세 페이지 연동 확인 사항)**:
> 브라우저에서 `/medical-records/2` 웹 화면 진입 시 `GET /api/v1/medical-records/2`는 `200 OK`로 성공하지만, 프론트엔드(`static/pages.js`)가 동시에 **7일차 과제 API(`GET /api/v1/medical-records/2/analyses`, `REQ-PRED-002`)** 를 호출하여 현재 404가 발생합니다. 7일차 AI 폐렴 예측 API가 구현되면 웹 상세 페이지까지 한 번에 정상 렌더링됩니다.

---

### 3-9. 환자 정보 영구 삭제 (연관 데이터 + 로컬 파일 연쇄 삭제) — `REQ-PTNT-005` (`DELETE /api/v1/patients/{patient_id}`)

- **테스트 내용**: `이영희`(ID=3) 환자에 `train_0002.png`를 첨부한 진료기록(`CHART-2026-0102`)을 먼저 등록한 뒤, 상세 페이지에서 **[삭제]** → 경고 모달 **[확인했습니다.]** 클릭
- **검증 결과**:
  - `DELETE /api/v1/patients/3` `204 No Content`
  - 환자 목록(`/patients`)에서 `이영희` 즉시 제거 확인
  - **DB & 로컬 디스크 교차 검증**:
    - `patients`: ID=3 (`이영희`) 삭제 확인
    - `medical_records`: `CHART-2026-0102` CASCADE 삭제 확인
    - `xray_images` 및 `media/xrays/`: `train_0002.png` 사본 파일까지 DB와 로컬 디스크 양쪽에서 완전 삭제 확인 (`김철수`의 `b0588301...png`는 안전하게 유지)

![환자 삭제 확인 모달 (연관 진료기록 포함)](./images/day6/12_patient_delete_modal.png)

![환자 영구 삭제 후 목록 반영 결과](./images/day6/13_patient_delete_result.png)
