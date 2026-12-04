from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db.databases import async_get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth_schema import UserSignupRequest
from app.schemas.user_schema import MessageResponse, TokenResponse, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/users", tags=["Auth"])


@router.post(
    "/signup",
    summary="회원가입 API [REQ-USER-001]",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def signup_handler(
    body: UserSignupRequest,
    db: AsyncSession = Depends(async_get_db),
):
    return await AuthService.signup(db, body)


@router.post(
    "/login",
    summary="로그인 API [REQ-USER-002 / NFR-USER-001]",
    response_model=TokenResponse,
)
async def login_handler(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(async_get_db),
):
    return await AuthService.login(
        db=db,
        email=form_data.username,
        password=form_data.password,
        response=response,
    )


@router.post(
    "/refresh",
    summary="Access Token 재발급 API [NFR-USER-001]",
    response_model=TokenResponse,
)
async def refresh_token_handler(
    request: Request,
    db: AsyncSession = Depends(async_get_db),
):
    refresh_token = request.cookies.get(settings.REFRESH_TOKEN_COOKIE_NAME)
    return await AuthService.refresh(db=db, refresh_token=refresh_token)


@router.post(
    "/logout",
    summary="로그아웃 API [REQ-USER-003]",
    response_model=MessageResponse,
)
async def logout_handler(
    response: Response,
    _current_user: User = Depends(get_current_user),
):
    return AuthService.logout(response)
