from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.main import app
from app.models import (
    AccountStatus,
    User,
    UserRole,
    VeterinarianProfile,
    VeterinarianVerificationStatus,
)
from app.storage.local import LocalPrivateStorage
from app.storage.service import get_private_storage


def register_veterinarian(client, email: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct horse", "role": "veterinarian"},
    )
    assert response.status_code == 201
    assert response.json()["account_status"] == "active"
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "correct horse"},
    ).status_code == 200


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
        "languages": ["فارسی", "انگلیسی"],
        "biography": "معرفی حرفه‌ای",
        "clinic_name": "کلینیک نمونه",
    }


@pytest.fixture
def veterinarian_client(client, tmp_path):
    app.dependency_overrides[get_private_storage] = lambda: LocalPrivateStorage(tmp_path)
    yield client
    app.dependency_overrides.pop(get_private_storage, None)


def test_veterinarian_can_create_read_and_update_own_profile(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-profile@example.com")

    created = veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload())
    assert created.status_code == 200
    assert created.json()["verification_status"] == "draft"
    assert created.json()["is_public"] is False
    assert "profile_photo_key" not in created.json()
    assert "user_id" not in created.json()

    fetched = veterinarian_client.get("/api/v1/veterinarians/me/profile")
    assert fetched.status_code == 200
    assert fetched.json()["full_name"] == "دکتر مریم رضایی"

    updated = veterinarian_client.put(
        "/api/v1/veterinarians/me/profile",
        json={**profile_payload(), "biography": "معرفی به‌روزشده"},
    )
    assert updated.status_code == 200
    assert updated.json()["biography"] == "معرفی به‌روزشده"

    application = veterinarian_client.get("/api/v1/veterinarians/me/application")
    assert application.status_code == 200
    assert application.json()["status"] == "draft"


def test_customer_and_admin_cannot_use_veterinarian_owned_endpoints(client, db) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "customer-vet-api@example.com", "password": "correct horse", "role": "customer"},
    )
    client.post(
        "/api/v1/auth/login",
        json={"email": "customer-vet-api@example.com", "password": "correct horse"},
    )
    assert client.get("/api/v1/veterinarians/me/profile").status_code == 403

    admin = User(
        email="admin-vet-api@example.com",
        password_hash=hash_password("correct horse"),
        role=UserRole.admin,
        account_status=AccountStatus.active,
    )
    db.add(admin)
    db.commit()
    admin_client = TestClient(app)
    assert admin_client.post(
        "/api/v1/auth/login",
        json={"email": "admin-vet-api@example.com", "password": "correct horse"},
    ).status_code == 200
    assert admin_client.get("/api/v1/veterinarians/me/profile").status_code == 403


