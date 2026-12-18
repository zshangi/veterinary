from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_active_user, require_roles
from app.db.session import get_db
from app.models import (
    AccountStatus,
    Appointment,
    AppointmentStatus,
    AvailabilityException,
    AvailabilityExceptionType,
    Conversation,
    ConsultationEndReason,
    ConsultationSession,
    ConsultationSessionStatus,
    Pet,
    User,
    UserRole,
    VeterinarianAvailability,
    VeterinarianProfile,
    VeterinarianServiceRequest,
    VeterinarianServiceStatus,
    VeterinarianServiceType,
    NutritionAvailability,
)
from app.services.appointments import ACTIVE_APPOINTMENT_STATUSES, available_slots, ensure_status_transition
from app.services.veterinarian_eligibility import eligible_service_clause

vet_router = APIRouter(prefix="/veterinarians/me", tags=["veterinarian appointments"])
public_router = APIRouter(prefix="/public/veterinarians", tags=["public availability"])
customer_router = APIRouter(prefix="/appointments", tags=["customer appointments"])


class AvailabilityPeriodPayload(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    slot_duration_minutes: int = Field(ge=5, le=240)
    break_start_time: time | None = None
    break_end_time: time | None = None
    is_active: bool = True

    @field_validator("end_time")
    @classmethod
    def same_day_period(cls, value: time, info):
        start = info.data.get("start_time")
        if start and value <= start:
            raise ValueError("ساعت پایان باید بعد از ساعت شروع باشد")
        return value

    @field_validator("break_end_time")
    @classmethod
    def valid_break(cls, value: time | None, info):
        start = info.data.get("break_start_time")
        if value and (not start or value <= start):
            raise ValueError("بازه استراحت معتبر نیست")
        period_start = info.data.get("start_time")
        period_end = info.data.get("end_time")
        if value and period_start and period_end and not (period_start <= start < value <= period_end):
            raise ValueError("بازه استراحت باید داخل زمان کاری باشد")
        return value


class AvailabilityUpdate(BaseModel):
    timezone: str = Field(min_length=1, max_length=64)
    periods: list[AvailabilityPeriodPayload] = Field(default_factory=list, max_length=100)


class AvailabilityResponse(BaseModel):
    timezone: str
    periods: list[AvailabilityPeriodPayload]


class ExceptionPayload(BaseModel):
    date: date
    start_time: time | None = None
    end_time: time | None = None
    exception_type: AvailabilityExceptionType
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("end_time")
    @classmethod
    def valid_range(cls, value: time | None, info):
        start = info.data.get("start_time")
        if value and (not start or value <= start):
            raise ValueError("بازه زمانی معتبر نیست")
        return value


class ExceptionResponse(ExceptionPayload):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PublicSlot(BaseModel):
    start_at: datetime
    end_at: datetime


class AppointmentCreate(BaseModel):
    veterinarian_profile_id: int | None = Field(default=None, gt=0)
    veterinarian_slug: str | None = Field(default=None, min_length=1, max_length=160)
    pet_id: int = Field(gt=0)
    appointment_date: date
    start_at: datetime
    consultation_type: str = Field(min_length=1, max_length=120)
    customer_note: str | None = Field(default=None, max_length=2000)
    service_type: VeterinarianServiceType = VeterinarianServiceType.online_visit

    @field_validator("start_at")
    @classmethod
    def timezone_required(cls, value: datetime):
        if value.tzinfo is None:
            raise ValueError("زمان نوبت باید منطقه زمانی داشته باشد")
        return value


class AppointmentStatusUpdate(BaseModel):
    status: AppointmentStatus
    veterinarian_note: str | None = Field(default=None, max_length=2000)
    cancellation_reason: str | None = Field(default=None, max_length=1000)


class AppointmentResponse(BaseModel):
    id: int
    customer_id: int
    veterinarian_profile_id: int
    pet_id: int
    appointment_date: date
    start_at: datetime
    end_at: datetime
    consultation_type: str
    service_type: VeterinarianServiceType
    status: AppointmentStatus
    customer_note: str | None
    veterinarian_note: str | None
    cancellation_reason: str | None
    veterinarian_name: str | None = None
    pet_name: str | None = None
    created_at: datetime
    updated_at: datetime
    chat_history_expires_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class AppointmentReminder(BaseModel):
    appointment_id: int
    title: str
    starts_at: datetime
    status: AppointmentStatus
    message: str


def _reminder(item: Appointment, *, veterinarian: bool) -> AppointmentReminder:
    status_text = {
        AppointmentStatus.pending: "در انتظار بررسی دامپزشک",
        AppointmentStatus.confirmed: "تأیید شده",
        AppointmentStatus.rejected: "رد شده",
        AppointmentStatus.cancelled_by_customer: "توسط مشتری لغو شده",
        AppointmentStatus.cancelled_by_veterinarian: "توسط دامپزشک لغو شده",
        AppointmentStatus.completed: "انجام شده",
        AppointmentStatus.no_show: "عدم مراجعه",
    }[item.status]
    name = item.pet.name if veterinarian and item.pet else item.veterinarian_profile.full_name if item.veterinarian_profile else "نوبت آنلاین"
    return AppointmentReminder(appointment_id=item.id, title=name, starts_at=item.start_at, status=item.status, message=status_text)


def _appointment_response(appointment: Appointment) -> AppointmentResponse:
    return AppointmentResponse(
        **{key: getattr(appointment, key) for key in (
            "id", "customer_id", "veterinarian_profile_id", "pet_id", "appointment_date", "start_at", "end_at",
            "consultation_type", "service_type", "status", "customer_note", "veterinarian_note", "cancellation_reason", "created_at", "updated_at",
        )},
        veterinarian_name=appointment.veterinarian_profile.full_name if appointment.veterinarian_profile else None,
        pet_name=appointment.pet.name if appointment.pet else None,
        chat_history_expires_at=appointment.consultation_session.history_expires_at if appointment.consultation_session else None,
    )


def _my_profile(db: Session, user: User) -> VeterinarianProfile:
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.user_id == user.id))
    if not profile:
        raise HTTPException(status_code=404, detail="پروفایل دامپزشک پیدا نشد")
    return profile


