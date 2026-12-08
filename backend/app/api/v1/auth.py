from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import time
from collections import defaultdict
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models import AccountStatus, AuthSession, User, UserRole

router = APIRouter(prefix="/auth", tags=["authentication"])
_attempts: defaultdict[str, list[float]] = defaultdict(list)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["customer", "veterinarian", "dog_walker", "pet_shop_manager"] = "customer"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("ایمیل معتبر نیست")
        return normalized


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().casefold()


class UserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    account_status: AccountStatus

    model_config = {"from_attributes": True}


def _rate_limit(request: Request, settings: Settings) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    recent = [stamp for stamp in _attempts[key] if now - stamp < settings.auth_rate_limit_window_seconds]
    if len(recent) >= settings.auth_rate_limit_attempts:
        raise HTTPException(status_code=429, detail="تعداد درخواست‌ها بیش از حد مجاز است")
    recent.append(now)
    _attempts[key] = recent


def _validate_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origin_list:
        raise HTTPException(status_code=403, detail="مبدأ درخواست مجاز نیست")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        secure=settings.app_env != "development",
        samesite="lax",
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )


def _new_session(db: Session, user: User, settings: Settings) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=_token_hash(token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.session_ttl_minutes),
        )
    )
    return token


def get_current_user(
    session_token: Annotated[str | None, Cookie(alias="petora_session")] = None,
    db: Session = Depends(get_db),
) -> User:
    if not session_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="احراز هویت لازم است")
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == _token_hash(session_token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="نشست معتبر نیست")
    user = db.get(User, session.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="نشست معتبر نیست")
    return user


def get_optional_current_user(
    session_token: Annotated[str | None, Cookie(alias="petora_session")] = None,
    db: Session = Depends(get_db),
) -> User | None:
    if not session_token:
        return None
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == _token_hash(session_token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if not session:
        return None
    return db.get(User, session.user_id)


def require_active_user(user: User = Depends(get_current_user)) -> User:
    if user.account_status == AccountStatus.disabled or (
        user.account_status == AccountStatus.pending
        and user.role not in (UserRole.dog_walker, UserRole.pet_shop_manager)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="حساب هنوز فعال نیست")
    return user


def require_roles(*roles: UserRole):
    def dependency(user: User = Depends(get_current_user)) -> User:
        # Service-provider applicants can complete their profile while waiting
        # for admin review; they are never exposed publicly until approved.
        if user.account_status == AccountStatus.disabled or (
            user.account_status == AccountStatus.pending
            and user.role not in (UserRole.dog_walker, UserRole.pet_shop_manager)
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="حساب هنوز فعال نیست")
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="دسترسی کافی نیست")
        return user

    return dependency


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    _rate_limit(request, settings)
    _validate_origin(request, settings)
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail="این ایمیل قبلاً ثبت شده است")
    role = UserRole(payload.role)
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=role,
        account_status=AccountStatus.pending if role in (UserRole.dog_walker, UserRole.pet_shop_manager) else AccountStatus.active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    _rate_limit(request, settings)
    _validate_origin(request, settings)
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="ایمیل یا رمز عبور نادرست است")
    if user.account_status == AccountStatus.disabled:
        raise HTTPException(status_code=403, detail="حساب غیرفعال است")
    token = _new_session(db, user, settings)
    db.commit()
    _set_session_cookie(response, token, settings)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    session_token: Annotated[str | None, Cookie(alias="petora_session")] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    _validate_origin(request, settings)
    if session_token:
        session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(session_token)))
        if session:
            session.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie(settings.auth_cookie_name, path="/")


@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(require_active_user)) -> User:
    return user
