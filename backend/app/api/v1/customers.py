from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import CustomerProfile, User, UserRole

router = APIRouter(prefix="/customers", tags=["customer profile"])


class CustomerProfilePayload(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=32)
    profile_image_url: HttpUrl | None = None
    address: str | None = Field(default=None, max_length=500)


class CustomerProfileResponse(CustomerProfilePayload):
    id: int
    profile_image_url: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


def _profile_or_404(db: Session, user: User) -> CustomerProfile:
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
    if not profile:
        raise HTTPException(status_code=404, detail="پروفایل مشتری پیدا نشد")
    return profile


@router.get("/me", response_model=CustomerProfileResponse)
def get_my_profile(
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> CustomerProfile:
    return _profile_or_404(db, user)


@router.put("/me", response_model=CustomerProfileResponse)
def create_or_update_my_profile(
    payload: CustomerProfilePayload,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> CustomerProfile:
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
    data = payload.model_dump()
    if data["profile_image_url"] is not None:
        data["profile_image_url"] = str(data["profile_image_url"])
    if profile:
        for field, value in data.items():
            setattr(profile, field, value)
    else:
        profile = CustomerProfile(user_id=user.id, **data)
        db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile
