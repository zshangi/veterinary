import json
from datetime import date, datetime, time, timedelta
from typing import Annotated
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import User, VeterinarianProfile, VeterinarianServiceType, NutritionAvailability, VeterinarianAvailability
from app.services.appointments import available_slots, veterinarian_zone
from app.services.veterinarian_eligibility import eligible_service_clause, eligible_veterinarian_clause
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage

router = APIRouter(prefix="/public/veterinarians", tags=["public veterinarians"])


class PublicVeterinarianSummary(BaseModel):
    slug: str
    full_name: str
    profile_photo_url: str | None = None
    biography: str | None = None
    experience_years: int
    specialties: list[str]
    languages: list[str]
    availability_periods: list[dict] = Field(default_factory=list)


class PublicVeterinarianDetail(PublicVeterinarianSummary):
    veterinary_degree: str
    university: str
    graduation_year: int
    consultation_description: str | None = None
    clinic_name: str | None = None
    clinic_address: str | None = None
    clinic_phone: str | None = None


class PublicVeterinarianPage(BaseModel):
    items: list[PublicVeterinarianSummary]
    total: int
    offset: int
    limit: int


class PublicAvailabilitySearchItem(PublicVeterinarianSummary):
    matching_slots: list[dict[str, datetime]] = Field(default_factory=list)


class PublicAvailabilitySearchPage(BaseModel):
    items: list[PublicAvailabilitySearchItem]
    total: int
    offset: int
    limit: int
    search_window_days: int | None = None


def _summary(profile: VeterinarianProfile, service: VeterinarianServiceType = VeterinarianServiceType.online_visit) -> PublicVeterinarianSummary:
    periods = profile.nutrition_availability_periods if service is VeterinarianServiceType.nutrition_consultation else profile.availability_periods
    return PublicVeterinarianSummary(
        slug=profile.public_slug,
        full_name=profile.full_name,
        profile_photo_url=f"/public/veterinarians/{profile.public_slug}/photo" if profile.profile_photo_key else None,
        biography=profile.biography,
        experience_years=profile.experience_years,
        specialties=profile.specialties or [],
        languages=profile.languages or [],
        availability_periods=[
            {"weekday": item.weekday, "start_time": item.start_time, "end_time": item.end_time, "slot_duration_minutes": item.slot_duration_minutes}
            for item in sorted(periods, key=lambda item: (item.weekday, item.start_time))
            if item.is_active
        ],
    )


def _slots_for_search(profile: VeterinarianProfile, db: Session, requested_date: date | None, requested_time: time | None, service: VeterinarianServiceType) -> list[dict[str, datetime]]:
    if requested_date:
        candidates = available_slots(db, profile, requested_date, NutritionAvailability if service is VeterinarianServiceType.nutrition_consultation else VeterinarianAvailability)
        if requested_time is None:
            return candidates
        zone = veterinarian_zone(profile)
        return [slot for slot in candidates if slot["start_at"].astimezone(zone).time().replace(second=0, microsecond=0) == requested_time]
    if requested_time:
        today = datetime.now(veterinarian_zone(profile)).date()
        matches: list[dict[str, datetime]] = []
        for day_offset in range(7):
            matches.extend(_slots_for_search(profile, db, today + timedelta(days=day_offset), requested_time, service))
        return matches
    # Keep the no-filter view useful without exposing a large calendar payload.
    today = datetime.now(veterinarian_zone(profile)).date()
    upcoming: list[dict[str, datetime]] = []
    for day_offset in range(7):
        upcoming.extend(available_slots(db, profile, today + timedelta(days=day_offset), NutritionAvailability if service is VeterinarianServiceType.nutrition_consultation else VeterinarianAvailability))
        if len(upcoming) >= 3:
            break
    return upcoming[:3]


@router.get("/availability-search", response_model=PublicAvailabilitySearchPage)
def search_public_availability(
    service: Annotated[VeterinarianServiceType, Query()] = VeterinarianServiceType.online_visit,
    requested_date: Annotated[date | None, Query(alias="date")] = None,
    requested_time: Annotated[time | None, Query(alias="time")] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
) -> PublicAvailabilitySearchPage:
    profiles = list(db.scalars(
        select(VeterinarianProfile)
        .join(User, User.id == VeterinarianProfile.user_id)
        .where(eligible_service_clause(service), VeterinarianProfile.public_slug.is_not(None))
        .order_by(VeterinarianProfile.full_name.asc(), VeterinarianProfile.id.asc())
    ).all())
    filtered: list[PublicAvailabilitySearchItem] = []
    for profile in profiles:
        slots = _slots_for_search(profile, db, requested_date, requested_time, service)
        if requested_date or requested_time:
            if not slots:
                continue
        filtered.append(PublicAvailabilitySearchItem(**_summary(profile, service).model_dump(), matching_slots=slots))
    return PublicAvailabilitySearchPage(
        items=filtered[offset:offset + limit], total=len(filtered), offset=offset, limit=limit,
        search_window_days=7 if requested_time and not requested_date else None,
    )


@router.get("", response_model=PublicVeterinarianPage)
def list_public_veterinarians(
    service: Annotated[VeterinarianServiceType, Query()] = VeterinarianServiceType.online_visit,
    search: Annotated[str | None, Query(max_length=120)] = None,
    specialty: Annotated[str | None, Query(max_length=120)] = None,
    requested_date: Annotated[date | None, Query(alias="date")] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
) -> PublicVeterinarianPage:
    filters = [
        eligible_service_clause(service),
        VeterinarianProfile.public_slug.is_not(None),
    ]
    if search and search.strip():
        filters.append(VeterinarianProfile.full_name.ilike(f"%{search.strip()}%"))
    if specialty and specialty.strip():
        # PostgreSQL stores the JSON text as Unicode while SQLite test fixtures
        # may escape non-ASCII characters; support both representations.
        encoded = json.dumps(specialty.strip(), ensure_ascii=True)[1:-1]
        specialties_text = cast(VeterinarianProfile.specialties, String)
        filters.append(or_(specialties_text.ilike(f"%{specialty.strip()}%"), specialties_text.ilike(f"%{encoded}%")))

    base = select(VeterinarianProfile).join(User, User.id == VeterinarianProfile.user_id).where(*filters)
    if requested_date:
        profiles = list(db.scalars(base.order_by(VeterinarianProfile.full_name.asc(), VeterinarianProfile.id.asc())).all())
        profiles = [profile for profile in profiles if _slots_for_search(profile, db, requested_date, None, service)]
        total = len(profiles)
        profiles = profiles[offset:offset + limit]
    else:
        total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
        profiles = list(
            db.scalars(
                base.order_by(VeterinarianProfile.full_name.asc(), VeterinarianProfile.id.asc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
    return PublicVeterinarianPage(
        items=[_summary(profile, service) for profile in profiles], total=total, offset=offset, limit=limit
    )


@router.get("/{slug}/photo")
def get_public_veterinarian_photo(
    slug: str,
    service: Annotated[VeterinarianServiceType, Query()] = VeterinarianServiceType.online_visit,
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
) -> FileResponse:
    profile = db.scalar(
        select(VeterinarianProfile)
        .join(User, User.id == VeterinarianProfile.user_id)
        .where(eligible_veterinarian_clause(), VeterinarianProfile.public_slug == slug)
    )
    if not profile or not profile.profile_photo_key:
        raise HTTPException(status_code=404, detail="تصویر دامپزشک پیدا نشد")
    path = storage.path_for(profile.profile_photo_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="تصویر دامپزشک پیدا نشد")
    return FileResponse(path)


@router.get("/{slug}", response_model=PublicVeterinarianDetail)
def get_public_veterinarian(slug: str, service: Annotated[VeterinarianServiceType, Query()] = VeterinarianServiceType.online_visit, db: Session = Depends(get_db)) -> PublicVeterinarianDetail:
    profile = db.scalar(
        select(VeterinarianProfile)
        .join(User, User.id == VeterinarianProfile.user_id)
        .where(
            eligible_service_clause(service),
            VeterinarianProfile.public_slug == slug,
        )
    )
    if not profile:
        raise HTTPException(status_code=404, detail="دامپزشک پیدا نشد")
    return PublicVeterinarianDetail(
        **_summary(profile, service).model_dump(),
        veterinary_degree=profile.veterinary_degree,
        university=profile.university,
        graduation_year=profile.graduation_year,
        consultation_description=profile.consultation_description,
        clinic_name=profile.clinic_name,
        clinic_address=profile.clinic_address,
        clinic_phone=profile.clinic_phone,
    )
