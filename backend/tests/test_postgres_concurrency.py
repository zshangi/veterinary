"""Opt-in PostgreSQL integration coverage for appointment booking races.

Run with DATABASE_URL pointing at an isolated PostgreSQL test database. This
module is intentionally skipped for the normal SQLite test suite.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time
import os

import pytest
from sqlalchemy import func, select
from starlette.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal, get_db
from app.main import app
from app.models import (
    AccountStatus,
    Appointment,
    Pet,
    PetSex,
    PetSpecies,
    User,
    UserRole,
    VeterinarianAvailability,
    VeterinarianProfile,
    VeterinarianVerificationStatus,
)


def _require_postgres():
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith(("postgresql://", "postgresql+psycopg://")):
        pytest.skip("PostgreSQL concurrency integration test requires DATABASE_URL")


def _seed_round(db, round_number: int):
    suffix = f"{round_number}@concurrency.test"
    vet_user = User(email=f"vet{suffix}", password_hash=hash_password("password123"), role=UserRole.veterinarian, account_status=AccountStatus.active)
    customer_a = User(email=f"customer-a{suffix}", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    customer_b = User(email=f"customer-b{suffix}", password_hash=hash_password("password123"), role=UserRole.customer, account_status=AccountStatus.active)
    db.add_all([vet_user, customer_a, customer_b])
    db.flush()
    profile = VeterinarianProfile(
        user_id=vet_user.id, full_name=f"Concurrency Vet {round_number}", veterinary_degree="DVM",
        university="Test University", graduation_year=2018, experience_years=6,
        license_number=f"license-{round_number}", license_issuing_authority="Test Authority",
        specialties=["general"], languages=["fa"], public_slug=f"concurrency-vet-{round_number}", timezone="UTC",
        verification_status=VeterinarianVerificationStatus.approved, is_public=True,
    )
    pet_a = Pet(owner_id=customer_a.id, name=f"Pet A {round_number}", species=PetSpecies.cat, sex=PetSex.unknown)
    pet_b = Pet(owner_id=customer_b.id, name=f"Pet B {round_number}", species=PetSpecies.cat, sex=PetSex.unknown)
    db.add_all([profile, pet_a, pet_b])
    db.flush()
    appointment_date = date(2035, 1, 3)
    db.add(VeterinarianAvailability(veterinarian_profile_id=profile.id, weekday=appointment_date.weekday(), start_time=time(9), end_time=time(11), slot_duration_minutes=60))
    db.commit()
    return vet_user, customer_a, customer_b, profile, pet_a, pet_b, appointment_date


def _login(client: TestClient, email: str) -> None:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200, response.text


@pytest.fixture
def postgres_db():
    _require_postgres()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def postgres_client():
    _require_postgres()
    previous = app.dependency_overrides.get(get_db)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_postgresql_concurrent_same_slot_allows_exactly_one_booking(postgres_client, postgres_db):
    _require_postgres()
    for round_number in range(1, 6):
        _, customer_a, customer_b, profile, pet_a, pet_b, appointment_date = _seed_round(postgres_db, round_number)
        first = TestClient(app)
        second = TestClient(app)
        _login(first, customer_a.email)
        _login(second, customer_b.email)
        payload = {
            "veterinarian_profile_id": profile.id,
            "appointment_date": appointment_date.isoformat(),
            "start_at": f"{appointment_date.isoformat()}T09:00:00Z",
            "consultation_type": "general",
        }

        def book(test_client: TestClient, pet_id: int):
            with test_client:
                return test_client.post("/api/v1/appointments", json={**payload, "pet_id": pet_id})

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(lambda args: book(*args), ((first, pet_a.id), (second, pet_b.id))))
        statuses = sorted(response.status_code for response in responses)
        assert statuses == [201, 409], [response.text for response in responses]
        count = postgres_db.scalar(select(func.count()).select_from(Appointment).where(Appointment.veterinarian_profile_id == profile.id))
        assert count == 1


def test_postgresql_sequential_non_overlapping_slots_succeed(postgres_client, postgres_db):
    _require_postgres()
    _, customer_a, customer_b, profile, pet_a, pet_b, appointment_date = _seed_round(postgres_db, 99)
    first = TestClient(app)
    second = TestClient(app)
    _login(first, customer_a.email)
    _login(second, customer_b.email)
    base = {"veterinarian_profile_id": profile.id, "appointment_date": appointment_date.isoformat(), "consultation_type": "general"}
    with first, second:
        first_response = first.post("/api/v1/appointments", json={**base, "pet_id": pet_a.id, "start_at": f"{appointment_date.isoformat()}T09:00:00Z"})
        second_response = second.post("/api/v1/appointments", json={**base, "pet_id": pet_b.id, "start_at": f"{appointment_date.isoformat()}T10:00:00Z"})
    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert postgres_db.scalar(select(func.count()).select_from(Appointment).where(Appointment.veterinarian_profile_id == profile.id)) == 2
