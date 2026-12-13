from datetime import datetime
import enum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class ChatMessageType(str, enum.Enum):
    text = "text"
    voice = "voice"
    image = "image"
    document = "document"
    audio = "audio"
    file = "file"


class ChatAttachmentType(str, enum.Enum):
    voice = "voice"
    image = "image"
    document = "document"
    audio = "audio"
    file = "file"


class ConsultationSessionStatus(str, enum.Enum):
    scheduled = "scheduled"
    active = "active"
    ended = "ended"


class ConsultationEndReason(str, enum.Enum):
    customer_ended = "customer_ended"
    veterinarian_ended = "veterinarian_ended"
    time_expired = "time_expired"


class ConsultationSession(Base):
    __tablename__ = "consultation_sessions"
    __table_args__ = (UniqueConstraint("appointment_id", name="uq_consultation_sessions_appointment_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id", ondelete="CASCADE"), index=True)
    status: Mapped[ConsultationSessionStatus] = mapped_column(
        Enum(ConsultationSessionStatus, name="consultation_session_status"),
        default=ConsultationSessionStatus.scheduled,
        server_default="scheduled",
        index=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    history_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    ended_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    end_reason: Mapped[ConsultationEndReason | None] = mapped_column(
        Enum(ConsultationEndReason, name="consultation_end_reason"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    appointment: Mapped["Appointment"] = relationship(back_populates="consultation_session")
    ended_by_user: Mapped[User | None] = relationship(foreign_keys=[ended_by])


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    appointment: Mapped["Appointment"] = relationship()
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="ChatMessage.created_at"
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (UniqueConstraint("id", "conversation_id", name="uq_chat_messages_id_conversation"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    sender_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message_type: Mapped[ChatMessageType] = mapped_column(
        Enum(ChatMessageType, name="chat_message_type"), index=True
    )
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    sender: Mapped[User] = relationship()
    attachments: Mapped[list["ChatAttachment"]] = relationship(
        back_populates="message", cascade="all, delete-orphan"
    )


class ChatAttachment(Base):
    __tablename__ = "chat_attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(1024), unique=True)
    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(Integer)
    attachment_type: Mapped[ChatAttachmentType] = mapped_column(
        Enum(ChatAttachmentType, name="chat_attachment_type")
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    conversation: Mapped[Conversation] = relationship()
    message: Mapped[ChatMessage] = relationship(back_populates="attachments")
    uploader: Mapped[User | None] = relationship(foreign_keys=[uploaded_by])
