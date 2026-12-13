from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import (
    User,
    UserRole,
    VeterinarianDocument,
    VeterinarianDocumentType,
    VeterinarianProfile,
    VeterinarianVerificationStatus,
    VeterinarianServiceRequest,
    VeterinarianServiceStatus,
    VeterinarianServiceType,
)
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage

router = APIRouter(prefix="/veterinarians", tags=["veterinarians"])

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
SIGNATURES = {
    "application/pdf": (b"%PDF-", "pdf"),
    "image/jpeg": (b"\xff\xd8\xff", "jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", "png"),
}


class VeterinarianProfilePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    veterinary_degree: str = Field(min_length=2, max_length=160)
    university: str = Field(min_length=2, max_length=200)
    graduation_year: int = Field(ge=1900, le=date.today().year)
    experience_years: int = Field(ge=0, le=100)
    license_number: str = Field(min_length=1, max_length=120)
    license_issuing_authority: str = Field(min_length=2, max_length=200)
    specialties: list[str] = Field(default_factory=list, max_length=30)
    biography: str | None = Field(default=None, max_length=5000)
    languages: list[str] = Field(default_factory=list, max_length=20)
    consultation_description: str | None = Field(default=None, max_length=5000)
    clinic_name: str | None = Field(default=None, max_length=200)
    clinic_address: str | None = Field(default=None, max_length=500)
    clinic_phone: str | None = Field(default=None, max_length=32)
    requested_services: list[VeterinarianServiceType] = Field(default_factory=lambda: [VeterinarianServiceType.online_visit], max_length=2)

    @field_validator("specialties", "languages")
    @classmethod
    def clean_list_values(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]


class VeterinarianProfileResponse(BaseModel):
    id: int
    full_name: str
    veterinary_degree: str
    university: str
    graduation_year: int
    experience_years: int
    license_number: str
    license_issuing_authority: str
    specialties: list[str]
    biography: str | None
    languages: list[str]
    consultation_description: str | None
    clinic_name: str | None
    clinic_address: str | None
    clinic_phone: str | None
    verification_status: VeterinarianVerificationStatus
    is_public: bool
    public_slug: str | None
    profile_photo_url: str | None = None
    rejection_reason: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    requested_services: list[VeterinarianServiceType] = Field(default_factory=list)
    service_statuses: dict[VeterinarianServiceType, VeterinarianServiceStatus] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class VeterinarianApplicationResponse(BaseModel):
    status: VeterinarianVerificationStatus
    rejection_reason: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None


class VeterinarianDocumentResponse(BaseModel):
    id: int
    document_type: VeterinarianDocumentType
    original_filename: str
    content_type: str
    byte_size: int
    checksum_sha256: str
    created_at: datetime

    model_config = {"from_attributes": True}


def _profile_for_user(db: Session, user: User) -> VeterinarianProfile:
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.user_id == user.id))
    if not profile:
        raise HTTPException(status_code=404, detail="پروفایل دامپزشک پیدا نشد")
    return profile


def _editable(profile: VeterinarianProfile) -> None:
    if profile.verification_status not in {
        VeterinarianVerificationStatus.draft,
        VeterinarianVerificationStatus.rejected,
        VeterinarianVerificationStatus.approved,
    }:
        raise HTTPException(status_code=409, detail="پروفایل در وضعیت فعلی قابل ویرایش نیست")


def _mark_change_for_review(profile: VeterinarianProfile) -> None:
    if profile.verification_status is VeterinarianVerificationStatus.approved:
        profile.verification_status = VeterinarianVerificationStatus.pending_review
        profile.is_public = False
        profile.submitted_at = datetime.now(timezone.utc)
        profile.reviewed_at = None
        profile.rejection_reason = None


def _profile_response(profile: VeterinarianProfile) -> VeterinarianProfileResponse:
    data = VeterinarianProfileResponse.model_validate(profile).model_dump()
    data["requested_services"] = [item.service_type for item in profile.service_requests]
    data["service_statuses"] = {item.service_type: item.status for item in profile.service_requests}
    data["profile_photo_url"] = "/veterinarians/me/profile/photo" if profile.profile_photo_key else None
    return VeterinarianProfileResponse(**data)


