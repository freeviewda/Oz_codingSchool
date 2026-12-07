from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.security import decode_token
from app.models.enums import DepartmentEnum, RoleEnum
from app.models.user import User
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/users/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(async_get_db),
) -> User:
    """Authorization Bearer 토큰을 검증해 현재 로그인한 User 객체를 반환합니다."""
    user_id = decode_token(token, expected_type="access")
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

    return user


async def require_staff(
    current_user: User = Depends(get_current_user),
) -> User:
    """스태프(STAFF) 또는 관리자(ADMIN) 권한만 통과시킵니다. 대기자(PENDING)는 차단합니다."""
    if current_user.role not in (RoleEnum.STAFF, RoleEnum.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="승인 대기 중인 사용자입니다. 관리자의 승인 이후에 사용할 수 있습니다.",
        )
    return current_user


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """관리자(ADMIN) 권한만 통과시킵니다."""
    if current_user.role != RoleEnum.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 필요합니다.",
        )
    return current_user


async def require_medical_staff(
    current_user: User = Depends(get_current_user),
) -> User:
    """사내 의료인(MEDICAL 부서 STAFF) 또는 관리자(ADMIN) 권한만 통과시킵니다."""
    if current_user.role == RoleEnum.ADMIN:
        return current_user
    if current_user.role == RoleEnum.PENDING:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="승인 대기 중인 사용자입니다. 관리자의 승인 이후에 사용할 수 있습니다.",
        )
    if (
        current_user.role == RoleEnum.STAFF
        and current_user.department == DepartmentEnum.MEDICAL
    ):
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="사내 의료인 또는 관리자 권한이 필요합니다.",
    )
