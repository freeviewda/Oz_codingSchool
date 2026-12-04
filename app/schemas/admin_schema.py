from pydantic import BaseModel, Field, field_validator

from app.models.enums import RoleEnum
from app.schemas.user_schema import UserResponse, parse_role


# ── 관리자 회원 목록 / 권한 변경 응답 형식 ──
# REQ-USER-004의 조회 항목(ID, 이메일, 이름, 부서, 성별, 휴대폰 번호, 계정 활성화 여부)이
# 공통 UserResponse에 모두 들어 있어서 그대로 상속해서 사용
# (부서·성별·권한을 프론트 값 developer / male / staff 로 바꿔 주는 처리도 함께 상속됨)
class AdminUserResponse(UserResponse):
    pass


# ── 회원 권한 변경 요청 형식 (REQ-USER-005) ──
# 프론트(static/pages.js)가 보내는 값: { "user_id": 2, "new_role": "staff" }
class AdminUpdateUserRoleRequest(BaseModel):
    user_id: int = Field(ge=1, examples=[2])
    new_role: RoleEnum = Field(examples=["staff"])

    # "staff"처럼 소문자로 와도 DB 값 RoleEnum.STAFF 로 바꿔 줌
    # 잘못된 값("boss" 등)이면 422 에러
    @field_validator("new_role", mode="before")
    @classmethod
    def convert_role(cls, v: RoleEnum | str) -> RoleEnum:
        return parse_role(v)
