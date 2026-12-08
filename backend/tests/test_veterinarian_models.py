import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from app.models import (
    AccountStatus,
    User,
    UserRole,
    VeterinarianDocument,
    VeterinarianDocumentType,
    VeterinarianProfile,
    VeterinarianReview,
    VeterinarianVerificationStatus,
)


def veterinarian_profile(user_id: int) -> VeterinarianProfile:
    return VeterinarianProfile(
        user_id=user_id,
        full_name="دکتر مریم رضایی",
        veterinary_degree="Doctor of Veterinary Medicine",
        university="دانشگاه تهران",
        graduation_year=2018,
        experience_years=6,
        license_number="VET-12345",
        license_issuing_authority="سازمان نظام دامپزشکی",
        specialties=["small_animals"],
    )


def test_veterinarian_models_relationships_and_defaults(db) -> None:
    user = User(email="vet@example.com", password_hash="hash", role=UserRole.veterinarian, account_status=AccountStatus.active)
    reviewer = User(email="admin@example.com", password_hash="hash", role=UserRole.admin, account_status=AccountStatus.active)
    db.add_all([user, reviewer])
    db.flush()

    profile = veterinarian_profile(user.id)
    document = VeterinarianDocument(
        profile=profile,
        uploaded_by_user_id=user.id,
        document_type=VeterinarianDocumentType.license,
        original_filename="license.pdf",
        content_type="application/pdf",
        byte_size=1024,
        storage_key="veterinarians/1/license.pdf",
        checksum_sha256="a" * 64,
    )
    review = VeterinarianReview(
        profile=profile,
        reviewer_user_id=reviewer.id,
        from_status=VeterinarianVerificationStatus.pending_review,
        to_status=VeterinarianVerificationStatus.approved,
    )
    db.add_all([profile, document, review])
    db.commit()

    saved = db.scalar(select(VeterinarianProfile).where(VeterinarianProfile.user_id == user.id))
    assert saved.verification_status is VeterinarianVerificationStatus.draft
    assert saved.is_public is False
    assert saved.documents[0].profile is saved
    assert saved.reviews[0].reviewer is reviewer
    assert saved.reviews[0].to_status is VeterinarianVerificationStatus.approved


def test_veterinarian_profile_user_id_is_unique(db) -> None:
    user = User(email="vet-unique@example.com", password_hash="hash", role=UserRole.veterinarian)
    db.add(user)
    db.flush()
    db.add_all([veterinarian_profile(user.id), veterinarian_profile(user.id)])

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_veterinarian_document_size_constraint(db) -> None:
    user = User(email="vet-size@example.com", password_hash="hash", role=UserRole.veterinarian)
    db.add(user)
    db.flush()
    profile = veterinarian_profile(user.id)
    db.add(profile)
    db.flush()
    db.add(
        VeterinarianDocument(
            profile=profile,
            document_type=VeterinarianDocumentType.degree,
            original_filename="degree.pdf",
            content_type="application/pdf",
            byte_size=10 * 1024 * 1024 + 1,
            storage_key="veterinarians/1/degree.pdf",
            checksum_sha256="b" * 64,
        )
    )

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_reviewer_foreign_key_uses_set_null_retention_policy() -> None:
    foreign_key = next(
        foreign_key
        for foreign_key in VeterinarianReview.__table__.c.reviewer_user_id.foreign_keys
    )

    assert foreign_key.target_fullname == "users.id"
    assert foreign_key.ondelete == "SET NULL"
