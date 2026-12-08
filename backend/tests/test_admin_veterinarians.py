from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.main import app
from app.models import (
    AccountStatus,
    User,
    UserRole,
    VeterinarianDocument,
    VeterinarianProfile,
    VeterinarianVerificationStatus,
)
from app.services.veterinarian_eligibility import is_veterinarian_eligible
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage


def profile_payload() -> dict:
    return {
        "full_name": "دکتر مریم رضایی",
        "veterinary_degree": "Doctor of Veterinary Medicine",
        "university": "دانشگاه تهران",
        "graduation_year": 2018,
        "experience_years": 6,
        "license_number": "VET-12345",
        "license_issuing_authority": "سازمان نظام دامپزشکی",
        "specialties": ["small_animals"],
    }


def register_vet(client, email: str) -> None:
    assert client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct horse", "role": "veterinarian"},
    ).status_code == 201
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "correct horse"},
    ).status_code == 200


def create_admin(db, email: str = "admin-review@example.com") -> User:
    admin = User(
        email=email,
        password_hash=hash_password("correct horse"),
        role=UserRole.admin,
        account_status=AccountStatus.active,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def login_admin(db, email: str = "admin-review@example.com") -> TestClient:
    client = TestClient(app)
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "correct horse"},
    ).status_code == 200
    return client


def create_pending_application(client, email: str) -> int:
    register_vet(client, email)
    assert client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    for document_type, filename in (("license", "license.pdf"), ("degree", "degree.pdf")):
        response = client.post(
            "/api/v1/veterinarians/me/documents",
            data={"document_type": document_type},
            files={"document": (filename, b"%PDF-1.7\nvalid", "application/pdf")},
        )
        assert response.status_code == 201
    assert client.post("/api/v1/veterinarians/me/submit").status_code == 200
    return client.get("/api/v1/veterinarians/me/profile").json()["id"]


def test_admin_queue_supports_filter_search_pagination_and_priority(client, db, tmp_path) -> None:
    app.dependency_overrides[get_private_storage] = lambda: LocalPrivateStorage(tmp_path)
    try:
        first_profile_id = create_pending_application(client, "vet-queue-a@example.com")
        second_client = TestClient(app)
        register_vet(second_client, "vet-queue-b@example.com")
        assert second_client.put(
            "/api/v1/veterinarians/me/profile",
            json={**profile_payload(), "full_name": "دکتر علی رضایی"},
        ).status_code == 200
        create_admin(db)
        admin_client = login_admin(db)

        queue = admin_client.get("/api/v1/admin/veterinarians", params={"limit": 1})
        assert queue.status_code == 200
        assert queue.json()["total"] == 2
        assert queue.json()["items"][0]["id"] == first_profile_id
        assert queue.json()["items"][0]["document_count"] == 2

        filtered = admin_client.get(
            "/api/v1/admin/veterinarians",
            params={"verification_status": "draft", "search": "علی", "offset": 0, "limit": 20},
        )
        assert filtered.status_code == 200
        assert [item["full_name"] for item in filtered.json()["items"]] == ["دکتر علی رضایی"]
    finally:
        app.dependency_overrides.pop(get_private_storage, None)


def test_only_active_admin_can_access_admin_endpoints(client, db) -> None:
    assert client.get("/api/v1/admin/veterinarians").status_code == 401

    client.post(
        "/api/v1/auth/register",
        json={"email": "customer-admin-api@example.com", "password": "correct horse", "role": "customer"},
    )
    client.post(
        "/api/v1/auth/login",
        json={"email": "customer-admin-api@example.com", "password": "correct horse"},
    )
    assert client.get("/api/v1/admin/veterinarians").status_code == 403

    vet_client = TestClient(app)
    register_vet(vet_client, "vet-admin-api@example.com")
    assert vet_client.get("/api/v1/admin/veterinarians").status_code == 403

    manager = create_admin(db, "manager-admin-api@example.com")
    manager.role = UserRole.pet_shop_manager
    db.commit()
    manager_client = login_admin(db, "manager-admin-api@example.com")
    assert manager_client.get("/api/v1/admin/veterinarians").status_code == 403

    admin = create_admin(db, "real-admin-api@example.com")
    admin_client = login_admin(db, "real-admin-api@example.com")
    assert admin_client.get("/api/v1/admin/veterinarians").status_code == 200
    assert admin.account_status is AccountStatus.active


def test_admin_can_inspect_and_download_only_matching_profile_documents(client, db, tmp_path) -> None:
    app.dependency_overrides[get_private_storage] = lambda: LocalPrivateStorage(tmp_path)
    try:
        profile_id = create_pending_application(client, "vet-admin-docs@example.com")
        admin = create_admin(db)
        admin_client = login_admin(db)

        documents = admin_client.get(f"/api/v1/admin/veterinarians/{profile_id}/documents")
        assert documents.status_code == 200
        assert len(documents.json()) == 2
        assert "storage_key" not in documents.json()[0]

        document_id = documents.json()[0]["id"]
        downloaded = admin_client.get(f"/api/v1/admin/veterinarians/{profile_id}/documents/{document_id}")
        assert downloaded.status_code == 200
        assert downloaded.content.startswith(b"%PDF-")

        wrong_profile = admin_client.get(f"/api/v1/admin/veterinarians/{profile_id + 999}/documents/{document_id}")
        assert wrong_profile.status_code == 404
        assert admin.id == db.scalar(select(User.id).where(User.email == "admin-review@example.com"))
    finally:
        app.dependency_overrides.pop(get_private_storage, None)


