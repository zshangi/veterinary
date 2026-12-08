from datetime import datetime, timedelta, timezone

from app.api.v1.chat import get_private_storage, manager
from app.core.security import hash_password
from app.models import AccountStatus, Appointment, AppointmentStatus, ConsultationSession, ConsultationSessionStatus, Pet, PetSex, PetSpecies, User, UserRole, VeterinarianAvailability, VeterinarianProfile, VeterinarianVerificationStatus
from app.storage.local import LocalPrivateStorage


def setup_accounts(db):
    vet_user = User(email="chat-vet@example.com", password_hash=hash_password("password123"), role=UserRole.veterinarian, account_status=AccountStatus.active)
    customer = User(email="chat-customer@example.com", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    other = User(email="chat-other@example.com", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    db.add_all([vet_user, customer, other])
    db.flush()
    profile = VeterinarianProfile(user_id=vet_user.id, full_name="دکتر گفتگو", veterinary_degree="DVM", university="University", graduation_year=2018, experience_years=6, license_number="chat-license", license_issuing_authority="authority", specialties=["general"], languages=["fa"], public_slug="chat-vet", timezone="UTC", verification_status=VeterinarianVerificationStatus.approved, is_public=True)
    pet = Pet(owner_id=customer.id, name="پت گفتگو", species=PetSpecies.cat, sex=PetSex.unknown)
    other_pet = Pet(owner_id=other.id, name="پت دیگر", species=PetSpecies.cat, sex=PetSex.unknown)
    db.add_all([profile, pet, other_pet])
    db.commit()
    return vet_user, customer, other, profile, pet, other_pet


def login(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200


def open_appointment(db):
    _, customer, other, profile, pet, other_pet = setup_accounts(db)
    appointment = Appointment(
        customer_id=customer.id,
        veterinarian_profile_id=profile.id,
        pet_id=pet.id,
        appointment_date=datetime(2030, 1, 2).date(),
        start_at=datetime(2030, 1, 2, 9, tzinfo=timezone.utc),
        end_at=datetime(2030, 1, 2, 10, tzinfo=timezone.utc),
        consultation_type="ویزیت",
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return customer, other, profile, pet, other_pet, appointment


def test_chat_text_media_validation_and_participant_download(client, db, tmp_path, monkeypatch):
    customer, other, profile, _, _, appointment = open_appointment(db)
    storage = LocalPrivateStorage(tmp_path)
    client.app.dependency_overrides[get_private_storage] = lambda: storage
    events = []

    async def capture_event(conversation_id, event):
        events.append((conversation_id, event))

    monkeypatch.setattr(manager, "broadcast", capture_event)
    login(client, customer.email)
    try:
        details = client.get(f"/api/v1/appointments/{appointment.id}/chat")
        assert details.status_code == 200
        conversation_id = details.json()["conversation_id"]
        text = client.post(f"/api/v1/appointments/{appointment.id}/chat/messages", json={"text": "سلام"})
        assert text.status_code == 201
        assert text.json()["message_type"] == "text"
        assert text.json()["conversation_id"] == conversation_id

        image = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "image"},
            files={"file": ("../photo.png", b"\x89PNG\r\n\x1a\nimage", "text/plain")},
        )
        assert image.status_code == 201
        assert events[-1][1]["type"] == "new_message"
        assert "storage_key" not in str(events[-1][1])
        attachment = image.json()["attachments"][0]
        assert attachment["original_filename"] == "photo.png"
        assert "storage_key" not in attachment
        download = client.get(f"/api/v1{attachment['download_url']}")
        assert download.status_code == 200
        assert download.content.startswith(b"\x89PNG")

        pdf = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "document"},
            files={"file": ("record.pdf", b"%PDF-1.7 test", "image/png")},
        )
        assert pdf.status_code == 201
        invalid = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "image"},
            files={"file": ("fake.png", b"not an image", "image/png")},
        )
        assert invalid.status_code == 415
        invalid_webp = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "image"},
            files={"file": ("fake.webp", b"RIFFxxxxNOPE", "image/webp")},
        )
        assert invalid_webp.status_code == 415

        client.post("/api/v1/auth/logout")
        login(client, "chat-vet@example.com")
        vet_messages = client.get(f"/api/v1/appointments/{appointment.id}/chat/messages")
        assert vet_messages.status_code == 200
        assert vet_messages.json()[0]["text"] == "سلام"
        client.post("/api/v1/auth/logout")
        login(client, other.email)
        assert client.get(f"/api/v1{attachment['download_url']}").status_code == 404
    finally:
        client.app.dependency_overrides.pop(get_private_storage, None)


def test_voice_limits_and_closed_appointment_rejection(client, db, tmp_path):
    customer, _, _, _, _, appointment = open_appointment(db)
    storage = LocalPrivateStorage(tmp_path)
    client.app.dependency_overrides[get_private_storage] = lambda: storage
    login(client, customer.email)
    try:
        valid = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "voice", "duration_seconds": "2"},
            files={"file": ("voice.webm", b"\x1a\x45\xdf\xa3audio", "application/octet-stream")},
        )
        assert valid.status_code == 201
        too_long = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "voice", "duration_seconds": "301"},
            files={"file": ("voice.webm", b"\x1a\x45\xdf\xa3audio", "audio/webm")},
        )
        assert too_long.status_code == 422
        missing_duration = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "voice"},
            files={"file": ("voice.webm", b"\x1a\x45\xdf\xa3audio", "audio/webm")},
        )
        assert missing_duration.status_code == 422

        appointment.status = AppointmentStatus.completed
        db.commit()
        closed = client.post(f"/api/v1/appointments/{appointment.id}/chat/messages", json={"text": "بعد از پایان"})
        assert closed.status_code == 409
        closed_upload = client.post(
            f"/api/v1/appointments/{appointment.id}/chat/attachments",
            data={"attachment_type": "document"},
            files={"file": ("record.pdf", b"%PDF-1.7 test", "application/pdf")},
        )
        assert closed_upload.status_code == 409
    finally:
        client.app.dependency_overrides.pop(get_private_storage, None)


def test_consultation_session_is_server_owned_and_ends_chat(client, db):
    customer, _, profile, _, _, appointment = open_appointment(db)
    login(client, customer.email)
    started = client.post(f"/api/v1/appointments/{appointment.id}/chat/session/start")
    assert started.status_code == 200
    assert started.json()["status"] == "active"
    assert started.json()["expires_at"] is not None
    session = db.query(ConsultationSession).filter(ConsultationSession.appointment_id == appointment.id).one()
    assert session.status is ConsultationSessionStatus.active

    ended = client.post(f"/api/v1/appointments/{appointment.id}/chat/session/end", json={"reason": "customer_ended"})
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    blocked = client.post(f"/api/v1/appointments/{appointment.id}/chat/messages", json={"text": "بعد از پایان"})
    assert blocked.status_code == 409
