from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user_schema import parse_department, parse_role


class AdminService:
    # ── 회원 목록 조회 (REQ-USER-004) ──
    @staticmethod
    async def get_users(
        db: AsyncSession,
        query: Optional[str] = None,
        department: Optional[str] = None,
    ) -> list[User]:
        # 1. 부서 값 변환: 프론트 값("developer") → DB 값(DepartmentEnum.DEV)
        #    잘못된 부서 값이면 400 Bad Request
        try:
            department_enum = parse_department(department)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        # 2. 검색어(이메일·이름)와 부서 필터로 DB 조회 (팀장님이 만든 공통 함수 사용)
        return await UserRepository.get_all(db, query=query, department=department_enum)

    # ── 회원 권한 변경 (REQ-USER-005) ──
    @staticmethod
    async def update_user_role(
        db: AsyncSession,
        admin: User,
        user_id: int,
        new_role: str,
    ) -> User:
        # 0. 권한 값 변환: 프론트 값 "staff" → DB 값 RoleEnum.STAFF
        #    "boss"처럼 잘못된 값이면 400 Bad Request (설계서 4-10)
        try:
            role_enum = parse_role(new_role)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        # 1. 관리자 본인의 권한은 바꿀 수 없음 (실수로 관리자가 0명이 되는 것 방지)
        if admin.id == user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="본인의 권한은 변경할 수 없습니다.",
            )

        # 2. 권한을 바꿀 회원 찾기 (없으면 404)
        user = await UserRepository.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="존재하지 않는 사용자입니다.",
            )

        # 3. 권한 변경 후 DB에 저장
        user.role = role_enum
        return await UserRepository.save(db, user)