@vet_router.get("/availability", response_model=AvailabilityResponse)
def get_availability(user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    periods = db.scalars(select(VeterinarianAvailability).where(VeterinarianAvailability.veterinarian_profile_id == profile.id).order_by(VeterinarianAvailability.weekday, VeterinarianAvailability.start_time)).all()
    return AvailabilityResponse(timezone=profile.timezone, periods=[AvailabilityPeriodPayload.model_validate(item, from_attributes=True) for item in periods])


@vet_router.put("/availability", response_model=AvailabilityResponse)
def update_availability(payload: AvailabilityUpdate, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="منطقه زمانی معتبر نیست") from exc
    profile = _my_profile(db, user)
    db.query(VeterinarianAvailability).filter(VeterinarianAvailability.veterinarian_profile_id == profile.id).delete(synchronize_session=False)
    profile.timezone = payload.timezone
    for period in payload.periods:
        db.add(VeterinarianAvailability(veterinarian_profile_id=profile.id, **period.model_dump()))
    db.commit()
    return get_availability(user, db)


@vet_router.get("/nutrition-availability", response_model=AvailabilityResponse)
def get_nutrition_availability(user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    periods = db.scalars(select(NutritionAvailability).where(NutritionAvailability.veterinarian_profile_id == profile.id).order_by(NutritionAvailability.weekday, NutritionAvailability.start_time)).all()
    return AvailabilityResponse(timezone=profile.timezone, periods=[AvailabilityPeriodPayload.model_validate(item, from_attributes=True) for item in periods])


@vet_router.put("/nutrition-availability", response_model=AvailabilityResponse)
def update_nutrition_availability(payload: AvailabilityUpdate, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="منطقه زمانی معتبر نیست") from exc
    profile = _my_profile(db, user)
    request = db.scalar(select(VeterinarianServiceRequest).where(VeterinarianServiceRequest.veterinarian_profile_id == profile.id, VeterinarianServiceRequest.service_type == VeterinarianServiceType.nutrition_consultation))
    if not request:
        raise HTTPException(status_code=403, detail="ابتدا مشاوره تغذیه را در پرونده خود درخواست کنید")
    db.query(NutritionAvailability).filter(NutritionAvailability.veterinarian_profile_id == profile.id).delete(synchronize_session=False)
    profile.timezone = payload.timezone
    for period in payload.periods:
        db.add(NutritionAvailability(veterinarian_profile_id=profile.id, **period.model_dump()))
    db.commit()
    return get_nutrition_availability(user, db)


@vet_router.get("/availability/exceptions", response_model=list[ExceptionResponse])
def list_exceptions(user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    return list(db.scalars(select(AvailabilityException).where(AvailabilityException.veterinarian_profile_id == profile.id).order_by(AvailabilityException.date, AvailabilityException.id)).all())


@vet_router.post("/availability/exceptions", response_model=ExceptionResponse, status_code=status.HTTP_201_CREATED)
def add_exception(payload: ExceptionPayload, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    item = AvailabilityException(veterinarian_profile_id=profile.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@vet_router.delete("/availability/exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exception(exception_id: int, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    item = db.scalar(select(AvailabilityException).where(AvailabilityException.id == exception_id, AvailabilityException.veterinarian_profile_id == profile.id))
    if not item:
        raise HTTPException(status_code=404, detail="استثنا پیدا نشد")
    db.delete(item)
    db.commit()


@public_router.get("/{slug}/availability", response_model=list[PublicSlot])
def public_availability(slug: str, date: Annotated[date, Query(alias="date")], db: Session = Depends(get_db)):
    service = VeterinarianServiceType.online_visit
    profile = db.scalar(select(VeterinarianProfile).join(User, User.id == VeterinarianProfile.user_id).where(eligible_service_clause(service), VeterinarianProfile.public_slug == slug))
    if not profile:
        raise HTTPException(status_code=404, detail="دامپزشک پیدا نشد")
    return available_slots(db, profile, date)


@public_router.get("/{slug}/nutrition-availability", response_model=list[PublicSlot])
def public_nutrition_availability(slug: str, date: Annotated[date, Query(alias="date")], db: Session = Depends(get_db)):
    profile = db.scalar(select(VeterinarianProfile).join(User, User.id == VeterinarianProfile.user_id).where(eligible_service_clause(VeterinarianServiceType.nutrition_consultation), VeterinarianProfile.public_slug == slug))
    if not profile:
        raise HTTPException(status_code=404, detail="مشاور تغذیه پیدا نشد")
    return available_slots(db, profile, date, NutritionAvailability)


@customer_router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def create_appointment(payload: AppointmentCreate, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    pet = db.scalar(select(Pet).where(Pet.id == payload.pet_id, Pet.owner_id == user.id))
    if not pet:
        raise HTTPException(status_code=404, detail="حیوان خانگی پیدا نشد")
    profile_query = select(VeterinarianProfile).join(User, User.id == VeterinarianProfile.user_id).where(eligible_service_clause(payload.service_type)).with_for_update()
    if payload.veterinarian_slug:
        profile_query = profile_query.where(VeterinarianProfile.public_slug == payload.veterinarian_slug)
    elif payload.veterinarian_profile_id:
        profile_query = profile_query.where(VeterinarianProfile.id == payload.veterinarian_profile_id)
    else:
        raise HTTPException(status_code=422, detail="دامپزشک مشخص نشده است")
    profile = db.scalar(profile_query)
    if not profile:
        raise HTTPException(status_code=404, detail="دامپزشک پیدا نشد")
    service_request = db.scalar(select(VeterinarianServiceRequest).where(VeterinarianServiceRequest.veterinarian_profile_id == profile.id, VeterinarianServiceRequest.service_type == payload.service_type, VeterinarianServiceRequest.status == VeterinarianServiceStatus.approved))
    if not service_request and payload.service_type is VeterinarianServiceType.nutrition_consultation:
        raise HTTPException(status_code=403, detail="این خدمت هنوز برای دامپزشک فعال نشده است")
    requested_start = payload.start_at.astimezone(timezone.utc) if payload.start_at.tzinfo else payload.start_at.replace(tzinfo=timezone.utc)
    slots = available_slots(db, profile, payload.appointment_date, NutritionAvailability if payload.service_type is VeterinarianServiceType.nutrition_consultation else VeterinarianAvailability)
    selected_slot = next((slot for slot in slots if slot["start_at"] == requested_start), None)
    if not selected_slot:
        raise HTTPException(status_code=409, detail="این زمان دیگر در دسترس نیست")
    appointment = Appointment(customer_id=user.id, veterinarian_profile_id=profile.id, pet_id=pet.id, appointment_date=payload.appointment_date, start_at=requested_start, end_at=selected_slot["end_at"], consultation_type=payload.consultation_type.strip(), service_type=payload.service_type, customer_note=payload.customer_note)
    db.add(appointment)
    db.flush()
    db.add(Conversation(appointment_id=appointment.id))
    db.add(ConsultationSession(appointment_id=appointment.id))
    db.commit()
    db.refresh(appointment)
    return _appointment_response(appointment)


def _customer_appointments(db: Session, user: User):
    return db.scalars(select(Appointment).where(Appointment.customer_id == user.id).order_by(Appointment.start_at.desc())).all()


@customer_router.get("/me", response_model=list[AppointmentResponse])
def list_customer_appointments(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    return [_appointment_response(item) for item in _customer_appointments(db, user)]


@customer_router.get("/reminders", response_model=list[AppointmentReminder])
def customer_reminders(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    items = _customer_appointments(db, user)
    return [_reminder(item, veterinarian=False) for item in items[:20]]


@customer_router.get("/me/{appointment_id}", response_model=AppointmentResponse)
def get_customer_appointment(appointment_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.customer_id == user.id))
    if not item:
        raise HTTPException(status_code=404, detail="نوبت پیدا نشد")
    return _appointment_response(item)


@customer_router.post("/me/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_customer_appointment(appointment_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.customer_id == user.id).with_for_update())
    if not item:
        raise HTTPException(status_code=404, detail="نوبت پیدا نشد")
    ensure_status_transition(item.status, AppointmentStatus.cancelled_by_customer)
    item.status = AppointmentStatus.cancelled_by_customer
    db.commit()
    return _appointment_response(item)


@vet_router.get("/appointments", response_model=list[AppointmentResponse])
def list_vet_appointments(user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    items = list(db.scalars(select(Appointment).where(Appointment.veterinarian_profile_id == profile.id).order_by(Appointment.start_at.desc())).all())
    changed = False
    now = datetime.now(timezone.utc)
    for item in items:
        if item.status is AppointmentStatus.confirmed and item.end_at <= now:
            item.status = AppointmentStatus.completed
            changed = True
    if changed: db.commit()
    return [_appointment_response(item) for item in items]


@vet_router.get("/reminders", response_model=list[AppointmentReminder])
def veterinarian_reminders(user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    items = db.scalars(select(Appointment).where(Appointment.veterinarian_profile_id == profile.id).order_by(Appointment.start_at.desc()).limit(20)).all()
    return [_reminder(item, veterinarian=True) for item in items]


@vet_router.get("/appointments/{appointment_id}", response_model=AppointmentResponse)
def get_vet_appointment(appointment_id: int, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    item = db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.veterinarian_profile_id == profile.id))
    if not item:
        raise HTTPException(status_code=404, detail="نوبت پیدا نشد")
    return _appointment_response(item)


@vet_router.patch("/appointments/{appointment_id}/status", response_model=AppointmentResponse)
def update_vet_appointment(appointment_id: int, payload: AppointmentStatusUpdate, user: User = Depends(require_roles(UserRole.veterinarian)), db: Session = Depends(get_db)):
    profile = _my_profile(db, user)
    item = db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.veterinarian_profile_id == profile.id).with_for_update())
    if not item:
        raise HTTPException(status_code=404, detail="نوبت پیدا نشد")
    ensure_status_transition(item.status, payload.status)
    if payload.status == AppointmentStatus.cancelled_by_customer:
        raise HTTPException(status_code=403, detail="این وضعیت توسط مشتری ثبت می‌شود")
    if payload.status in {AppointmentStatus.completed, AppointmentStatus.no_show}:
        raise HTTPException(status_code=403, detail="تکمیل یا عدم مراجعه به‌صورت خودکار توسط سیستم ثبت می‌شود")
    if payload.status in {AppointmentStatus.cancelled_by_veterinarian, AppointmentStatus.rejected} and not (payload.cancellation_reason or payload.veterinarian_note):
        raise HTTPException(status_code=422, detail="دلیل این تغییر وضعیت الزامی است")
    item.status = payload.status
    if payload.status is AppointmentStatus.completed and item.consultation_session and item.consultation_session.status is not ConsultationSessionStatus.ended:
        ended_at = datetime.now(timezone.utc)
        item.consultation_session.status = ConsultationSessionStatus.ended
        item.consultation_session.ended_at = ended_at
        item.consultation_session.ended_by = user.id
        item.consultation_session.end_reason = ConsultationEndReason.veterinarian_ended
        item.consultation_session.history_expires_at = ended_at + timedelta(hours=48)
    item.veterinarian_note = payload.veterinarian_note
    item.cancellation_reason = payload.cancellation_reason
    db.commit()
    return _appointment_response(item)
