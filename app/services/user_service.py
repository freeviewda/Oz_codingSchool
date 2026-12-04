from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.user_schema import UpdatePasswordRequest


async def update_password(
    db: AsyncSession, current_user: User, body: UpdatePasswordRequest
) -> dict:
    # 1. current_password 검증 (DB의 hashed_password와 비교)
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="현재 비밀번호가 일치하지 않습니다.",
        )

    # 2. 새 비밀번호가 기존 비밀번호와 동일한지 확인
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="새 비밀번호는 기존 비밀번호와 달라야 합니다.",
        )

    # 3. 새 비밀번호 해싱 후 업데이트
    current_user.hashed_password = hash_password(body.new_password)

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)

    return {"message": "비밀번호가 변경되었습니다."}