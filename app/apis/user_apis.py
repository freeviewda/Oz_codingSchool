from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db  # 프로젝트 구조에 맞는 DB 세션 의존성
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.user_schema import UpdatePasswordRequest
from app.services.user_service import update_password

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.patch("/me/password", status_code=status.HTTP_200_OK)
async def change_password(
    body: UpdatePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """REQ-USER-008: 로그인한 유저의 비밀번호 변경"""
    return await update_password(db=db, current_user=current_user, body=body)