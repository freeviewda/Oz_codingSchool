import re
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/practice_api", tags=["Practice"])

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
SPECIAL_CHAR_REGEX = re.compile(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?~`]")

user_list = [
    {
        "id": 1,
        "name": "홍길동",
        "age": 24,
        "email": "gildong24@example.com",
        "password": "Password1234!!",
    },
    {
        "id": 2,
        "name": "장문복",
        "age": 21,
        "email": "moonluck12@example.com",
        "password": "Check1321!",
    },
    {
        "id": 3,
        "name": "임우진",
        "age": 31,
        "email": "limousine33@example.com",
        "password": "lwsPAssword12@",
    },
]

next_user_id = max((user["id"] for user in user_list), default=0) + 1


def validate_password_rule(value: str) -> str:
    if not (8 <= len(value) <= 20):
        raise ValueError("비밀번호는 최소 8자, 최대 20자여야 합니다.")
    if not re.search(r"[A-Z]", value):
        raise ValueError("비밀번호에는 대문자가 최소 1개 이상 포함되어야 합니다.")
    if not re.search(r"[a-z]", value):
        raise ValueError("비밀번호에는 소문자가 최소 1개 이상 포함되어야 합니다.")
    if not SPECIAL_CHAR_REGEX.search(value):
        raise ValueError("비밀번호에는 특수문자가 최소 1개 이상 포함되어야 합니다.")
    return value


def validate_email_rule(value: str) -> str:
    if len(value) > 30:
        raise ValueError("이메일은 최대 30자까지 입력할 수 있습니다.")
    if not EMAIL_REGEX.match(value):
        raise ValueError("올바른 이메일 형식이 아닙니다.")
    return value


class UserResponse(BaseModel):
    id: int
    name: str
    age: int
    email: str


class UserCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=10, description="이름 (2~10자)")
    age: int = Field(..., ge=14, description="나이 (14세 이상)")
    email: str = Field(..., max_length=30, description="이메일 (최대 30자, 중복 불가)")
    password: str = Field(
        ...,
        min_length=8,
        max_length=20,
        description="비밀번호 (8~20자, 대문자/소문자/특수문자 각 1개 이상)",
    )

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_rule(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_rule(v)


class UserUpdateRequest(BaseModel):
    age: Optional[int] = Field(default=None, ge=14, description="나이 (14세 이상)")
    email: Optional[str] = Field(default=None, max_length=30, description="이메일 (최대 30자)")
    password: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=20,
        description="비밀번호 (8~20자, 대문자/소문자/특수문자 각 1개 이상)",
    )

    @field_validator("email")
    @classmethod
    def check_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return validate_email_rule(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return validate_password_rule(v)


def _find_user_by_id(user_id: int) -> Optional[dict]:
    return next((user for user in user_list if user["id"] == user_id), None)


# 1. 모든 회원 정보 목록 조회 API
@router.get("/users", response_model=list[UserResponse], summary="모든 회원 목록 조회")
async def get_users():
    return user_list


# 2. 특정 회원 정보 조회 API
@router.get("/users/{user_id}", response_model=UserResponse, summary="특정 회원 정보 조회")
async def get_user(user_id: int):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )
    return user


# 3. 회원 추가 API
@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="회원 정보 추가",
)
async def create_user(payload: UserCreateRequest):
    global next_user_id

    if any(user["email"] == payload.email for user in user_list):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 이메일입니다.",
        )

    new_user = {
        "id": next_user_id,
        "name": payload.name,
        "age": payload.age,
        "email": payload.email,
        "password": payload.password,
    }
    user_list.append(new_user)
    next_user_id += 1
    return new_user


# 4. 회원 정보 수정 API
@router.patch("/users/{user_id}", response_model=UserResponse, summary="회원 정보 수정")
async def update_user(user_id: int, payload: UserUpdateRequest):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )

    update_data = payload.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="수정할 항목(age, email, password) 중 최소 하나 이상 입력해야 합니다.",
        )

    if "email" in update_data and any(
        other["email"] == update_data["email"] and other["id"] != user_id
        for other in user_list
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 이메일입니다.",
        )

    user.update(update_data)
    return user


# 5. 회원 정보 삭제 API
@router.delete("/users/{user_id}", summary="회원 정보 삭제")
async def delete_user(user_id: int):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )

    user_list.remove(user)
    return {"message": f"회원(id={user_id})이 삭제되었습니다."}


next_user_id = max((user["id"] for user in user_list), default=0) + 1


def validate_password_rule(value: str) -> str:
    if not (8 <= len(value) <= 20):
        raise ValueError("비밀번호는 최소 8자, 최대 20자여야 합니다.")
    if not re.search(r"[A-Z]", value):
        raise ValueError("비밀번호에는 대문자가 최소 1개 이상 포함되어야 합니다.")
    if not re.search(r"[a-z]", value):
        raise ValueError("비밀번호에는 소문자가 최소 1개 이상 포함되어야 합니다.")
    if not SPECIAL_CHAR_REGEX.search(value):
        raise ValueError("비밀번호에는 특수문자가 최소 1개 이상 포함되어야 합니다.")
    return value


def validate_email_rule(value: str) -> str:
    if len(value) > 30:
        raise ValueError("이메일은 최대 30자까지 입력할 수 있습니다.")
    if not EMAIL_REGEX.match(value):
        raise ValueError("올바른 이메일 형식이 아닙니다.")
    return value


class UserResponse(BaseModel):
    id: int
    name: str
    age: int
    email: str


class UserCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=10, description="이름 (2~10자)")
    age: int = Field(..., ge=14, description="나이 (14세 이상)")
    email: str = Field(..., max_length=30, description="이메일 (최대 30자, 중복 불가)")
    password: str = Field(
        ...,
        min_length=8,
        max_length=20,
        description="비밀번호 (8~20자, 대문자/소문자/특수문자 각 1개 이상)",
    )

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return validate_email_rule(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_rule(v)


class UserUpdateRequest(BaseModel):
    age: Optional[int] = Field(default=None, ge=14, description="나이 (14세 이상)")
    email: Optional[str] = Field(default=None, max_length=30, description="이메일 (최대 30자)")
    password: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=20,
        description="비밀번호 (8~20자, 대문자/소문자/특수문자 각 1개 이상)",
    )

    @field_validator("email")
    @classmethod
    def check_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return validate_email_rule(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return validate_password_rule(v)


def _find_user_by_id(user_id: int) -> Optional[dict]:
    return next((user for user in user_list if user["id"] == user_id), None)


# 1. 모든 회원 정보 목록 조회 API
@router.get("/users", response_model=list[UserResponse], summary="모든 회원 목록 조회")
async def get_users():
    return user_list


# 2. 특정 회원 정보 조회 API
@router.get("/users/{user_id}", response_model=UserResponse, summary="특정 회원 정보 조회")
async def get_user(user_id: int):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )
    return user


# 3. 회원 추가 API
@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="회원 정보 추가",
)
async def create_user(payload: UserCreateRequest):
    global next_user_id

    if any(user["email"] == payload.email for user in user_list):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 이메일입니다.",
        )

    new_user = {
        "id": next_user_id,
        "name": payload.name,
        "age": payload.age,
        "email": payload.email,
        "password": payload.password,
    }
    user_list.append(new_user)
    next_user_id += 1
    return new_user


# 4. 회원 정보 수정 API
@router.patch("/users/{user_id}", response_model=UserResponse, summary="회원 정보 수정")
async def update_user(user_id: int, payload: UserUpdateRequest):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )

    update_data = payload.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="수정할 항목(age, email, password) 중 최소 하나 이상 입력해야 합니다.",
        )

    if "email" in update_data and any(
        other["email"] == update_data["email"] and other["id"] != user_id
        for other in user_list
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 이메일입니다.",
        )

    user.update(update_data)
    return user


# 5. 회원 정보 삭제 API
@router.delete("/users/{user_id}", summary="회원 정보 삭제")
async def delete_user(user_id: int):
    user = _find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"id가 {user_id}인 회원을 찾을 수 없습니다.",
        )

    user_list.remove(user)
    return {"message": f"회원(id={user_id})이 삭제되었습니다."}