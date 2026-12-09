from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import AccountStatus, User, UserRole

router = APIRouter(prefix="/admin/users", tags=["admin users"])


class AdminUserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    account_status: AccountStatus
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminUserPage(BaseModel):
    items: list[AdminUserResponse]
    total: int
    offset: int
    limit: int


class UserStatusPayload(BaseModel):
    account_status: AccountStatus


@router.get("", response_model=AdminUserPage)
def list_users(
    account_status: AccountStatus | None = Query(default=None),
    role: UserRole | None = Query(default=None),
    search: str | None = Query(default=None, max_length=320),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminUserPage:
    filters = []
    if account_status:
        filters.append(User.account_status == account_status)
    if role:
        filters.append(User.role == role)
    if search and search.strip():
        filters.append(User.email.ilike(f"%{search.strip()}%"))
    total = db.scalar(select(func.count(User.id)).where(*filters)) or 0
    items = db.scalars(select(User).where(*filters).order_by(User.created_at.desc(), User.id.desc()).offset(offset).limit(limit)).all()
    return AdminUserPage(items=items, total=total, offset=offset, limit=limit)


@router.patch("/{user_id}/status", response_model=AdminUserResponse)
def update_user_status(
    user_id: int,
    payload: UserStatusPayload,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="کاربر پیدا نشد")
    if user.id == admin.id:
        raise HTTPException(status_code=409, detail="وضعیت حساب خودتان را نمی‌توانید تغییر دهید")
    if user.role is UserRole.admin:
        raise HTTPException(status_code=403, detail="تغییر وضعیت حساب مدیر مجاز نیست")
    user.account_status = payload.account_status
    db.commit()
    db.refresh(user)
    return AdminUserResponse.model_validate(user)
