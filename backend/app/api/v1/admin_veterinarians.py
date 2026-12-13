from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.api.v1.veterinarians import (
    VeterinarianDocumentResponse,
    VeterinarianProfileResponse,
)
from app.db.session import get_db
from app.models import (
    AccountStatus,
    User,
    UserRole,
    VeterinarianDocument,
    VeterinarianProfile,
    VeterinarianReview,
    VeterinarianVerificationStatus,
    VeterinarianServiceRequest,
    VeterinarianServiceStatus,
    VeterinarianServiceType,
)
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage

router = APIRouter(prefix="/admin/veterinarians", tags=["admin veterinarians"])


class AdminVeterinarianListItem(BaseModel):
    id: int
    full_name: str
    user_email: str
    account_status: AccountStatus
    verification_status: VeterinarianVerificationStatus
    is_public: bool
    specialties: list[str]
    submitted_at: datetime | None
    updated_at: datetime
    document_count: int


class AdminVeterinarianListResponse(BaseModel):
    items: list[AdminVeterinarianListItem]
    total: int
    offset: int
    limit: int


class AdminVeterinarianDetailResponse(VeterinarianProfileResponse):
    user_email: str
    account_status: AccountStatus
    document_count: int


class ServiceDecisionPayload(BaseModel):
    status: VeterinarianServiceStatus
    reason: str | None = Field(default=None, max_length=4000)


class AdminReviewResponse(BaseModel):
    id: int
    reviewer_user_id: int | None
    reviewer_email: str | None
    from_status: VeterinarianVerificationStatus
    to_status: VeterinarianVerificationStatus
    reason: str | None
    created_at: datetime


class ReviewReasonPayload(BaseModel):
    reason: str = Field(min_length=1, max_length=4000)

    @field_validator("reason")
    @classmethod
    def non_blank_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("دلیل الزامی است")
        return value


def _profile_or_404(db: Session, profile_id: int) -> VeterinarianProfile:
    profile = db.get(VeterinarianProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="پرونده دامپزشک پیدا نشد")
    return profile


def _document_or_404(db: Session, profile_id: int, document_id: int) -> VeterinarianDocument:
    document = db.scalar(
        select(VeterinarianDocument).where(
            VeterinarianDocument.id == document_id,
            VeterinarianDocument.veterinarian_profile_id == profile_id,
        )
    )
    if not document:
        raise HTTPException(status_code=404, detail="سند پیدا نشد")
    return document


def _admin_detail(profile: VeterinarianProfile, db: Session) -> AdminVeterinarianDetailResponse:
    user = db.get(User, profile.user_id)
    count = db.scalar(
        select(func.count(VeterinarianDocument.id)).where(
            VeterinarianDocument.veterinarian_profile_id == profile.id
        )
    ) or 0
    data = VeterinarianProfileResponse.model_validate(profile).model_dump()
    data["profile_photo_url"] = f"/admin/veterinarians/{profile.id}/photo" if profile.profile_photo_key else None
    data["requested_services"] = [item.service_type for item in profile.service_requests]
    data["service_statuses"] = {item.service_type: item.status for item in profile.service_requests}
    return AdminVeterinarianDetailResponse(
        **data,
        user_email=user.email,
        account_status=user.account_status,
        document_count=count,
    )


