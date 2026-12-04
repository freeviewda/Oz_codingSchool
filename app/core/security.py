from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
import jwt
from fastapi import HTTPException, Response, status

from app.core.config import settings

TokenType = Literal["access", "refresh"]
REFRESH_COOKIE_PATH = "/api/v1/users"


def hash_password(plain_password: str) -> str:
    """평문 비밀번호를 bcrypt로 단방향 해싱합니다."""
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """입력한 비밀번호와 DB에 저장된 해시값이 일치하는지 검증합니다."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


def _create_token(
    user_id: int,
    token_type: TokenType,
    expires_delta: timedelta,
) -> str:
    """최소 식별 정보인 user_id와 만료 시각(exp), 토큰 유형(type)만 담아 JWT를 생성합니다."""
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "user_id": user_id,
        "type": token_type,
        "exp": expire,
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_access_token(user_id: int) -> str:
    """만료 주기 30분의 JWT Access Token을 발급합니다."""
    return _create_token(
        user_id=user_id,
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(user_id: int) -> str:
    """만료 주기 7일의 JWT Refresh Token을 발급합니다."""
    return _create_token(
        user_id=user_id,
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, expected_type: TokenType) -> int:
    """JWT를 검증하고 payload의 user_id를 반환합니다. 실패 시 401 예외를 발생시킵니다."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="유효하지 않거나 만료된 토큰입니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        token_type = payload.get("type")
        user_id = payload.get("user_id")
        if token_type != expected_type or not isinstance(user_id, int):
            raise credentials_exception
        return user_id
    except jwt.PyJWTError as exc:
        raise credentials_exception from exc


def set_refresh_token_cookie(response: Response, refresh_token: str) -> None:
    """Refresh Token을 클라이언트 JS에서 접근할 수 없는 HttpOnly 쿠키로 설정합니다."""
    response.set_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_token_cookie(response: Response) -> None:
    """로그아웃 또는 회원 탈퇴 시 Refresh Token 쿠키를 삭제합니다."""
    response.delete_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
    )
