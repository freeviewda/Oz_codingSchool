from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import require_admin
from app.models.user import User
from app.schemas.admin_schema import AdminUpdateUserRoleRequest, AdminUserResponse
from app.services.admin_service import AdminService

# /api/v1/admin 으로 시작하는 관리자 전용 API 묶음 (Swagger에서 "Admin" 묶음으로 표시)
router = APIRouter(prefix="/api/v1/admin", tags=["Admin"])


# ── 1. 회원 목록 조회 (관리자 전용) ──  GET /api/v1/admin/users?query=홍&department=developer
@router.get(
    "/users",
    summary="전체 회원 목록 조회 (관리자)",
    response_model=list[AdminUserResponse],
)
async def get_users_handler(
    query: Optional[str] = Query(default=None, description="이메일 또는 이름 검색어"),
    department: Optional[str] = Query(
        default=None, description="부서 필터 (developer / medical team / researcher)"
    ),
    admin: User = Depends(require_admin),       # 관리자가 아니면 403, 로그인 안 했으면 401
    db: AsyncSession = Depends(async_get_db),   # DB 세션 의존성 주입
):
    return await AdminService.get_users(db, query=query, department=department)


# ── 2. 회원 권한 변경 (관리자 전용) ──  PATCH /api/v1/admin/users/role
@router.patch(
    "/users/role",
    summary="회원 권한 변경 (관리자)",
    response_model=AdminUserResponse,
)
async def update_user_role_handler(
    body: AdminUpdateUserRoleRequest,           # { "user_id": 2, "new_role": "staff" }
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(async_get_db),
):
    return await AdminService.update_user_role(
        db, admin=admin, user_id=body.user_id, new_role=body.new_role
    )
