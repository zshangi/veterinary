import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.auth import _token_hash, require_active_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import (
    Appointment,
    AppointmentStatus,
    AuthSession,
    ChatAttachment,
    ChatAttachmentType,
    ChatMessage,
    ChatMessageType,
    ConsultationEndReason,
    ConsultationSession,
    ConsultationSessionStatus,
    Conversation,
    User,
    UserRole,
    VeterinarianProfile,
)
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage

router = APIRouter(prefix="/appointments", tags=["appointment chat"])

settings = get_settings()
MAX_VOICE_BYTES = settings.chat_max_voice_bytes
MAX_IMAGE_BYTES = settings.chat_max_image_bytes
MAX_DOCUMENT_BYTES = settings.chat_max_document_bytes
MAX_VOICE_DURATION = 5 * 60
OPEN_APPOINTMENT_STATUSES = {AppointmentStatus.pending, AppointmentStatus.confirmed}

SIGNATURES = {
    ChatAttachmentType.voice: (
        ((b"\x1a\x45\xdf\xa3", "audio/webm", "webm"), (b"OggS", "audio/ogg", "ogg"),
         (b"ID3", "audio/mpeg", "mp3"), (b"\xff\xfb", "audio/mpeg", "mp3"),
         (b"\xff\xf3", "audio/mpeg", "mp3"), (b"\xff\xf2", "audio/mpeg", "mp3")),
        MAX_VOICE_BYTES,
    ),
    ChatAttachmentType.image: (
        ((b"\xff\xd8\xff", "image/jpeg", "jpg"), (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
         (b"RIFF", "image/webp", "webp")),
        MAX_IMAGE_BYTES,
    ),
    ChatAttachmentType.document: (((b"%PDF-", "application/pdf", "pdf"),), MAX_DOCUMENT_BYTES),
}


def _storage_attachment_type(attachment_type: ChatAttachmentType) -> ChatAttachmentType:
    if attachment_type is ChatAttachmentType.audio:
        return ChatAttachmentType.voice
    if attachment_type is ChatAttachmentType.file:
        return ChatAttachmentType.document
    return attachment_type


class AttachmentResponse(BaseModel):
    id: int
    original_filename: str
    mime_type: str
    file_size: int
    attachment_type: ChatAttachmentType
    duration_seconds: int | None
    download_url: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    sender_user_id: int
    message_type: ChatMessageType
    text: str | None
    created_at: datetime
    read_at: datetime | None
    attachments: list[AttachmentResponse]


class TextMessagePayload(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class ReadMessagePayload(BaseModel):
    message_id: int = Field(gt=0)


class ConversationResponse(BaseModel):
    appointment_id: int
    conversation_id: int
    veterinarian_name: str
    veterinarian_photo_url: str | None = None
    customer_label: str


class ConsultationSessionResponse(BaseModel):
    appointment_id: int
    status: ConsultationSessionStatus
    started_at: datetime | None
    expires_at: datetime | None
    ended_at: datetime | None
    history_expires_at: datetime | None
    ended_by: int | None
    end_reason: ConsultationEndReason | None
    server_now: datetime


class EndConsultationPayload(BaseModel):
    reason: ConsultationEndReason | None = None
    note: str | None = Field(default=None, max_length=2000)


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: dict[int, set[WebSocket]] = {}

    async def connect(self, conversation_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.setdefault(conversation_id, set()).add(websocket)

    def disconnect(self, conversation_id: int, websocket: WebSocket) -> None:
        sockets = self.connections.get(conversation_id)
        if sockets:
            sockets.discard(websocket)
            if not sockets:
                self.connections.pop(conversation_id, None)

    async def broadcast(self, conversation_id: int, event: dict) -> None:
        sockets = list(self.connections.get(conversation_id, set()))
        for websocket in sockets:
            try:
                await websocket.send_json(event)
            except Exception:
                self.disconnect(conversation_id, websocket)


manager = ConnectionManager()


def _safe_filename(filename: str | None) -> str:
    name = Path(filename or "attachment").name
    name = re.sub(r"[^\w. -]", "_", name, flags=re.UNICODE).strip(" .")
    return (name or "attachment")[:255]


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _appointment_for_participant(db: Session, appointment_id: int, user: User, *, for_write: bool = False) -> Appointment:
    appointment = db.scalar(
        select(Appointment)
        .join(VeterinarianProfile, VeterinarianProfile.id == Appointment.veterinarian_profile_id)
        .where(
            Appointment.id == appointment_id,
            (Appointment.customer_id == user.id) | (VeterinarianProfile.user_id == user.id),
        )
    )
    if not appointment:
        raise HTTPException(status_code=404, detail="نوبت پیدا نشد")
    if appointment.status in {AppointmentStatus.rejected, AppointmentStatus.cancelled_by_customer, AppointmentStatus.cancelled_by_veterinarian}:
        raise HTTPException(status_code=409, detail="گفت‌وگو برای این نوبت دیگر فعال نیست")
    if for_write and (appointment.status not in OPEN_APPOINTMENT_STATUSES or _as_utc(appointment.end_at) <= _now_utc()):
        raise HTTPException(status_code=409, detail="گفت‌وگو برای این نوبت دیگر فعال نیست")
    return appointment


def _conversation(db: Session, appointment: Appointment, create: bool = True) -> Conversation:
    conversation = db.scalar(select(Conversation).where(Conversation.appointment_id == appointment.id))
    if conversation or not create:
        if not conversation:
            raise HTTPException(status_code=404, detail="گفت‌وگو پیدا نشد")
        return conversation
    conversation = Conversation(appointment_id=appointment.id)
    db.add(conversation)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        conversation = db.scalar(select(Conversation).where(Conversation.appointment_id == appointment.id))
        if not conversation:
            raise
    return conversation


def _session(db: Session, appointment: Appointment, create: bool = True) -> ConsultationSession:
    session = db.scalar(select(ConsultationSession).where(ConsultationSession.appointment_id == appointment.id))
    if session or not create:
        if not session:
            raise HTTPException(status_code=404, detail="جلسه مشاوره پیدا نشد")
        return session
    session = ConsultationSession(appointment_id=appointment.id)
    db.add(session)
    db.flush()
    return session


def _expire_session(db: Session, appointment: Appointment) -> bool:
    session = _session(db, appointment)
    if session.status is ConsultationSessionStatus.active and session.expires_at and _as_utc(session.expires_at) <= _now_utc():
        session.status = ConsultationSessionStatus.ended
        session.ended_at = _now_utc()
        session.ended_by = None
        session.end_reason = ConsultationEndReason.time_expired
        session.history_expires_at = session.ended_at + timedelta(hours=48)
        appointment.status = AppointmentStatus.completed
        db.commit()
        return True
    return False


def _activate_due_session(db: Session, appointment: Appointment, session: ConsultationSession) -> bool:
    """Start a scheduled consultation as soon as its booked time arrives."""
    if session.status is not ConsultationSessionStatus.scheduled:
        return False
    scheduled_start = _as_utc(appointment.start_at)
    if scheduled_start > _now_utc():
        return False
    session.status = ConsultationSessionStatus.active
    session.started_at = scheduled_start
    session.expires_at = scheduled_start + timedelta(minutes=30)
    db.commit()
    return True


def _session_response(session: ConsultationSession) -> ConsultationSessionResponse:
    return ConsultationSessionResponse(
        appointment_id=session.appointment_id,
        status=session.status,
        started_at=session.started_at,
        expires_at=session.expires_at,
        ended_at=session.ended_at,
        history_expires_at=session.history_expires_at,
        ended_by=session.ended_by,
        end_reason=session.end_reason,
        server_now=_now_utc(),
    )


def _assert_session_writable(db: Session, appointment: Appointment) -> ConsultationSession:
    if _expire_session(db, appointment):
        raise HTTPException(status_code=409, detail="زمان مشاوره به پایان رسیده است")
    session = _session(db, appointment)
    if session.status is ConsultationSessionStatus.ended:
        raise HTTPException(status_code=409, detail="جلسه مشاوره به پایان رسیده است")
    return session


def _attachment_response(item: ChatAttachment) -> AttachmentResponse:
    return AttachmentResponse(
        id=item.id,
        original_filename=item.original_filename,
        mime_type=item.mime_type,
        file_size=item.file_size,
        attachment_type=item.attachment_type,
        duration_seconds=item.duration_seconds,
        download_url=f"/appointments/chat/attachments/{item.id}",
        created_at=item.created_at,
    )


def _message_response(message: ChatMessage) -> MessageResponse:
    return MessageResponse(
        id=message.id,
        conversation_id=message.conversation_id,
        sender_user_id=message.sender_user_id,
        message_type=message.message_type,
        text=message.text,
        created_at=message.created_at,
        read_at=message.read_at,
        attachments=[_attachment_response(item) for item in message.attachments],
    )


def _event(message: ChatMessage) -> dict:
    return {"type": "new_message", "message": _message_response(message).model_dump(mode="json")}


async def _read_upload(upload: UploadFile, attachment_type: ChatAttachmentType) -> tuple[bytes, str, str, str]:
    attachment_type = _storage_attachment_type(attachment_type)
    signatures, max_bytes = SIGNATURES[attachment_type]
    content = await upload.read(max_bytes + 1)
    if not content or len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="حجم فایل بیش از حد مجاز است")
    matched = None
    for signature, mime_type, extension in signatures:
        if attachment_type is ChatAttachmentType.image and extension == "webp":
            valid_signature = len(content) >= 12 and content[:4] == signature and content[8:12] == b"WEBP"
        else:
            valid_signature = content.startswith(signature)
        if valid_signature:
            matched = (mime_type, extension)
            break
    if attachment_type is ChatAttachmentType.voice and len(content) >= 12 and content[4:8] == b"ftyp":
        matched = ("audio/mp4", "m4a")
    if not matched:
        raise HTTPException(status_code=415, detail="محتوای فایل با نوع مجاز مطابقت ندارد")
    return content, matched[0], matched[1], _safe_filename(upload.filename)


async def _broadcast(message: ChatMessage) -> None:
    await manager.broadcast(message.conversation_id, _event(message))


def _purge_expired_history(db: Session, conversation: Conversation, storage: LocalPrivateStorage) -> None:
    """Remove chat content and private blobs after the 48-hour retention window."""
    session = db.scalar(select(ConsultationSession).where(ConsultationSession.appointment_id == conversation.appointment_id))
    if not session or not session.history_expires_at or _as_utc(session.history_expires_at) > _now_utc():
        return
    attachments = db.scalars(select(ChatAttachment).where(ChatAttachment.conversation_id == conversation.id)).all()
    for attachment in attachments:
        storage.delete(attachment.storage_key)
    db.query(ChatMessage).filter(ChatMessage.conversation_id == conversation.id).delete(synchronize_session=False)
    db.commit()


@router.get("/{appointment_id}/chat", response_model=ConversationResponse)
def get_conversation(appointment_id: int, user: User = Depends(require_active_user), db: Session = Depends(get_db)) -> ConversationResponse:
    appointment = _appointment_for_participant(db, appointment_id, user)
    conversation = _conversation(db, appointment)
    _session(db, appointment)
    db.commit()
    profile = appointment.veterinarian_profile
    return ConversationResponse(
        appointment_id=appointment.id,
        conversation_id=conversation.id,
        veterinarian_name=profile.full_name,
        veterinarian_photo_url=f"/public/veterinarians/{profile.public_slug}/photo" if profile.profile_photo_key and profile.public_slug else None,
        customer_label=appointment.customer.email,
    )


@router.get("/{appointment_id}/chat/session", response_model=ConsultationSessionResponse)
async def get_consultation_session(appointment_id: int, user: User = Depends(require_active_user), db: Session = Depends(get_db)) -> ConsultationSessionResponse:
    appointment = _appointment_for_participant(db, appointment_id, user)
    conversation = _conversation(db, appointment)
    session = _session(db, appointment)
    if _activate_due_session(db, appointment, session):
        await manager.broadcast(conversation.id, {"type": "consultation_started", "session": _session_response(session).model_dump(mode="json")})
    if _expire_session(db, appointment):
        session = _session(db, appointment, create=False)
    return _session_response(session)


@router.post("/{appointment_id}/chat/session/start", response_model=ConsultationSessionResponse)
async def start_consultation_session(appointment_id: int, user: User = Depends(require_active_user), db: Session = Depends(get_db)) -> ConsultationSessionResponse:
    appointment = _appointment_for_participant(db, appointment_id, user, for_write=True)
    conversation = _conversation(db, appointment)
    session = db.scalar(select(ConsultationSession).where(ConsultationSession.appointment_id == appointment.id).with_for_update()) or _session(db, appointment)
    if session.status is ConsultationSessionStatus.ended:
        raise HTTPException(status_code=409, detail="جلسه مشاوره قبلاً به پایان رسیده است")
    if _activate_due_session(db, appointment, session):
        await manager.broadcast(conversation.id, {"type": "consultation_started", "session": _session_response(session).model_dump(mode="json")})
    if session.status is ConsultationSessionStatus.scheduled:
        now = _now_utc()
        session.status = ConsultationSessionStatus.active
        session.started_at = now
        session.expires_at = now + timedelta(minutes=30)
        db.commit()
        await manager.broadcast(conversation.id, {"type": "consultation_started", "session": _session_response(session).model_dump(mode="json")})
    return _session_response(session)


@router.post("/{appointment_id}/chat/session/end", response_model=ConsultationSessionResponse)
async def end_consultation_session(appointment_id: int, payload: EndConsultationPayload | None = None, user: User = Depends(require_active_user), db: Session = Depends(get_db)) -> ConsultationSessionResponse:
    if user.role is not UserRole.veterinarian:
        raise HTTPException(status_code=403, detail="فقط دامپزشک می‌تواند جلسه را پایان دهد")
    appointment = _appointment_for_participant(db, appointment_id, user)
    conversation = _conversation(db, appointment)
    session = db.scalar(select(ConsultationSession).where(ConsultationSession.appointment_id == appointment.id).with_for_update()) or _session(db, appointment)
    if session.status is ConsultationSessionStatus.ended:
        raise HTTPException(status_code=409, detail="جلسه مشاوره قبلاً به پایان رسیده است")
    now = _now_utc()
    if session.status is ConsultationSessionStatus.active and session.started_at and (now - _as_utc(session.started_at)).total_seconds() < 30 * 60 and not (payload and payload.note and payload.note.strip()):
        raise HTTPException(status_code=422, detail="برای پایان جلسه قبل از ۳۰ دقیقه، توضیحات الزامی است")
    if session.status is ConsultationSessionStatus.active and session.expires_at and _as_utc(session.expires_at) <= _now_utc():
        session.status = ConsultationSessionStatus.ended
        session.ended_at = _now_utc()
        session.history_expires_at = session.ended_at + timedelta(hours=48)
        session.end_reason = ConsultationEndReason.time_expired
        appointment.status = AppointmentStatus.completed
    elif session.status is not ConsultationSessionStatus.ended:
        session.status = ConsultationSessionStatus.ended
        session.ended_at = _now_utc()
        session.history_expires_at = session.ended_at + timedelta(hours=48)
        session.ended_by = user.id
        session.end_reason = (payload.reason if payload and payload.reason in {ConsultationEndReason.customer_ended, ConsultationEndReason.veterinarian_ended} else ConsultationEndReason.veterinarian_ended if user.role is UserRole.veterinarian else ConsultationEndReason.customer_ended)
        appointment.status = AppointmentStatus.completed
        if payload and payload.note:
            appointment.veterinarian_note = payload.note.strip()
    db.commit()
    response = _session_response(session)
    await manager.broadcast(conversation.id, {"type": "consultation_ended", "session": response.model_dump(mode="json")})
    return response


@router.get("/{appointment_id}/chat/messages", response_model=list[MessageResponse])
def list_messages(appointment_id: int, user: User = Depends(require_active_user), db: Session = Depends(get_db), storage: LocalPrivateStorage = Depends(get_private_storage)):
    appointment = _appointment_for_participant(db, appointment_id, user)
    conversation = _conversation(db, appointment)
    _purge_expired_history(db, conversation, storage)
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at, ChatMessage.id)
    ).all()
    return [_message_response(message) for message in messages]