def test_profile_status_fields_cannot_be_tampered(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-tamper@example.com")
    response = veterinarian_client.put(
        "/api/v1/veterinarians/me/profile",
        json={**profile_payload(), "verification_status": "approved", "is_public": True},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "blocked_status",
    [
        VeterinarianVerificationStatus.pending_review,
        VeterinarianVerificationStatus.suspended,
    ],
)
def test_profile_cannot_be_edited_after_submission_states(veterinarian_client, db, blocked_status) -> None:
    register_veterinarian(veterinarian_client, f"vet-{blocked_status.value}@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.full_name == "دکتر مریم رضایی"))
    profile.verification_status = blocked_status
    db.commit()

    response = veterinarian_client.put(
        "/api/v1/veterinarians/me/profile",
        json={**profile_payload(), "biography": "تغییر غیرمجاز"},
    )
    assert response.status_code == 409


def test_approved_veterinarian_can_edit_but_changes_return_to_admin_review(veterinarian_client, db) -> None:
    register_veterinarian(veterinarian_client, "vet-approved-edit@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.full_name == "دکتر مریم رضایی"))
    profile.verification_status = VeterinarianVerificationStatus.approved
    profile.is_public = True
    db.commit()

    response = veterinarian_client.put(
        "/api/v1/veterinarians/me/profile",
        json={**profile_payload(), "biography": "به‌روزرسانی حرفه‌ای"},
    )
    assert response.status_code == 200
    assert response.json()["verification_status"] == "pending_review"
    assert response.json()["is_public"] is False


def test_veterinarian_can_upload_and_download_profile_photo(veterinarian_client, db) -> None:
    register_veterinarian(veterinarian_client, "vet-photo@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.full_name == "دکتر مریم رضایی"))
    profile.verification_status = VeterinarianVerificationStatus.approved
    db.commit()

    uploaded = veterinarian_client.post(
        "/api/v1/veterinarians/me/profile/photo",
        files={"photo": ("profile.png", b"\x89PNG\r\n\x1a\nprofile", "image/png")},
    )
    assert uploaded.status_code == 200
    assert uploaded.json()["verification_status"] == "pending_review"
    assert uploaded.json()["profile_photo_url"] == "/veterinarians/me/profile/photo"

    downloaded = veterinarian_client.get("/api/v1/veterinarians/me/profile/photo")
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"\x89PNG")


def test_rejected_profile_can_be_edited_and_shows_feedback(veterinarian_client, db) -> None:
    register_veterinarian(veterinarian_client, "vet-rejected@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.full_name == "دکتر مریم رضایی"))
    profile.verification_status = VeterinarianVerificationStatus.rejected
    profile.rejection_reason = "لطفاً مدرک کامل‌تری ارسال کنید"
    profile.reviewed_at = datetime.now(timezone.utc)
    db.commit()

    response = veterinarian_client.put(
        "/api/v1/veterinarians/me/profile",
        json={**profile_payload(), "biography": "نسخه اصلاح‌شده"},
    )
    assert response.status_code == 200
    assert response.json()["rejection_reason"] == "لطفاً مدرک کامل‌تری ارسال کنید"


def test_document_upload_download_delete_and_cross_owner_protection(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-doc-a@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    uploaded = veterinarian_client.post(
        "/api/v1/veterinarians/me/documents",
        data={"document_type": "license"},
        files={"document": ("license.pdf", b"%PDF-1.7\nprivate document", "application/pdf")},
    )
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert "storage_key" not in document
    assert "private_upload" not in str(document)

    downloaded = veterinarian_client.get(f"/api/v1/veterinarians/me/documents/{document['id']}")
    assert downloaded.status_code == 200
    assert downloaded.content.startswith(b"%PDF-")

    assert veterinarian_client.delete(f"/api/v1/veterinarians/me/documents/{document['id']}").status_code == 204
    assert veterinarian_client.get(f"/api/v1/veterinarians/me/documents/{document['id']}").status_code == 404


def test_veterinarian_cannot_access_another_veterinarians_document(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-owner-a@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    uploaded = veterinarian_client.post(
        "/api/v1/veterinarians/me/documents",
        data={"document_type": "license"},
        files={"document": ("license.pdf", b"%PDF-1.7\nprivate document", "application/pdf")},
    )
    document_id = uploaded.json()["id"]

    second_client = TestClient(app)
    register_veterinarian(second_client, "vet-owner-b@example.com")
    assert second_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    assert second_client.get("/api/v1/veterinarians/me/documents").json() == []
    assert second_client.get(f"/api/v1/veterinarians/me/documents/{document_id}").status_code == 404
    assert second_client.delete(f"/api/v1/veterinarians/me/documents/{document_id}").status_code == 404


def test_invalid_document_signature_and_size_are_rejected(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-doc-validation@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200

    invalid = veterinarian_client.post(
        "/api/v1/veterinarians/me/documents",
        data={"document_type": "license"},
        files={"document": ("license.pdf", b"not a pdf", "application/pdf")},
    )
    assert invalid.status_code == 415

    oversized = veterinarian_client.post(
        "/api/v1/veterinarians/me/documents",
        data={"document_type": "license"},
        files={"document": ("license.pdf", b"%PDF-" + b"x" * (10 * 1024 * 1024), "application/pdf")},
    )
    assert oversized.status_code == 413


def test_submission_requires_license_and_degree_documents(veterinarian_client) -> None:
    register_veterinarian(veterinarian_client, "vet-submit-missing@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200

    response = veterinarian_client.post("/api/v1/veterinarians/me/submit")
    assert response.status_code == 422
    assert "documents" in {error["field"] for error in response.json()["detail"]}


def test_successful_submission_clears_rejection_and_blocks_resubmission(veterinarian_client, db) -> None:
    register_veterinarian(veterinarian_client, "vet-submit-success@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200
    profile = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.full_name == "دکتر مریم رضایی"))
    profile.rejection_reason = "قبلی"
    db.commit()

    for document_type, filename in (("license", "license.pdf"), ("degree", "degree.pdf")):
        response = veterinarian_client.post(
            "/api/v1/veterinarians/me/documents",
            data={"document_type": document_type},
            files={"document": (filename, b"%PDF-1.7\nvalid", "application/pdf")},
        )
        assert response.status_code == 201

    submitted = veterinarian_client.post("/api/v1/veterinarians/me/submit")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending_review"
    assert submitted.json()["rejection_reason"] is None

    again = veterinarian_client.post("/api/v1/veterinarians/me/submit")
    assert again.status_code == 409


def test_document_storage_is_cleaned_when_database_commit_fails(veterinarian_client, monkeypatch, tmp_path) -> None:
    register_veterinarian(veterinarian_client, "vet-storage-cleanup@example.com")
    assert veterinarian_client.put("/api/v1/veterinarians/me/profile", json=profile_payload()).status_code == 200

    def fail_commit(self: Session) -> None:
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(Session, "commit", fail_commit)
    with pytest.raises(RuntimeError):
        veterinarian_client.post(
            "/api/v1/veterinarians/me/documents",
            data={"document_type": "license"},
            files={"document": ("license.pdf", b"%PDF-1.7\nvalid", "application/pdf")},
        )

    assert not list(tmp_path.rglob("*.pdf"))
