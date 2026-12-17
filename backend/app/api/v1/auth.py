import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,50}$")


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("username")
    @classmethod
    def clean_username(cls, v: str) -> str:
        v = v.strip().lower()
        if not USERNAME_RE.match(v):
            raise ValueError("Username may only contain letters, digits, dot, dash and underscore")
        return v


class UserOut(BaseModel):
    id: int
    username: str


class Token(BaseModel):
    access_token: str
    token_type: str


@router.post("/register", status_code=201)
async def register(body: RegisterRequest, session: DbSession) -> UserOut:
    if not get_settings().allow_registration:
        raise HTTPException(status_code=403, detail="Registration is closed")
    user = User(username=body.username, password_hash=hash_password(body.password))
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="That username is already taken")
    return UserOut(id=user.id, username=user.username)


@router.post("/login")
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: DbSession
) -> Token:
    username = form.username.strip().lower()
    user = await session.scalar(select(User).where(User.username == username))
    if user is None:
        verify_password(form.password, DUMMY_HASH)  # keep timing similar
        ok = False
    else:
        ok = verify_password(form.password, user.password_hash) and user.is_active
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id), token_type="bearer")


@router.get("/me")
async def me(user: CurrentUser) -> UserOut:
    return UserOut(id=user.id, username=user.username)