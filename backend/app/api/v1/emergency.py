from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import EmergencyQuestion, User, UserRole

router = APIRouter(tags=["emergency"])

ICON_NAMES = {"siren", "alert-triangle", "heart-pulse", "ambulance", "biohazard", "stethoscope", "circle-help", "activity"}


class EmergencyPayload(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    answer: str = Field(min_length=1, max_length=20000)
    icon: str = Field(default="siren", max_length=50)
    is_published: bool = True
    display_order: int = Field(default=0, ge=0, le=10000)

    def validate_icon(self) -> None:
        if self.icon not in ICON_NAMES:
            raise HTTPException(status_code=422, detail="آیکون انتخاب‌شده معتبر نیست")


class EmergencyResponse(EmergencyPayload):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


def _ordered(db: Session, published_only: bool = False):
    query = select(EmergencyQuestion)
    if published_only:
        query = query.where(EmergencyQuestion.is_published.is_(True))
    return db.scalars(query.order_by(EmergencyQuestion.display_order.asc(), EmergencyQuestion.id.asc())).all()


@router.get("/emergency", response_model=list[EmergencyResponse])
def public_emergency(db: Session = Depends(get_db)):
    return _ordered(db, published_only=True)


@router.get("/admin/emergency", response_model=list[EmergencyResponse])
def admin_emergency(_: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    return _ordered(db)


@router.post("/admin/emergency", response_model=EmergencyResponse, status_code=201)
def create_emergency(payload: EmergencyPayload, _: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    payload.validate_icon()
    item = EmergencyQuestion(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/admin/emergency/{item_id}", response_model=EmergencyResponse)
def update_emergency(item_id: int, payload: EmergencyPayload, _: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    payload.validate_icon()
    item = db.get(EmergencyQuestion, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="مورد اورژانس پیدا نشد")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/admin/emergency/{item_id}", status_code=204)
def delete_emergency(item_id: int, _: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    item = db.get(EmergencyQuestion, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="مورد اورژانس پیدا نشد")
    db.delete(item)
    db.commit()
