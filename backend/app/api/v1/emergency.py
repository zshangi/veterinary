from datetime import datetime

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import EmergencyQuestion, User, UserRole

router = APIRouter(tags=["emergency"])

ICON_NAMES = {"siren", "alert-triangle", "heart-pulse", "ambulance", "biohazard", "stethoscope", "circle-help", "activity"}


class EmergencyPayload(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    answer: str = Field(min_length=1, max_length=20000)
    icon: str = Field(default="siren", max_length=50)
    icon_url: str | None = Field(default=None, max_length=2048)
    is_published: bool = True
    display_order: int = Field(default=0, ge=0, le=10000)

    def validate_icon(self) -> None:
        if self.icon not in ICON_NAMES:
            raise HTTPException(status_code=422, detail="آیکون انتخاب‌شده معتبر نیست")
        if self.icon_url and not self.icon_url.startswith("/media/emergency_icons/"):
            raise HTTPException(status_code=422, detail="مسیر آیکون معتبر نیست")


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


MAX_ICON_BYTES = 2 * 1024 * 1024
ICON_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/svg+xml": "svg"}


@router.post("/admin/emergency/icon")
async def upload_emergency_icon(
    file: UploadFile = File(...),
    _: User = Depends(require_roles(UserRole.admin)),
    settings: Settings = Depends(get_settings),
):
    extension = ICON_TYPES.get(file.content_type or "")
    if extension is None:
        raise HTTPException(status_code=415, detail="آیکون باید PNG، JPG یا SVG باشد")
    content = await file.read(MAX_ICON_BYTES + 1)
    if not content or len(content) > MAX_ICON_BYTES:
        raise HTTPException(status_code=413, detail="حجم آیکون نباید بیشتر از ۲ مگابایت باشد")
    if extension == "png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=415, detail="محتوای فایل PNG معتبر نیست")
    if extension == "jpg" and not content.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=415, detail="محتوای فایل JPG معتبر نیست")
    if extension == "svg":
        head = content[:4096].lstrip().lower()
        if b"<svg" not in head or b"<script" in head or b" onload=" in head:
            raise HTTPException(status_code=415, detail="محتوای فایل SVG معتبر نیست")
    directory = Path(settings.upload_dir) / "emergency_icons"
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{extension}"
    (directory / filename).write_bytes(content)
    return {"icon_url": f"/media/emergency_icons/{filename}"}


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
