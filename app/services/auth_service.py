from typing import Optional

from fastapi import HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    clear_refresh_token_cookie,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    set_refresh_token_cookie,
    verify_password,
)
from app.models.enums import RoleEnum
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth_schema import UserSignupRequest
from app.schemas.user_schema import (
    MessageResponse,
    TokenResponse,
    UserSummaryResponse,
)


class AuthService:
    @staticmethod
    async def signup(db: AsyncSession, body: UserSignupRequest) -> User:
        if await UserRepository.get_by_email(db, body.email) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 사용 중인 이메일입니다.",
            )

        if await UserRepository.get_by_phone(db, body.phone_number) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 사용 중인 전화번호입니다.",
            )

        new_user = User(
            email=body.email,
            hashed_password=hash_password(body.password),
            name=body.name,
            phone_number=body.phone_number,
            gender=body.gender,
            department=body.department,
            role=RoleEnum.PENDING,
            is_active=True,
        )
        return await UserRepository.create(db, new_user)

    @staticmethod
    async def login(
        db: AsyncSession,
        email: str,
        password: str,
        response: Response,
    ) -> TokenResponse:
        user = await UserRepository.get_by_email(db, email)
        if user is None or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="이메일 또는 비밀번호가 일치하지 않습니다.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="비활성화된 사용자입니다.",
            )

        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)
        set_refresh_token_cookie(response, refresh_token)

        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserSummaryResponse.model_validate(user),
        )

    @staticmethod
    async def refresh(
        db: AsyncSession,
        refresh_token: Optional[str],
    ) -> TokenResponse:
        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="리프레시 토큰이 없습니다. 다시 로그인해주세요.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user_id = decode_token(refresh_token, expected_type="refresh")
        user = await UserRepository.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="존재하지 않는 사용자입니다.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="비활성화된 사용자입니다.",
            )

        new_access_token = create_access_token(user.id)
        return TokenResponse(
            access_token=new_access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserSummaryResponse.model_validate(user),
        )

    @staticmethod
    def logout(response: Response) -> MessageResponse:
        clear_refresh_token_cookie(response)
        return MessageResponse(message="로그아웃되었습니다.")