def _save_service_requests(db: Session, profile: VeterinarianProfile, requested: list[VeterinarianServiceType]) -> None:
    requested_set = set(requested)
    existing = {item.service_type: item for item in profile.service_requests}
    for service_type in requested_set:
        item = existing.get(service_type)
        if item is None:
            db.add(VeterinarianServiceRequest(veterinarian_profile_id=profile.id, service_type=service_type, status=VeterinarianServiceStatus.requested))
        elif item.status is VeterinarianServiceStatus.rejected:
            item.status = VeterinarianServiceStatus.requested
            item.rejection_reason = None
            item.reviewed_at = None


def _document_for_user(db: Session, document_id: int, user: User) -> VeterinarianDocument:
    document = db.scalar(
        select(VeterinarianDocument)
        .join(VeterinarianProfile)
        .where(VeterinarianDocument.id == document_id, VeterinarianProfile.user_id == user.id)
    )
    if not document:
        raise HTTPException(status_code=404, detail="سند پیدا نشد")
    return document


async def _read_document(photo: UploadFile) -> tuple[bytes, str, str]:
    if photo.content_type not in SIGNATURES:
        raise HTTPException(status_code=415, detail="فرمت سند باید PDF، JPG یا PNG باشد")
    content = await photo.read(MAX_DOCUMENT_BYTES + 1)
    if not content or len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="حجم سند باید بین ۱ بایت و ۱۰ مگابایت باشد")
    expected_signature, extension = SIGNATURES[photo.content_type]
    if not content.startswith(expected_signature):
        raise HTTPException(status_code=415, detail="محتوای سند با نوع اعلام‌شده مطابقت ندارد")
    return content, photo.content_type, extension


@router.get("/me/profile", response_model=VeterinarianProfileResponse)
def get_my_profile(
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
) -> VeterinarianProfile:
    return _profile_response(_profile_for_user(db, user))


@router.put("/me/profile", response_model=VeterinarianProfileResponse)
def update_my_profile(
    payload: VeterinarianProfilePayload,
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
) -> VeterinarianProfile:
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.user_id == user.id))
    if profile:
        _editable(profile)
        values = payload.model_dump(exclude={"requested_services"})
        profile_changed = any(getattr(profile, field) != value for field, value in values.items())
        for field, value in values.items():
            setattr(profile, field, value)
        _save_service_requests(db, profile, payload.requested_services)
        # Changing which services are requested is reviewed per service. It must
        # not unpublish an already approved base veterinarian profile.
        if profile_changed:
            _mark_change_for_review(profile)
    else:
        profile = VeterinarianProfile(user_id=user.id, **payload.model_dump(exclude={"requested_services"}))
        db.add(profile)
        db.flush()
        _save_service_requests(db, profile, payload.requested_services)
    db.commit()
    db.refresh(profile)
    return _profile_response(profile)


@router.post("/me/profile/photo", response_model=VeterinarianProfileResponse)
async def upload_my_profile_photo(
    photo: UploadFile = File(...),
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> VeterinarianProfileResponse:
    profile = _profile_for_user(db, user)
    _editable(profile)
    if photo.content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(status_code=415, detail="تصویر پروفایل باید JPG یا PNG باشد")
    content = await photo.read(MAX_DOCUMENT_BYTES + 1)
    if not content or len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="حجم تصویر باید بین ۱ بایت و ۱۰ مگابایت باشد")
    signature, extension = SIGNATURES[photo.content_type]
    if not content.startswith(signature):
        raise HTTPException(status_code=415, detail="محتوای تصویر معتبر نیست")
    previous_key = profile.profile_photo_key
    key = f"veterinarians/{profile.id}/profile-{uuid4().hex}.{extension}"
    storage.save(key, content)
    profile.profile_photo_key = key
    _mark_change_for_review(profile)
    try:
        db.commit()
        db.refresh(profile)
    except Exception:
        db.rollback()
        storage.delete(key)
        raise
    if previous_key:
        storage.delete(previous_key)
    return _profile_response(profile)


