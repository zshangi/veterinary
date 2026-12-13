from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import Appointment, AppointmentStatus, ConsultationSession, User, UserRole, VeterinarianProfile

router = APIRouter(prefix="/admin/veterinarians", tags=["admin veterinarian performance"])


class VetPerformanceRow(BaseModel):
    appointment_id: int
    veterinarian_name: str
    appointment_date: date
    start_at: datetime
    end_at: datetime
    status: AppointmentStatus
    duration_minutes: int | None


@router.get("/{profile_id}/performance", response_model=list[VetPerformanceRow])
def veterinarian_performance(profile_id: int, admin: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    profile = db.get(VeterinarianProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="پرونده دامپزشک پیدا نشد")
    appointments = db.scalars(select(Appointment).where(Appointment.veterinarian_profile_id == profile_id).order_by(Appointment.start_at.desc())).all()
    rows = []
    for appointment in appointments:
        session = db.scalar(select(ConsultationSession).where(ConsultationSession.appointment_id == appointment.id))
        duration = None
        if session and session.started_at and session.ended_at:
            duration = max(0, round((session.ended_at - session.started_at).total_seconds() / 60))
        rows.append(VetPerformanceRow(appointment_id=appointment.id, veterinarian_name=profile.full_name, appointment_date=appointment.start_at, start_at=appointment.start_at, end_at=appointment.end_at, status=appointment.status, duration_minutes=duration))
    return rows
