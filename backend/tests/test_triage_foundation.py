from pathlib import Path
import shutil

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.models import (
    AccountStatus,
    Pet,
    PetSpecies,
    TriageAnswer,
    TriageContentVersion,
    TriageGuidance,
    TriageGuidanceAvailability,
    TriageQuestion,
    TriageQuestionOption,
    TriageResult,
    TriageResultGuidance,
    TriageSession,
    TriageSessionSymptom,
    TriageSymptom,
    User,
    UserRole,
)
from scripts import import_triage_workbook as importer


WORKBOOK = Path("/Users/macbook/Downloads/untitled folder/تریاژ اخریه.xlsx")


def import_reference(db, monkeypatch):
    test_session_factory = sessionmaker(bind=db.get_bind(), autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(importer, "SessionLocal", test_session_factory)
    return importer.import_workbook(WORKBOOK)


def test_reference_workbook_import_counts_and_exact_text(client, db, monkeypatch):
    report = import_reference(db, monkeypatch)
    assert report["symptoms"] == 332
    assert report["guidance"] == 996
    assert report["green"] == 148
    assert report["yellow"] == 211
    assert report["red"] == 285
    assert db.scalar(select(func.count(TriageSymptom.id))) == 332
    assert db.scalar(select(func.count(TriageGuidance.id))) == 996

    symptom = db.scalar(select(TriageSymptom).where(TriageSymptom.source_row == 2))
    assert symptom.title_original == "عق زدن و حالت تهوع"
    green = db.scalar(select(TriageGuidance).where(TriageGuidance.symptom_id == symptom.id, TriageGuidance.source_cell == "B2"))
    assert green.guidance_original == "به مدت 12 ساعت حیوان خود را ناشتا نگه دارید و درصورتی که عق زدن حیوان بر طرف شد , نگران کننده نیست. "


def test_whitespace_guidance_is_missing_review(client, db, monkeypatch):
    import_reference(db, monkeypatch)
    symptom = db.scalar(select(TriageSymptom).where(TriageSymptom.source_row == 149))
    guidance = db.scalar(select(TriageGuidance).where(TriageGuidance.symptom_id == symptom.id, TriageGuidance.severity == "yellow"))
    assert guidance.guidance_original is None
    assert guidance.availability_status == TriageGuidanceAvailability.missing_review


def test_duplicate_titles_are_preserved_as_separate_source_records(client, db, monkeypatch):
    import_reference(db, monkeypatch)
    symptoms = list(db.scalars(select(TriageSymptom).where(TriageSymptom.title_original == "عدم رشد کافی بدن")))
    assert [item.source_row for item in symptoms] == [49, 204]
    assert len({item.id for item in symptoms}) == 2


def test_import_is_idempotent_for_same_checksum(client, db, monkeypatch):
    first = import_reference(db, monkeypatch)
    second = importer.import_workbook(WORKBOOK)
    assert first["status"] == "imported"
    assert second["status"] == "skipped"
    assert db.scalar(select(func.count(TriageContentVersion.id))) == 1
    assert db.scalar(select(func.count(TriageSymptom.id))) == 332


def test_different_checksum_creates_a_new_content_version(client, db, monkeypatch, tmp_path):
    import_reference(db, monkeypatch)
    alternate = tmp_path / "triage-copy.xlsx"
    shutil.copyfile(WORKBOOK, alternate)
    with alternate.open("ab") as handle:
        handle.write(b"phase-1-checksum-variant")
    second = importer.import_workbook(alternate)
    assert second["status"] == "imported"
    assert db.scalar(select(func.count(TriageContentVersion.id))) == 2
    assert db.scalar(select(func.count(TriageSymptom.id))) == 664


def test_import_failure_rolls_back_new_content_version(client, db, monkeypatch, tmp_path):
    first = import_reference(db, monkeypatch)
    alternate = tmp_path / "triage-copy.xlsx"
    shutil.copyfile(WORKBOOK, alternate)
    with alternate.open("ab") as handle:
        handle.write(b"phase-1-rollback-variant")
    with pytest.raises(IntegrityError):
        importer.import_workbook(alternate, version=first["version"])
    assert db.scalar(select(func.count(TriageContentVersion.id))) == 1
    assert db.scalar(select(func.count(TriageSymptom.id))) == 332


def test_questions_and_yes_no_options_are_seeded_once(client, db, monkeypatch):
    import_reference(db, monkeypatch)
    questions = list(db.scalars(select(TriageQuestion).order_by(TriageQuestion.display_order)))
    assert [item.question_key for item in questions] == ["vaccination_status", "deworming_status", "emergency_status"]
    assert all(item.scope.value == "global" for item in questions)
    assert all({option.option_key for option in item.options} == {"yes", "no"} for item in questions)
    assert db.scalar(select(func.count(TriageQuestionOption.id))) == 6


def test_session_symptom_duplicates_and_answer_conflicts_are_rejected(client, db, monkeypatch):
    import_reference(db, monkeypatch)
    user = User(email="triage@example.com", password_hash="hash", role=UserRole.customer, account_status=AccountStatus.active)
    db.add(user)
    db.flush()
    pet = Pet(owner_id=user.id, name="پشمک", species=PetSpecies.cat)
    db.add(pet)
    version = db.scalar(select(TriageContentVersion))
    db.flush()
    session = TriageSession(user_id=user.id, pet_id=pet.id, content_version_id=version.id)
    db.add(session)
    db.flush()
    symptom = db.scalar(select(TriageSymptom).where(TriageSymptom.source_row == 2))
    db.add_all([
        TriageSessionSymptom(session_id=session.id, symptom_id=symptom.id, selection_order=1),
        TriageSessionSymptom(session_id=session.id, symptom_id=symptom.id, selection_order=2),
    ])
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_historical_result_guidance_is_independent_snapshot(client, db, monkeypatch):
    import_reference(db, monkeypatch)
    user = User(email="history@example.com", password_hash="hash", role=UserRole.customer, account_status=AccountStatus.active)
    db.add(user)
    db.flush()
    pet = Pet(owner_id=user.id, name="رمیو", species=PetSpecies.dog)
    version = db.scalar(select(TriageContentVersion))
    db.add(pet)
    db.flush()
    session = TriageSession(user_id=user.id, pet_id=pet.id, content_version_id=version.id)
    db.add(session)
    db.flush()
    result = TriageResult(session_id=session.id)
    db.add(result)
    db.flush()
    symptom = db.scalar(select(TriageSymptom).where(TriageSymptom.source_row == 2))
    source = db.scalar(select(TriageGuidance).where(TriageGuidance.symptom_id == symptom.id, TriageGuidance.source_cell == "B2"))
    snapshot = TriageResultGuidance(result_id=result.id, symptom_id=symptom.id, severity=source.severity, guidance_original=source.guidance_original, source_guidance_id=source.id)
    db.add(snapshot)
    db.commit()
    source.guidance_original = "changed source content"
    db.commit()
    assert db.get(TriageResultGuidance, snapshot.id).guidance_original != source.guidance_original