@router.post("/{appointment_id}/chat/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_text_message(appointment_id: int, payload: TextMessagePayload, user: User = Depends(require_active_user), db: Session = Depends(get_db)):
    appointment = _appointment_for_participant(db, appointment_id, user, for_write=True)
    _assert_session_writable(db, appointment)
    conversation = _conversation(db, appointment)
    message = ChatMessage(conversation_id=conversation.id, sender_user_id=user.id, message_type=ChatMessageType.text, text=payload.text.strip())
    if not message.text:
        raise HTTPException(status_code=422, detail="متن پیام خالی است")
    db.add(message)
    db.commit()
    db.refresh(message)
    await _broadcast(message)
    return _message_response(message)


@router.post("/{appointment_id}/chat/attachments", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    appointment_id: int,
    attachment_type: ChatAttachmentType = Form(...),
    file: UploadFile = File(...),
    duration_seconds: int | None = Form(default=None, ge=0, le=MAX_VOICE_DURATION),
    user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    storage: LocalPrivateStorage = Depends(get_private_storage),
):
    appointment = _appointment_for_participant(db, appointment_id, user, for_write=True)
    if attachment_type in {ChatAttachmentType.voice, ChatAttachmentType.audio} and user.role is not UserRole.veterinarian:
        raise HTTPException(status_code=403, detail="فقط دامپزشک می‌تواند پیام صوتی ارسال کند")
    _assert_session_writable(db, appointment)
    storage_type = _storage_attachment_type(attachment_type)
    if storage_type is ChatAttachmentType.voice and duration_seconds is None:
        raise HTTPException(status_code=422, detail="مدت پیام صوتی الزامی است")
    if storage_type is not ChatAttachmentType.voice and duration_seconds is not None:
        raise HTTPException(status_code=422, detail="مدت فقط برای پیام صوتی مجاز است")
    content, mime_type, extension, filename = await _read_upload(file, attachment_type)
    conversation = _conversation(db, appointment)
    key = f"chat/{conversation.id}/{uuid4().hex}.{extension}"
    storage.save(key, content)
    try:
        message_type = ChatMessageType.audio if attachment_type is ChatAttachmentType.audio else ChatMessageType.file if attachment_type is ChatAttachmentType.file else ChatMessageType(attachment_type.value)
        message = ChatMessage(conversation_id=conversation.id, sender_user_id=user.id, message_type=message_type)
        db.add(message)
        db.flush()
        db.add(ChatAttachment(
            conversation_id=conversation.id, message_id=message.id, uploaded_by=user.id,
            original_filename=filename, storage_key=key, mime_type=mime_type,
            file_size=len(content), attachment_type=attachment_type, duration_seconds=duration_seconds,
        ))
        db.commit()
        db.refresh(message)
    except Exception:
        db.rollback()
        storage.delete(key)
        raise
    await _broadcast(message)
    return _message_response(message)


@router.post("/{appointment_id}/chat/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(appointment_id: int, payload: ReadMessagePayload, user: User = Depends(require_active_user), db: Session = Depends(get_db)):
    appointment = _appointment_for_participant(db, appointment_id, user)
    conversation = _conversation(db, appointment, create=False)
    message = db.scalar(select(ChatMessage).where(ChatMessage.id == payload.message_id, ChatMessage.conversation_id == conversation.id, ChatMessage.sender_user_id != user.id))
    if message:
        message.read_at = _now_utc()
        db.commit()


@router.get("/chat/attachments/{attachment_id}")
def download_attachment(attachment_id: int, user: User = Depends(require_active_user), db: Session = Depends(get_db), storage: LocalPrivateStorage = Depends(get_private_storage)):
    attachment = db.scalar(select(ChatAttachment).where(ChatAttachment.id == attachment_id))
    if not attachment:
        raise HTTPException(status_code=404, detail="فایل پیدا نشد")
    appointment = _appointment_for_participant(db, attachment.conversation.appointment_id, user)
    _purge_expired_history(db, attachment.conversation, storage)
    attachment = db.scalar(select(ChatAttachment).where(ChatAttachment.id == attachment_id))
    if not attachment:
        raise HTTPException(status_code=404, detail="فایل پیدا نشد")
    path = storage.path_for(attachment.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="فایل پیدا نشد")
    return FileResponse(path, media_type=attachment.mime_type, filename=attachment.original_filename)


async def _websocket_user(websocket: WebSocket, db: Session) -> User:
    token = websocket.cookies.get("petora_session")
    if not token:
        raise HTTPException(status_code=401, detail="احراز هویت لازم است")
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token), AuthSession.revoked_at.is_(None), AuthSession.expires_at > _now_utc()))
    user = db.get(User, session.user_id) if session else None
    if not user or user.account_status.value != "active":
        raise HTTPException(status_code=403, detail="دسترسی به گفت‌وگو مجاز نیست")
    return user