@router.patch("/{profile_id}/services/{service_type}", response_model=AdminVeterinarianDetailResponse)
def decide_service(
    profile_id: int,
    service_type: VeterinarianServiceType,
    payload: ServiceDecisionPayload,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _profile_or_404(db, profile_id)
    request = db.scalar(select(VeterinarianServiceRequest).where(VeterinarianServiceRequest.veterinarian_profile_id == profile_id, VeterinarianServiceRequest.service_type == service_type))
    if not request:
        raise HTTPException(status_code=404, detail="درخواست این خدمت پیدا نشد")
    if payload.status is VeterinarianServiceStatus.rejected and not (payload.reason and payload.reason.strip()):
        raise HTTPException(status_code=422, detail="دلیل رد خدمت الزامی است")
    request.status = payload.status
    request.rejection_reason = payload.reason.strip() if payload.reason else None
    request.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return _admin_detail(profile, db)


def _transition(
    db: Session,
    profile_id: int,
    admin: User,
    target: VeterinarianVerificationStatus,
    allowed_sources: set[VeterinarianVerificationStatus],
    reason: str | None = None,
) -> VeterinarianProfile:
    profile = _profile_or_404(db, profile_id)
    previous = profile.verification_status
    if previous not in allowed_sources:
        raise HTTPException(status_code=409, detail="تغییر وضعیت در وضعیت فعلی مجاز نیست")

    now = datetime.now(timezone.utc)
    profile.verification_status = target
    profile.reviewed_at = now
    profile.is_public = False
    if target is VeterinarianVerificationStatus.rejected:
        profile.rejection_reason = reason
    else:
        profile.rejection_reason = None
    db.add(
        VeterinarianReview(
            veterinarian_profile_id=profile.id,
            reviewer_user_id=admin.id,
            from_status=previous,
            to_status=target,
            reason=reason,
        )
    )
    db.commit()
    db.refresh(profile)
    return profile


@router.get("", response_model=AdminVeterinarianListResponse)
def list_veterinarians(
    verification_status: VeterinarianVerificationStatus | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianListResponse:
    document_count = (
        select(func.count(VeterinarianDocument.id))
        .where(VeterinarianDocument.veterinarian_profile_id == VeterinarianProfile.id)
        .correlate(VeterinarianProfile)
        .scalar_subquery()
    )
    filters = []
    if verification_status:
        filters.append(VeterinarianProfile.verification_status == verification_status)
    if search and search.strip():
        filters.append(VeterinarianProfile.full_name.ilike(f"%{search.strip()}%"))

    base = select(VeterinarianProfile).join(User, User.id == VeterinarianProfile.user_id).where(*filters)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        select(VeterinarianProfile, User.email, User.account_status, document_count.label("document_count"))
        .join(User, User.id == VeterinarianProfile.user_id)
        .where(*filters)
        .order_by(
            case((VeterinarianProfile.verification_status == VeterinarianVerificationStatus.pending_review, 0), else_=1),
            VeterinarianProfile.submitted_at.desc().nullslast(),
            VeterinarianProfile.id.asc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()
    items = [
        AdminVeterinarianListItem(
            id=profile.id,
            full_name=profile.full_name,
            user_email=email,
            account_status=account_status,
            verification_status=profile.verification_status,
            is_public=profile.is_public,
            specialties=profile.specialties,
            submitted_at=profile.submitted_at,
            updated_at=profile.updated_at,
            document_count=count,
        )
        for profile, email, account_status, count in rows
    ]
    return AdminVeterinarianListResponse(items=items, total=total, offset=offset, limit=limit)


@router.get("/{profile_id}", response_model=AdminVeterinarianDetailResponse)
def get_veterinarian(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _profile_or_404(db, profile_id)
    return _admin_detail(profile, db)


@router.get("/{profile_id}/photo")
def download_veterinarian_profile_photo(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> FileResponse:
    profile = _profile_or_404(db, profile_id)
    if not profile.profile_photo_key:
        raise HTTPException(status_code=404, detail="تصویر پروفایل پیدا نشد")
    path = storage.path_for(profile.profile_photo_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="تصویر پروفایل پیدا نشد")
    return FileResponse(path)


@router.post("/{profile_id}/publish", response_model=AdminVeterinarianDetailResponse)
def publish_veterinarian(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _profile_or_404(db, profile_id)
    if profile.verification_status is not VeterinarianVerificationStatus.approved:
        raise HTTPException(status_code=409, detail="فقط پرونده تأییدشده قابل انتشار است")
    profile.public_slug = profile.public_slug or f"veterinarian-{profile.id}"
    profile.is_public = True
    db.commit()
    db.refresh(profile)
    return _admin_detail(profile, db)


@router.post("/{profile_id}/unpublish", response_model=AdminVeterinarianDetailResponse)
def unpublish_veterinarian(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _profile_or_404(db, profile_id)
    profile.is_public = False
    db.commit()
    db.refresh(profile)
    return _admin_detail(profile, db)


@router.get("/{profile_id}/documents", response_model=list[VeterinarianDocumentResponse])
def list_veterinarian_documents(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> list[VeterinarianDocument]:
    _profile_or_404(db, profile_id)
    return list(
        db.scalars(
            select(VeterinarianDocument)
            .where(VeterinarianDocument.veterinarian_profile_id == profile_id)
            .order_by(VeterinarianDocument.created_at, VeterinarianDocument.id)
        ).all()
    )


@router.get("/{profile_id}/documents/{document_id}")
def download_veterinarian_document(
    profile_id: int,
    document_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> FileResponse:
    _profile_or_404(db, profile_id)
    document = _document_or_404(db, profile_id, document_id)
    path = storage.path_for(document.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="فایل سند پیدا نشد")
    return FileResponse(path, media_type=document.content_type, filename=document.original_filename)


@router.get("/{profile_id}/reviews", response_model=list[AdminReviewResponse])
def list_veterinarian_reviews(
    profile_id: int,
    _: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> list[AdminReviewResponse]:
    _profile_or_404(db, profile_id)
    rows = db.execute(
        select(VeterinarianReview, User.email)
        .outerjoin(User, User.id == VeterinarianReview.reviewer_user_id)
        .where(VeterinarianReview.veterinarian_profile_id == profile_id)
        .order_by(VeterinarianReview.created_at, VeterinarianReview.id)
    ).all()
    return [
        AdminReviewResponse(
            id=review.id,
            reviewer_user_id=review.reviewer_user_id,
            reviewer_email=email,
            from_status=review.from_status,
            to_status=review.to_status,
            reason=review.reason,
            created_at=review.created_at,
        )
        for review, email in rows
    ]


@router.post("/{profile_id}/approve", response_model=AdminVeterinarianDetailResponse)
def approve_veterinarian(
    profile_id: int,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _transition(
        db,
        profile_id,
        admin,
        VeterinarianVerificationStatus.approved,
        {VeterinarianVerificationStatus.pending_review},
    )
    user = db.get(User, profile.user_id)
    count = db.scalar(select(func.count(VeterinarianDocument.id)).where(VeterinarianDocument.veterinarian_profile_id == profile.id)) or 0
    return AdminVeterinarianDetailResponse(
        **VeterinarianProfileResponse.model_validate(profile).model_dump(),
        user_email=user.email,
        account_status=user.account_status,
        document_count=count,
    )


@router.post("/{profile_id}/reject", response_model=AdminVeterinarianDetailResponse)
def reject_veterinarian(
    profile_id: int,
    payload: ReviewReasonPayload,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _transition(
        db,
        profile_id,
        admin,
        VeterinarianVerificationStatus.rejected,
        {VeterinarianVerificationStatus.pending_review},
        payload.reason,
    )
    user = db.get(User, profile.user_id)
    count = db.scalar(select(func.count(VeterinarianDocument.id)).where(VeterinarianDocument.veterinarian_profile_id == profile.id)) or 0
    return AdminVeterinarianDetailResponse(
        **VeterinarianProfileResponse.model_validate(profile).model_dump(),
        user_email=user.email,
        account_status=user.account_status,
        document_count=count,
    )


@router.post("/{profile_id}/suspend", response_model=AdminVeterinarianDetailResponse)
def suspend_veterinarian(
    profile_id: int,
    payload: ReviewReasonPayload,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _transition(
        db,
        profile_id,
        admin,
        VeterinarianVerificationStatus.suspended,
        {VeterinarianVerificationStatus.approved},
        payload.reason,
    )
    user = db.get(User, profile.user_id)
    count = db.scalar(select(func.count(VeterinarianDocument.id)).where(VeterinarianDocument.veterinarian_profile_id == profile.id)) or 0
    return AdminVeterinarianDetailResponse(
        **VeterinarianProfileResponse.model_validate(profile).model_dump(),
        user_email=user.email,
        account_status=user.account_status,
        document_count=count,
    )


@router.post("/{profile_id}/reinstate", response_model=AdminVeterinarianDetailResponse)
def reinstate_veterinarian(
    profile_id: int,
    admin: User = Depends(require_roles(UserRole.admin)),
    db: Session = Depends(get_db),
) -> AdminVeterinarianDetailResponse:
    profile = _transition(
        db,
        profile_id,
        admin,
        VeterinarianVerificationStatus.approved,
        {VeterinarianVerificationStatus.suspended},
    )
    user = db.get(User, profile.user_id)
    count = db.scalar(select(func.count(VeterinarianDocument.id)).where(VeterinarianDocument.veterinarian_profile_id == profile.id)) or 0
    return AdminVeterinarianDetailResponse(
        **VeterinarianProfileResponse.model_validate(profile).model_dump(),
        user_email=user.email,
        account_status=user.account_status,
        document_count=count,
    )
