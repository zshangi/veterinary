from fastapi import HTTPException
from sqlalchemy import select

from app.api.v1.auth import require_active_user, require_roles
from app.models import AccountStatus, AuthSession, User, UserRole


def test_customer_registration(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "Customer@Example.com", "password": "correct horse", "role": "customer"},
    )
    assert response.status_code == 201
    assert response.json()["email"] == "customer@example.com"
    assert response.json()["role"] == "customer"
    assert "password_hash" not in response.json()


def test_duplicate_email_and_privileged_self_registration_are_rejected(client) -> None:
    payload = {"email": "customer@example.com", "password": "correct horse", "role": "customer"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409
    assert client.post(
        "/api/v1/auth/register",
        json={"email": "admin@example.com", "password": "correct horse", "role": "admin"},
    ).status_code == 422


def test_invalid_registration_input_is_rejected(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "short", "role": "customer"},
    )
    assert response.status_code == 422


def test_veterinarian_registration_is_active_for_onboarding(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "vet@example.com", "password": "correct horse", "role": "veterinarian"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "veterinarian"
    assert response.json()["account_status"] == "active"


def test_veterinarian_can_access_me_after_registration(client) -> None:
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": "pending@example.com", "password": "correct horse", "role": "veterinarian"},
    )
    assert registered.status_code == 201
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "pending@example.com", "password": "correct horse"},
    ).status_code == 200

    current_user = client.get("/api/v1/auth/me")
    assert current_user.status_code == 200
    assert current_user.json()["role"] == "veterinarian"


def test_disabled_user_cannot_access_me(client, db) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "disabled@example.com", "password": "correct horse", "role": "customer"},
    )
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@example.com", "password": "correct horse"},
    ).status_code == 200

    user = db.scalar(select(User).where(User.email == "disabled@example.com"))
    user.account_status = AccountStatus.disabled
    db.commit()

    assert client.get("/api/v1/auth/me").status_code == 403


def test_auth_session_foreign_key_cascades_in_model_metadata() -> None:
    foreign_key = next(iter(AuthSession.__table__.c.user_id.foreign_keys))

    assert foreign_key.target_fullname == "users.id"
    assert foreign_key.ondelete == "CASCADE"


def test_login_me_and_logout_revoke_session(client) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "customer@example.com", "password": "correct horse", "role": "customer"},
    )
    login = client.post("/api/v1/auth/login", json={"email": "CUSTOMER@example.com", "password": "correct horse"})
    assert login.status_code == 200
    assert "HttpOnly" in login.headers["set-cookie"]
    assert client.get("/api/v1/auth/me").json()["email"] == "customer@example.com"
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_invalid_credentials_are_rejected(client) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "customer@example.com", "password": "correct horse", "role": "customer"},
    )
    assert client.post("/api/v1/auth/login", json={"email": "customer@example.com", "password": "wrong"}).status_code == 401


def test_role_dependency_rejects_forbidden_and_pending_users() -> None:
    admin_only = require_roles(UserRole.admin)
    customer = User(role=UserRole.customer, account_status=AccountStatus.active)
    pending_vet = User(role=UserRole.veterinarian, account_status=AccountStatus.pending)
    try:
        admin_only(customer)
        assert False, "customer should not pass admin dependency"
    except HTTPException as error:
        assert error.status_code == 403
    try:
        require_active_user(pending_vet)
        assert False, "pending veterinarian should not pass active dependency"
    except HTTPException as error:
        assert error.status_code == 403