@router.get("/me/profile/photo")
def download_my_profile_photo(
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> FileResponse:
    profile = _profile_for_user(db, user)
    if not profile.profile_photo_key:
        raise HTTPException(status_code=404, detail="تصویر پروفایل پیدا نشد")
    path = storage.path_for(profile.profile_photo_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="تصویر پروفایل پیدا نشد")
    return FileResponse(path)


@router.get("/me/application", response_model=VeterinarianApplicationResponse)
def get_my_application(
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
) -> VeterinarianApplicationResponse:
    profile = _profile_for_user(db, user)
    return VeterinarianApplicationResponse(
        status=profile.verification_status,
        rejection_reason=profile.rejection_reason,
        submitted_at=profile.submitted_at,
        reviewed_at=profile.reviewed_at,
    )


@router.get("/me/documents", response_model=list[VeterinarianDocumentResponse])
def list_my_documents(
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
) -> list[VeterinarianDocument]:
    profile = _profile_for_user(db, user)
    return list(
        db.scalars(
            select(VeterinarianDocument)
            .where(VeterinarianDocument.veterinarian_profile_id == profile.id)
            .order_by(VeterinarianDocument.created_at, VeterinarianDocument.id)
        ).all()
    )


@router.post("/me/documents", response_model=VeterinarianDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_my_document(
    document_type: VeterinarianDocumentType = Form(...),
    document: UploadFile = File(...),
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> VeterinarianDocument:
    profile = _profile_for_user(db, user)
    _editable(profile)
    content, content_type, extension = await _read_document(document)
    filename = Path(document.filename or "document").name[:255]
    key = f"veterinarians/{profile.id}/{uuid4().hex}.{extension}"
    storage.save(key, content)
    record = VeterinarianDocument(
        veterinarian_profile_id=profile.id,
        uploaded_by_user_id=user.id,
        document_type=document_type,
        original_filename=filename,
        content_type=content_type,
        byte_size=len(content),
        storage_key=key,
        checksum_sha256=sha256(content).hexdigest(),
    )
    try:
        db.add(record)
        _mark_change_for_review(profile)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        storage.delete(key)
        raise
    return record


@router.get("/me/documents/{document_id}")
def download_my_document(
    document_id: int,
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> FileResponse:
    document = _document_for_user(db, document_id, user)
    path = storage.path_for(document.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="فایل سند پیدا نشد")
    return FileResponse(path, media_type=document.content_type, filename=document.original_filename)


@router.delete("/me/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_document(
    document_id: int,
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> None:
    document = _document_for_user(db, document_id, user)
    profile = _profile_for_user(db, user)
    _editable(profile)
    key = document.storage_key
    db.delete(document)
    _mark_change_for_review(profile)
    db.commit()
    storage.delete(key)


@router.post("/me/submit", response_model=VeterinarianApplicationResponse)
def submit_my_application(
    user: User = Depends(require_roles(UserRole.veterinarian)),
    db: Session = Depends(get_db),
) -> VeterinarianApplicationResponse:
    profile = _profile_for_user(db, user)
    if profile.verification_status not in {
        VeterinarianVerificationStatus.draft,
        VeterinarianVerificationStatus.rejected,
    }:
        raise HTTPException(status_code=409, detail="درخواست در وضعیت فعلی قابل ارسال نیست")

    errors: list[dict[str, str]] = []
    required_fields = {
        "full_name": profile.full_name,
        "veterinary_degree": profile.veterinary_degree,
        "university": profile.university,
        "license_number": profile.license_number,
        "license_issuing_authority": profile.license_issuing_authority,
    }
    for field, value in required_fields.items():
        if not value or not value.strip():
            errors.append({"field": field, "message": "این فیلد الزامی است"})
    if not 1900 <= profile.graduation_year <= date.today().year:
        errors.append({"field": "graduation_year", "message": "سال فارغ‌التحصیلی نامعتبر است"})
    if profile.experience_years < 0:
        errors.append({"field": "experience_years", "message": "سابقه کاری نامعتبر است"})
    if not profile.specialties:
        errors.append({"field": "specialties", "message": "حداقل یک تخصص الزامی است"})
    document_types = set(
        db.scalars(
            select(VeterinarianDocument.document_type).where(
                VeterinarianDocument.veterinarian_profile_id == profile.id
            )
        ).all()
    )
    if VeterinarianDocumentType.license not in document_types:
        errors.append({"field": "documents", "message": "سند مجوز حرفه‌ای الزامی است"})
    if VeterinarianDocumentType.degree not in document_types:
        errors.append({"field": "documents", "message": "سند مدرک دامپزشکی الزامی است"})
    if errors:
        raise HTTPException(status_code=422, detail=errors)

    profile.verification_status = VeterinarianVerificationStatus.pending_review
    profile.submitted_at = datetime.now(timezone.utc)
    profile.rejection_reason = None
    profile.reviewed_at = None
    db.commit()
    db.refresh(profile)
    return VeterinarianApplicationResponse(
        status=profile.verification_status,
        rejection_reason=profile.rejection_reason,
        submitted_at=profile.submitted_at,
        reviewed_at=profile.reviewed_at,
    )
