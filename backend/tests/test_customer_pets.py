from datetime import date, timedelta

from app.api.v1.auth import require_roles
from app.models import AccountStatus, User, UserRole
from fastapi import HTTPException


def register_and_login(client, email: str, role: str = "customer") -> None:
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct horse", "role": role},
    )
    assert registered.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "correct horse"})
    assert login.status_code == 200


def test_profile_is_explicit_and_customer_owned(client) -> None:
    register_and_login(client, "customer@example.com")
    assert client.get("/api/v1/customers/me").status_code == 404
    created = client.put(
        "/api/v1/customers/me",
        json={"full_name": "مریم رضایی", "phone_number": "+989121234567", "role": "admin", "user_id": 999},
    )
    assert created.status_code == 200
    assert created.json()["full_name"] == "مریم رضایی"
    assert "role" not in created.json()
    assert "user_id" not in created.json()
    assert client.get("/api/v1/auth/me").json()["role"] == "customer"


def test_customer_can_manage_multiple_pets(client) -> None:
    register_and_login(client, "customer@example.com")
    first = client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat", "weight_kg": 4.2})
    second = client.post("/api/v1/pets", json={"name": "هاپو", "species": "dog", "sex": "male"})
    assert first.status_code == 201
    assert second.status_code == 201
    assert "owner_id" not in first.json()
    assert len(client.get("/api/v1/pets").json()) == 2
    pet_id = first.json()["id"]
    updated = client.patch(f"/api/v1/pets/{pet_id}", json={"name": "پشمک کوچولو"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "پشمک کوچولو"
    assert client.delete(f"/api/v1/pets/{second.json()['id']}").status_code == 204
    assert len(client.get("/api/v1/pets").json()) == 1


def test_customer_pet_edit_preflight_allows_patch(client) -> None:
    response = client.options(
        "/api/v1/pets/1",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "PATCH" in response.headers["access-control-allow-methods"]


def test_customer_can_update_pet_with_existing_relative_photo_url(client) -> None:
    register_and_login(client, "customer@example.com")
    created = client.post(
        "/api/v1/pets",
        json={"name": "رمیو", "species": "dog", "photo_url": "/media/pets/existing.png"},
    )
    assert created.status_code == 201

    updated = client.patch(
        f"/api/v1/pets/{created.json()['id']}",
        json={
            "name": "رمیو",
            "species": "dog",
            "photo_url": "/media/pets/existing.png",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["photo_url"] == "/media/pets/existing.png"


def test_empty_photo_url_is_treated_as_missing(client) -> None:
    register_and_login(client, "customer@example.com")
    response = client.post("/api/v1/pets", json={"name": "رمیو", "species": "dog", "photo_url": ""})
    assert response.status_code == 201
    assert response.json()["photo_url"] is None


def test_customer_can_upload_gallery_image_without_storing_base64(client, tmp_path) -> None:
    from app.core.config import Settings, get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(database_url="sqlite://", upload_dir=str(tmp_path))
    try:
        register_and_login(client, "customer@example.com")
        response = client.post(
            "/api/v1/pets/upload",
            data={"name": "رمیو", "species": "dog"},
            files={"photo": ("romeo.png", b"not-real-image-but-valid-upload-bytes", "image/png")},
        )
        assert response.status_code == 201
        assert response.json()["photo_url"].startswith("/media/pets/")
        assert not response.json()["photo_url"].startswith("data:")
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_unauthenticated_customer_endpoints_return_401(client) -> None:
    assert client.get("/api/v1/customers/me").status_code == 401
    assert client.put("/api/v1/customers/me", json={"full_name": "مریم رضایی"}).status_code == 401
    assert client.get("/api/v1/pets").status_code == 401
    assert client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat"}).status_code == 401


def test_non_customer_role_cannot_access_customer_endpoints(client) -> None:
    register_and_login(client, "vet@example.com", role="veterinarian")
    assert client.get("/api/v1/pets").status_code == 403
    assert client.get("/api/v1/customers/me").status_code == 403

    customer_only = require_roles(UserRole.customer)
    for role in (UserRole.admin, UserRole.pet_shop_manager, UserRole.veterinarian):
        user = User(role=role, account_status=AccountStatus.active)
        try:
            customer_only(user)
            assert False, f"{role} should not pass customer authorization"
        except HTTPException as error:
            assert error.status_code == 403


def test_customer_cannot_access_another_customers_pet(client) -> None:
    register_and_login(client, "first@example.com")
    created = client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat"})
    pet_id = created.json()["id"]

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as other_client:
        register_and_login(other_client, "second@example.com")
        assert other_client.get(f"/api/v1/pets/{pet_id}").status_code == 404
        assert other_client.patch(f"/api/v1/pets/{pet_id}", json={"name": "تغییر"}).status_code == 404
        assert other_client.delete(f"/api/v1/pets/{pet_id}").status_code == 404


def test_pet_validation_rejects_invalid_values(client) -> None:
    register_and_login(client, "customer@example.com")
    assert client.post("/api/v1/pets", json={"name": "پشمک", "species": "bird"}).status_code == 422
    assert client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat", "weight_kg": 0}).status_code == 422
    assert client.post(
        "/api/v1/pets",
        json={"name": "پشمک", "species": "cat", "date_of_birth": str(date.today() + timedelta(days=1))},
    ).status_code == 422
