from datetime import date, datetime, time, timezone

from app.core.security import hash_password
from app.models import (
    AccountStatus,
    Appointment,
    AppointmentStatus,
    Conversation,
    Pet,
    PetSex,
    PetSpecies,
    User,
    UserRole,
    VeterinarianAvailability,
    VeterinarianProfile,
    VeterinarianVerificationStatus,
)
from app.services.appointments import available_slots


def setup_accounts(db):
    vet_user = User(email="vet-booking@example.com", password_hash=hash_password("password123"), role=UserRole.veterinarian, account_status=AccountStatus.active)
    customer = User(email="customer-booking@example.com", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    other = User(email="other-booking@example.com", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    db.add_all([vet_user, customer, other])
    db.flush()
    profile = VeterinarianProfile(
        user_id=vet_user.id, full_name="دکتر رزرو", veterinary_degree="DVM", university="University",
        graduation_year=2018, experience_years=6, license_number="license", license_issuing_authority="authority",
        specialties=["گربه"], languages=["فارسی"], public_slug="booking-vet", timezone="UTC",
        verification_status=VeterinarianVerificationStatus.approved, is_public=True,
    )
    pet = Pet(owner_id=customer.id, name="پت من", species=PetSpecies.cat, sex=PetSex.unknown)
    other_pet = Pet(owner_id=other.id, name="پت دیگر", species=PetSpecies.cat, sex=PetSex.unknown)
    db.add_all([profile, pet, other_pet])
    db.flush()
    db.add(VeterinarianAvailability(veterinarian_profile_id=profile.id, weekday=2, start_time=time(9), end_time=time(11), slot_duration_minutes=30, break_start_time=time(10), break_end_time=time(10, 30)))
    db.commit()
    return vet_user, customer, other, profile, pet, other_pet


def login(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200


def test_availability_generation_respects_break_and_past(client, db):
    _, _, _, profile, _, _ = setup_accounts(db)
    requested = date(2030, 1, 2)  # Wednesday
    slots = available_slots(db, profile, requested)
    assert [(slot["start_at"].hour, slot["start_at"].minute) for slot in slots] == [(9, 0), (9, 30), (10, 30)]
    assert available_slots(db, profile, date(2020, 1, 1)) == []


def test_customer_can_book_own_pet_but_not_another_customers_pet(client, db):
    _, customer, _, profile, pet, other_pet = setup_accounts(db)
    login(client, customer.email)
    payload = {"veterinarian_profile_id": profile.id, "pet_id": pet.id, "appointment_date": "2030-01-02", "start_at": "2030-01-02T09:00:00Z", "consultation_type": "ویزیت"}
    response = client.post("/api/v1/appointments", json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    conversation = db.query(Conversation).filter(Conversation.appointment_id == response.json()["id"]).one()
    assert conversation.messages == []
    conflict = client.post("/api/v1/appointments", json={**payload, "pet_id": other_pet.id, "start_at": "2030-01-02T09:30:00Z"})
    assert conflict.status_code == 404


def test_double_booking_and_cancellation_are_protected(client, db):
    _, customer, _, profile, pet, _ = setup_accounts(db)
    login(client, customer.email)
    payload = {"veterinarian_profile_id": profile.id, "pet_id": pet.id, "appointment_date": "2030-01-02", "start_at": "2030-01-02T09:00:00Z", "consultation_type": "ویزیت"}
    first = client.post("/api/v1/appointments", json=payload)
    assert first.status_code == 201
    second = client.post("/api/v1/appointments", json=payload)
    assert second.status_code == 409
    cancelled = client.post(f"/api/v1/appointments/me/{first.json()['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled_by_customer"


def test_veterinarian_availability_is_owned_and_status_transitions_are_restricted(client, db):
    vet_user, _, _, profile, _, _ = setup_accounts(db)
    login(client, vet_user.email)
    update = client.put("/api/v1/veterinarians/me/availability", json={"timezone": "UTC", "periods": [{"weekday": 2, "start_time": "09:00:00", "end_time": "12:00:00", "slot_duration_minutes": 30}]})
    assert update.status_code == 200
    appointment = Appointment(customer_id=2, veterinarian_profile_id=profile.id, pet_id=1, appointment_date=date(2030, 1, 2), start_at=datetime(2030, 1, 2, 9, tzinfo=timezone.utc), end_at=datetime(2030, 1, 2, 9, 30, tzinfo=timezone.utc), consultation_type="ویزیت")
    db.add(appointment)
    db.commit()
    response = client.patch(f"/api/v1/veterinarians/me/appointments/{appointment.id}/status", json={"status": "completed"})
    assert response.status_code == 409
