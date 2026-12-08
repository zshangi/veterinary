from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import secrets

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import Pet, PetSex, PetSpecies, User, UserRole

router = APIRouter(prefix="/pets", tags=["pets"])


class PetPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    species: PetSpecies
    breed: str | None = Field(default=None, max_length=120)
    sex: PetSex | None = None
    date_of_birth: date | None = None
    weight_kg: Decimal | None = Field(default=None, gt=0, le=1000, decimal_places=2)
    photo_url: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("date_of_birth")
    @classmethod
    def birth_date_cannot_be_future(cls, value: date | None) -> date | None:
        if value and value > date.today():
            raise ValueError("تاریخ تولد نمی‌تواند در آینده باشد")
        return value

    @field_validator("photo_url", mode="before")
    @classmethod
    def empty_photo_is_none(cls, value):
        return None if value == "" else value


class PetCreate(PetPayload):
    pass


class PetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    species: PetSpecies | None = None
    breed: str | None = Field(default=None, max_length=120)
    sex: PetSex | None = None
    date_of_birth: date | None = None
    weight_kg: Decimal | None = Field(default=None, gt=0, le=1000, decimal_places=2)
    photo_url: str | None = Field(default=None, max_length=2048)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("date_of_birth")
    @classmethod
    def birth_date_cannot_be_future(cls, value: date | None) -> date | None:
        if value and value > date.today():
            raise ValueError("تاریخ تولد نمی‌تواند در آینده باشد")
        return value

    @field_validator("photo_url", mode="before")
    @classmethod
    def empty_photo_is_none(cls, value):
        return None if value == "" else value


class PetResponse(PetPayload):
    id: int
    photo_url: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _store_photo(content: bytes, content_type: str | None, settings: Settings) -> str:
    extension = ALLOWED_IMAGE_TYPES.get(content_type or "")
    if not extension:
        raise HTTPException(status_code=415, detail="فرمت تصویر باید JPG، PNG یا WebP باشد")
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="حجم تصویر نباید بیشتر از ۵ مگابایت باشد")
    directory = Path(settings.upload_dir) / "pets"
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}.{extension}"
    (directory / filename).write_bytes(content)
    return f"/media/pets/{filename}"


def _remove_photo(photo_url: str | None, settings: Settings) -> None:
    if not photo_url or not photo_url.startswith("/media/pets/"):
        return
    path = Path(settings.upload_dir) / "pets" / Path(photo_url).name
    if path.is_file():
        path.unlink()


def _pet_or_404(db: Session, pet_id: int, user: User) -> Pet:
    pet = db.scalar(select(Pet).where(Pet.id == pet_id, Pet.owner_id == user.id))
    if not pet:
        raise HTTPException(status_code=404, detail="حیوان خانگی پیدا نشد")
    return pet


def _payload_data(payload: BaseModel) -> dict:
    data = payload.model_dump(exclude_unset=True)
    if data.get("photo_url") is not None:
        data["photo_url"] = str(data["photo_url"])
    return data


@router.get("", response_model=list[PetResponse])
def list_my_pets(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)) -> list[Pet]:
    return list(db.scalars(select(Pet).where(Pet.owner_id == user.id).order_by(Pet.id)).all())


@router.post("", response_model=PetResponse, status_code=status.HTTP_201_CREATED)
def create_pet(
    payload: PetCreate,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> Pet:
    pet = Pet(owner_id=user.id, **_payload_data(payload))
    db.add(pet)
    db.commit()
    db.refresh(pet)
    return pet


@router.post("/upload", response_model=PetResponse, status_code=status.HTTP_201_CREATED)
async def create_pet_with_photo(
    name: str = Form(..., min_length=1, max_length=100),
    species: PetSpecies = Form(...),
    breed: str | None = Form(default=None, max_length=120),
    sex: PetSex | None = Form(default=None),
    date_of_birth: date | None = Form(default=None),
    weight_kg: Decimal | None = Form(default=None, gt=0, le=1000),
    notes: str | None = Form(default=None, max_length=2000),
    photo: UploadFile = File(...),
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Pet:
    if date_of_birth and date_of_birth > date.today():
        raise HTTPException(status_code=422, detail="تاریخ تولد نمی‌تواند در آینده باشد")
    photo_url = _store_photo(await photo.read(MAX_IMAGE_BYTES + 1), photo.content_type, settings)
    pet = Pet(owner_id=user.id, name=name, species=species, breed=breed, sex=sex, date_of_birth=date_of_birth, weight_kg=weight_kg, photo_url=photo_url, notes=notes)
    db.add(pet)
    db.commit()
    db.refresh(pet)
    return pet


@router.get("/{pet_id}", response_model=PetResponse)
def get_pet(pet_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)) -> Pet:
    return _pet_or_404(db, pet_id, user)


@router.patch("/{pet_id}", response_model=PetResponse)
def update_pet(
    pet_id: int,
    payload: PetUpdate,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> Pet:
    pet = _pet_or_404(db, pet_id, user)
    for field, value in _payload_data(payload).items():
        setattr(pet, field, value)
    db.commit()
    db.refresh(pet)
    return pet


@router.post("/{pet_id}/photo", response_model=PetResponse)
async def update_pet_photo(
    pet_id: int,
    photo: UploadFile = File(...),
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Pet:
    pet = _pet_or_404(db, pet_id, user)
    new_photo_url = _store_photo(await photo.read(MAX_IMAGE_BYTES + 1), photo.content_type, settings)
    old_photo_url = pet.photo_url
    pet.photo_url = new_photo_url
    db.commit()
    db.refresh(pet)
    _remove_photo(old_photo_url, settings)
    return pet


@router.delete("/{pet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pet(pet_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> None:
    pet = _pet_or_404(db, pet_id, user)
    photo_url = pet.photo_url
    db.delete(pet)
    db.commit()
    _remove_photo(photo_url, settings)
