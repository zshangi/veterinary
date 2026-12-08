from app.models import AccountStatus, User, UserRole, VeterinarianProfile, VeterinarianVerificationStatus


def make_vet(db, *, email, slug, status=VeterinarianVerificationStatus.approved, public=True, account=AccountStatus.active, name="دکتر آلفا", specialties=None):
    user = User(email=email, password_hash="hash", role=UserRole.veterinarian, account_status=account)
    db.add(user)
    db.flush()
    db.add(
        VeterinarianProfile(
            user_id=user.id,
            full_name=name,
            veterinary_degree="دکترای دامپزشکی",
            university="دانشگاه تهران",
            graduation_year=2018,
            experience_years=6,
            license_number="private-license",
            license_issuing_authority="private-authority",
            specialties=specialties or ["گربه"],
            languages=["فارسی"],
            biography="بیوگرافی عمومی",
            consultation_description="مشاوره عمومی",
            public_slug=slug,
            verification_status=status,
            is_public=public,
            rejection_reason="private review reason",
        )
    )
    db.commit()


def test_only_eligible_vets_are_listed_and_private_fields_are_excluded(client, db):
    make_vet(db, email="eligible@example.com", slug="eligible")
    for index, status in enumerate(("draft", "pending_review", "rejected", "suspended")):
        make_vet(db, email=f"{status}@example.com", slug=status, status=VeterinarianVerificationStatus(status))
    make_vet(db, email="optedout@example.com", slug="opted-out", public=False)
    make_vet(db, email="inactive@example.com", slug="inactive", account=AccountStatus.disabled)

    response = client.get("/api/v1/public/veterinarians")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["slug"] == "eligible"
    assert "user_id" not in body["items"][0]
    assert "profile_photo_key" not in body["items"][0]
    assert "rejection_reason" not in body["items"][0]
    assert "verification_status" not in body["items"][0]

    detail = client.get("/api/v1/public/veterinarians/eligible")
    assert detail.status_code == 200
    assert "license_number" not in detail.json()
    assert "license_issuing_authority" not in detail.json()

    assert client.get("/api/v1/public/veterinarians/inactive").status_code == 404


def test_public_directory_search_specialty_pagination_and_stable_order(client, db):
    make_vet(db, email="z@example.com", slug="z", name="دکتر زتا", specialties=["پرندگان"])
    make_vet(db, email="a@example.com", slug="a", name="دکتر آلفا", specialties=["گربه"])
    make_vet(db, email="b@example.com", slug="b", name="دکتر بتا", specialties=["پرندگان"])

    assert [item["slug"] for item in client.get("/api/v1/public/veterinarians?specialty=پرندگان").json()["items"]] == ["b", "z"]
    assert client.get("/api/v1/public/veterinarians?search=آلفا").json()["total"] == 1
    page = client.get("/api/v1/public/veterinarians?offset=1&limit=1").json()
    assert page["total"] == 3
    assert page["items"][0]["slug"] == "b"


def test_ineligible_slug_is_not_disclosed(client, db):
    make_vet(db, email="pending@example.com", slug="hidden", status=VeterinarianVerificationStatus.pending_review)
    assert client.get("/api/v1/public/veterinarians/hidden").status_code == 404