def test_admin_can_view_veterinarian_profile_photo_without_storage_key(client, db, tmp_path) -> None:
    app.dependency_overrides[get_private_storage] = lambda: LocalPrivateStorage(tmp_path)
    try:
        register_vet(client, "vet-admin-photo@example.com")
        assert client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
        uploaded = client.post(
            "/api/v1/veterinarians/me/profile/photo",
            files={"photo": ("profile.png", b"\x89PNG\r\n\x1a\nprofile", "image/png")},
        )
        profile_id = uploaded.json()["id"]
        create_admin(db)
        admin_client = login_admin(db)
        detail = admin_client.get(f"/api/v1/admin/veterinarians/{profile_id}")
        assert detail.status_code == 200
        assert detail.json()["profile_photo_url"] == f"/admin/veterinarians/{profile_id}/photo"
        assert "profile_photo_key" not in detail.json()
        photo = admin_client.get(f"/api/v1/admin/veterinarians/{profile_id}/photo")
        assert photo.status_code == 200
        assert photo.content.startswith(b"\x89PNG")
    finally:
        app.dependency_overrides.pop(get_private_storage, None)


def test_admin_approve_reject_and_audit_history(client, db) -> None:
    first_profile_id = create_pending_application(client, "vet-approve@example.com")
    admin = create_admin(db)
    admin_client = login_admin(db)

    approved = admin_client.post(f"/api/v1/admin/veterinarians/{first_profile_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["verification_status"] == "approved"
    assert approved.json()["is_public"] is False
    published = admin_client.post(f"/api/v1/admin/veterinarians/{first_profile_id}/publish")
    assert published.status_code == 200
    assert published.json()["is_public"] is True
    assert published.json()["public_slug"] == f"veterinarian-{first_profile_id}"
    assert admin_client.get("/api/v1/public/veterinarians").json()["total"] == 1
    unpublished = admin_client.post(f"/api/v1/admin/veterinarians/{first_profile_id}/unpublish")
    assert unpublished.status_code == 200
    assert unpublished.json()["is_public"] is False
    assert admin_client.post(f"/api/v1/admin/veterinarians/{first_profile_id}/approve").status_code == 409

    reviews = admin_client.get(f"/api/v1/admin/veterinarians/{first_profile_id}/reviews")
    assert reviews.status_code == 200
    assert len(reviews.json()) == 1
    assert reviews.json()[0]["reviewer_user_id"] == admin.id
    assert reviews.json()[0]["to_status"] == "approved"

    second_client = TestClient(app)
    second_profile_id = create_pending_application(second_client, "vet-reject@example.com")
    assert admin_client.post(
        f"/api/v1/admin/veterinarians/{second_profile_id}/reject",
        json={},
    ).status_code == 422
    rejected = admin_client.post(
        f"/api/v1/admin/veterinarians/{second_profile_id}/reject",
        json={"reason": "مدرک مجوز قابل خواندن نیست"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["verification_status"] == "rejected"
    assert rejected.json()["rejection_reason"] == "مدرک مجوز قابل خواندن نیست"


def test_admin_suspend_and_reinstate_with_transition_guards(client, db) -> None:
    profile_id = create_pending_application(client, "vet-suspend@example.com")
    create_admin(db)
    admin_client = login_admin(db)
    assert admin_client.post(f"/api/v1/admin/veterinarians/{profile_id}/approve").status_code == 200

    suspended = admin_client.post(
        f"/api/v1/admin/veterinarians/{profile_id}/suspend",
        json={"reason": "نیاز به بررسی مجدد مجوز"},
    )
    assert suspended.status_code == 200
    assert suspended.json()["verification_status"] == "suspended"
    assert suspended.json()["is_public"] is False

    reinstated = admin_client.post(f"/api/v1/admin/veterinarians/{profile_id}/reinstate")
    assert reinstated.status_code == 200
    assert reinstated.json()["verification_status"] == "approved"
    assert reinstated.json()["is_public"] is False
    assert admin_client.post(f"/api/v1/admin/veterinarians/{profile_id}/reinstate").status_code == 409


def test_eligibility_requires_approval_public_opt_in_and_active_account(db) -> None:
    user = User(email="eligibility@example.com", password_hash="hash", role=UserRole.veterinarian, account_status=AccountStatus.active)
    db.add(user)
    db.flush()
    profile = VeterinarianProfile(
        user_id=user.id,
        full_name="دکتر تست",
        veterinary_degree="DVM",
        university="دانشگاه",
        graduation_year=2020,
        experience_years=3,
        license_number="ELIGIBLE-1",
        license_issuing_authority="Authority",
        specialties=["cats"],
        verification_status=VeterinarianVerificationStatus.approved,
        is_public=False,
    )
    db.add(profile)
    db.commit()

    assert is_veterinarian_eligible(profile, user) is False
    profile.is_public = True
    assert is_veterinarian_eligible(profile, user) is True
    user.account_status = AccountStatus.disabled
    assert is_veterinarian_eligible(profile, user) is False
