from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.user_schema import MessageResponse, UpdatePasswordRequest
from app.services.user_service import update_password

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.patch(
    "/me/password",
    summary="비밀번호 변경 API [REQ-USER-008]",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
async def change_password(
    body: UpdatePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(async_get_db),
):
    """REQ-USER-008: 로그인한 유저의 비밀번호 변경"""
    return await update_password(db=db, current_user=current_user, body=body)