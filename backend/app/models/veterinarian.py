from datetime import date, datetime, time
import enum

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Integer, JSON, String, Text, Time, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class VeterinarianVerificationStatus(str, enum.Enum):
    draft = "draft"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"
    suspended = "suspended"


class VeterinarianDocumentType(str, enum.Enum):
    license = "license"
    degree = "degree"
    certificate = "certificate"
    supporting = "supporting"


class VeterinarianServiceType(str, enum.Enum):
    online_visit = "online_visit"
    nutrition_consultation = "nutrition_consultation"


class VeterinarianServiceStatus(str, enum.Enum):
    requested = "requested"
    approved = "approved"
    rejected = "rejected"


class VeterinarianProfile(Base):
    __tablename__ = "veterinarian_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    profile_photo_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    biography: Mapped[str | None] = mapped_column(Text, nullable=True)
    veterinary_degree: Mapped[str] = mapped_column(String(160))
    university: Mapped[str] = mapped_column(String(200))
    graduation_year: Mapped[int] = mapped_column(Integer)
    experience_years: Mapped[int] = mapped_column(Integer)
    license_number: Mapped[str] = mapped_column(String(120))
    license_issuing_authority: Mapped[str] = mapped_column(String(200))
    specialties: Mapped[list[str]] = mapped_column(JSON, default=list)
    languages: Mapped[list[str]] = mapped_column(JSON, default=list)
    consultation_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinic_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    clinic_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    clinic_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    public_slug: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    verification_status: Mapped[VeterinarianVerificationStatus] = mapped_column(
        Enum(VeterinarianVerificationStatus, name="veterinarian_verification_status"),
        default=VeterinarianVerificationStatus.draft,
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship()
    documents: Mapped[list["VeterinarianDocument"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["VeterinarianReview"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="VeterinarianReview.created_at"
    )
    availability_periods: Mapped[list["VeterinarianAvailability"]] = relationship(
        back_populates="veterinarian_profile", cascade="all, delete-orphan"
    )
    availability_exceptions: Mapped[list["AvailabilityException"]] = relationship(
        back_populates="veterinarian_profile", cascade="all, delete-orphan"
    )
    service_requests: Mapped[list["VeterinarianServiceRequest"]] = relationship(
        back_populates="veterinarian_profile", cascade="all, delete-orphan"
    )
    nutrition_availability_periods: Mapped[list["NutritionAvailability"]] = relationship(
        back_populates="veterinarian_profile", cascade="all, delete-orphan"
    )
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="veterinarian_profile")


class VeterinarianDocument(Base):
    __tablename__ = "veterinarian_documents"
    __table_args__ = (
        CheckConstraint(
            "byte_size > 0 AND byte_size <= 10485760",
            name="ck_veterinarian_documents_byte_size",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(
        ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[VeterinarianDocumentType] = mapped_column(
        Enum(VeterinarianDocumentType, name="veterinarian_document_type")
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    byte_size: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(1024), unique=True)
    checksum_sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    profile: Mapped[VeterinarianProfile] = relationship(back_populates="documents")
    uploaded_by: Mapped[User | None] = relationship(foreign_keys=[uploaded_by_user_id])


class VeterinarianReview(Base):
    __tablename__ = "veterinarian_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(
        ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True
    )
    reviewer_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    from_status: Mapped[VeterinarianVerificationStatus] = mapped_column(
        Enum(VeterinarianVerificationStatus, name="veterinarian_verification_status")
    )
    to_status: Mapped[VeterinarianVerificationStatus] = mapped_column(
        Enum(VeterinarianVerificationStatus, name="veterinarian_verification_status")
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    profile: Mapped[VeterinarianProfile] = relationship(back_populates="reviews")
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewer_user_id])


class AvailabilityExceptionType(str, enum.Enum):
    unavailable = "unavailable"
    available = "available"


class VeterinarianAvailability(Base):
    __tablename__ = "veterinarian_availability"
    __table_args__ = (
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_veterinarian_availability_weekday"),
        CheckConstraint("slot_duration_minutes > 0 AND slot_duration_minutes <= 1440", name="ck_veterinarian_availability_duration"),
        CheckConstraint("end_time > start_time", name="ck_veterinarian_availability_time_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(
        ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    slot_duration_minutes: Mapped[int] = mapped_column(Integer)
    break_start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    veterinarian_profile: Mapped[VeterinarianProfile] = relationship(back_populates="availability_periods")


class VeterinarianServiceRequest(Base):
    __tablename__ = "veterinarian_service_requests"
    __table_args__ = (UniqueConstraint("veterinarian_profile_id", "service_type", name="uq_vet_service_request"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True)
    service_type: Mapped[VeterinarianServiceType] = mapped_column(Enum(VeterinarianServiceType, name="veterinarian_service_type"))
    status: Mapped[VeterinarianServiceStatus] = mapped_column(Enum(VeterinarianServiceStatus, name="veterinarian_service_status"), default=VeterinarianServiceStatus.requested, index=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    veterinarian_profile: Mapped[VeterinarianProfile] = relationship(back_populates="service_requests")


class NutritionAvailability(Base):
    __tablename__ = "nutrition_availability"
    __table_args__ = (
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_nutrition_availability_weekday"),
        CheckConstraint("slot_duration_minutes > 0 AND slot_duration_minutes <= 1440", name="ck_nutrition_availability_duration"),
        CheckConstraint("end_time > start_time", name="ck_nutrition_availability_time_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    slot_duration_minutes: Mapped[int] = mapped_column(Integer)
    break_start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    break_end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    veterinarian_profile: Mapped[VeterinarianProfile] = relationship(back_populates="nutrition_availability_periods")


class AvailabilityException(Base):
    __tablename__ = "availability_exceptions"
    __table_args__ = (CheckConstraint("end_time IS NULL OR start_time IS NULL OR end_time > start_time", name="ck_availability_exception_time_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(
        ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    exception_type: Mapped[AvailabilityExceptionType] = mapped_column(
        Enum(AvailabilityExceptionType, name="availability_exception_type")
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    veterinarian_profile: Mapped[VeterinarianProfile] = relationship(back_populates="availability_exceptions")


class AppointmentStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    rejected = "rejected"
    cancelled_by_customer = "cancelled_by_customer"
    cancelled_by_veterinarian = "cancelled_by_veterinarian"
    completed = "completed"
    no_show = "no_show"


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="ck_appointments_time_order"),
        CheckConstraint("consultation_type <> ''", name="ck_appointments_consultation_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    veterinarian_profile_id: Mapped[int] = mapped_column(
        ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), index=True
    )
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id", ondelete="CASCADE"), index=True)
    appointment_date: Mapped[date] = mapped_column(Date, index=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consultation_type: Mapped[str] = mapped_column(String(120))
    service_type: Mapped[VeterinarianServiceType] = mapped_column(
        Enum(VeterinarianServiceType, name="veterinarian_service_type", create_type=False),
        default=VeterinarianServiceType.online_visit,
        server_default=VeterinarianServiceType.online_visit.value,
        index=True,
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, name="appointment_status"), default=AppointmentStatus.pending, index=True
    )
    customer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    veterinarian_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    customer: Mapped[User] = relationship(foreign_keys=[customer_id])
    veterinarian_profile: Mapped[VeterinarianProfile] = relationship(back_populates="appointments")
    pet: Mapped["Pet"] = relationship(foreign_keys=[pet_id])
    consultation_session: Mapped["ConsultationSession | None"] = relationship(
        back_populates="appointment", uselist=False
    )
