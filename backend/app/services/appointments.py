from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    AppointmentStatus,
    AvailabilityException,
    AvailabilityExceptionType,
    VeterinarianAvailability,
    NutritionAvailability,
    VeterinarianProfile,
)

ACTIVE_APPOINTMENT_STATUSES = {AppointmentStatus.pending, AppointmentStatus.confirmed}
STATUS_TRANSITIONS = {
    AppointmentStatus.pending: {AppointmentStatus.confirmed, AppointmentStatus.rejected, AppointmentStatus.cancelled_by_customer, AppointmentStatus.cancelled_by_veterinarian},
    AppointmentStatus.confirmed: {AppointmentStatus.cancelled_by_customer, AppointmentStatus.cancelled_by_veterinarian, AppointmentStatus.completed, AppointmentStatus.no_show},
}


def veterinarian_zone(profile: VeterinarianProfile) -> ZoneInfo:
    try:
        return ZoneInfo(profile.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="منطقه زمانی دامپزشک معتبر نیست") from exc


def utc_from_local(local_date: date, local_time: time, zone: ZoneInfo) -> datetime:
    return datetime.combine(local_date, local_time, tzinfo=zone).astimezone(timezone.utc)


def _periods_for_date(db: Session, profile: VeterinarianProfile, requested_date: date, availability_model=VeterinarianAvailability) -> list[tuple[time, time, int, time | None, time | None]]:
    periods = [
        (period.start_time, period.end_time, period.slot_duration_minutes, period.break_start_time, period.break_end_time)
        for period in db.scalars(
            select(availability_model).where(
                availability_model.veterinarian_profile_id == profile.id,
                # The UI week is Persian: Saturday=0, Sunday=1, ... Friday=6.
                availability_model.weekday == (requested_date.weekday() + 2) % 7,
                or_(availability_model.is_active.is_(True), availability_model.is_active.is_(None)),
            )
        ).all()
    ]
    exceptions = list(
        db.scalars(
            select(AvailabilityException).where(
                AvailabilityException.veterinarian_profile_id == profile.id,
                AvailabilityException.date == requested_date,
            )
        ).all()
    )
    if any(item.exception_type is AvailabilityExceptionType.unavailable and item.start_time is None for item in exceptions):
        return []
    for item in exceptions:
        if item.exception_type is AvailabilityExceptionType.available and item.start_time is not None and item.end_time is not None:
            periods.append((item.start_time, item.end_time, 30, None, None))
    for item in exceptions:
        if item.exception_type is AvailabilityExceptionType.unavailable and item.start_time is not None and item.end_time is not None:
            remaining = []
            for start, end, duration, break_start, break_end in periods:
                if end <= item.start_time or start >= item.end_time:
                    remaining.append((start, end, duration, break_start, break_end))
                    continue
                if start < item.start_time:
                    remaining.append((start, item.start_time, duration, break_start, min(break_end, item.start_time) if break_end else None))
                if item.end_time < end:
                    remaining.append((item.end_time, end, duration, max(break_start, item.end_time) if break_start else None, break_end))
            periods = remaining
    return periods


def available_slots(db: Session, profile: VeterinarianProfile, requested_date: date, availability_model=VeterinarianAvailability) -> list[dict[str, datetime]]:
    if requested_date < datetime.now(veterinarian_zone(profile)).date():
        return []
    zone = veterinarian_zone(profile)
    periods = _periods_for_date(db, profile, requested_date, availability_model)
    appointments = list(
        db.scalars(
            select(Appointment).where(
                Appointment.veterinarian_profile_id == profile.id,
                Appointment.appointment_date == requested_date,
                Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            )
        ).all()
    )
    now_utc = datetime.now(timezone.utc)
    slots: list[dict[str, datetime]] = []
    for start_time, end_time, duration, break_start, break_end in periods:
        current = start_time
        while datetime.combine(requested_date, current) + timedelta(minutes=duration) <= datetime.combine(requested_date, end_time):
            candidate_start = current
            slot_start = utc_from_local(requested_date, current, zone)
            slot_end = slot_start + timedelta(minutes=duration)
            current = (datetime.combine(requested_date, current) + timedelta(minutes=duration)).time()
            if slot_start <= now_utc:
                continue
            if break_start and break_end and candidate_start < break_end and current > break_start:
                continue
            if any(
                slot_start < (item.end_at if item.end_at.tzinfo else item.end_at.replace(tzinfo=timezone.utc))
                and slot_end > (item.start_at if item.start_at.tzinfo else item.start_at.replace(tzinfo=timezone.utc))
                for item in appointments
            ):
                continue
            slots.append({"start_at": slot_start, "end_at": slot_end})
    return sorted(slots, key=lambda item: item["start_at"])


def ensure_status_transition(current: AppointmentStatus, target: AppointmentStatus) -> None:
    if target not in STATUS_TRANSITIONS.get(current, set()):
        raise HTTPException(status_code=409, detail="تغییر وضعیت نوبت مجاز نیست")
