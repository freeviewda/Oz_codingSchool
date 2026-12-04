from pydantic import BaseModel, Field

from app.schemas.user_schema import UserResponse


# ── 관리자 회원 목록 / 권한 변경 응답 형식 ──
# REQ-USER-004의 조회 항목(ID, 이메일, 이름, 부서, 성별, 휴대폰 번호, 계정 활성화 여부)이
# 공통 UserResponse에 모두 들어 있어서 그대로 상속해서 사용
# (부서·성별·권한을 프론트 값 developer / male / staff 로 바꿔 주는 처리도 함께 상속됨)
class AdminUserResponse(UserResponse):
    pass


# ── 회원 권한 변경 요청 형식 (REQ-USER-005) ──
# 프론트(static/pages.js)가 보내는 값: { "user_id": 2, "new_role": "staff" }
# new_role은 문자열 그대로 받고, 권한 값 변환·검증은 서비스에서 처리
# (잘못된 권한 값일 때 설계서대로 400 Bad Request를 돌려주기 위함)
class AdminUpdateUserRoleRequest(BaseModel):
    user_id: int = Field(ge=1, examples=[2])
    new_role: str = Field(examples=["staff"])