async def _expire_and_broadcast_session(db: Session, appointment: Appointment, conversation: Conversation) -> None:
    if _expire_session(db, appointment):
        session = _session(db, appointment, create=False)
        await manager.broadcast(conversation.id, {"type": "consultation_ended", "session": _session_response(session).model_dump(mode="json")})


@router.websocket("/{appointment_id}/chat/ws")
async def chat_websocket(websocket: WebSocket, appointment_id: int, db: Session = Depends(get_db)):
    try:
        user = await _websocket_user(websocket, db)
        appointment = _appointment_for_participant(db, appointment_id, user)
        conversation = _conversation(db, appointment)
    except HTTPException:
        await websocket.close(code=1008)
        return
    await manager.connect(conversation.id, websocket)
    session = _session(db, appointment)
    if _activate_due_session(db, appointment, session):
        await manager.broadcast(conversation.id, {"type": "consultation_started", "session": _session_response(session).model_dump(mode="json")})
    if _expire_session(db, appointment):
        session = _session(db, appointment, create=False)
    await websocket.send_json({"type": "session_state", "session": _session_response(session).model_dump(mode="json")})
    try:
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_json(), timeout=15)
            except asyncio.TimeoutError:
                await _expire_and_broadcast_session(db, appointment, conversation)
                continue
            if data.get("type") == "read" and isinstance(data.get("message_id"), int):
                message = db.scalar(select(ChatMessage).where(ChatMessage.id == data["message_id"], ChatMessage.conversation_id == conversation.id, ChatMessage.sender_user_id != user.id))
                if message:
                    message.read_at = _now_utc()
                    db.commit()
                    await manager.broadcast(conversation.id, {"type": "read", "message_id": message.id, "read_at": message.read_at.isoformat()})
            await _expire_and_broadcast_session(db, appointment, conversation)
    except WebSocketDisconnect:
        manager.disconnect(conversation.id, websocket)
