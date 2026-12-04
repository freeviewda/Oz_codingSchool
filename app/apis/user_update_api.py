
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user_schema import UserResponse
from app.schemas.user_update_schema import UserUpdateRequest

router = APIRouter(prefix="/api/v1/users", tags=["User"])


@router.patch("/me", response_model=UserResponse, summary="내 정보 수정")
async def update_my_info(
    payload: UserUpdateRequest,
    db: AsyncSession = Depends(async_get_db),
    current_user: User = Depends(get_current_user),
):
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="수정할 정보를 하나 이상 입력해야 합니다.",
        )

    for field, value in update_data.items():
        if value is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field}에는 null을 입력할 수 없습니다.",
            )

    if "phone_number" in update_data:
        existing_user = await UserRepository.get_by_phone(
            db, update_data["phone_number"]
        )

        if existing_user is not None and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 사용 중인 전화번호입니다.",
            )

    for field, value in update_data.items():
        setattr(current_user, field, value)

    updated_user = await UserRepository.save(db, current_user)

    return updated_user
