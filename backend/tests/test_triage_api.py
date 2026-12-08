from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.main import app
from app.models import (
    TriageContentVersion,
    TriageContentVersionStatus,
    TriageGuidance,
    TriageGuidanceAvailability,
    TriageQuestion,
    TriageQuestionAnswerType,
    TriageQuestionOption,
    TriageQuestionScope,
    TriageSeverity,
    TriageSymptom,
)


def register_and_login(client, email: str) -> None:
    assert client.post("/api/v1/auth/register", json={"email": email, "password": "correct horse"}).status_code == 201
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "correct horse"}).status_code == 200


def seed_content(db, approved: bool = True):
    version = TriageContentVersion(
        version="test-approved" if approved else "test-draft",
        source_filename="test.xlsx",
        source_checksum=("a" if approved else "b") * 64,
        status=TriageContentVersionStatus.approved if approved else TriageContentVersionStatus.draft,
    )
    db.add(version)
    db.flush()
    symptoms = []
    for row, title in ((2, "عق زدن و حالت تهوع"), (3, "بالا آوردن و استفراغ")):
        symptom = TriageSymptom(
            content_version_id=version.id,
            title_original=title,
            title_search_normalized=title.replace(" ", ""),
            source_sheet="Sheet1",
            source_row=row,
        )
        symptom.guidance = [
            TriageGuidance(severity=severity, guidance_original=f"راهنمای {title} {severity.value}", availability_status=TriageGuidanceAvailability.provided, source_cell=f"{column}{row}", display_order=order)
            for order, (column, severity) in enumerate((("B", TriageSeverity.green), ("C", TriageSeverity.yellow), ("D", TriageSeverity.red)), start=1)
        ]
        db.add(symptom)
        symptoms.append(symptom)
    question = TriageQuestion(question_key="vaccination_status", question_text_original="حیوان واکسینه شده است", answer_type=TriageQuestionAnswerType.single_choice, required=True, display_order=1, scope=TriageQuestionScope.global_scope)
    question.options = [TriageQuestionOption(option_key="yes", label_original="بله", value="yes", display_order=1), TriageQuestionOption(option_key="no", label_original="خیر", value="no", display_order=2)]
    db.add(question)
    db.commit()
    return version, symptoms, question


def test_public_content_hides_draft_and_returns_all_guidance(client, db):
    seed_content(db, approved=False)
    assert client.get("/api/v1/triage/symptoms").json()["total"] == 0
    db.scalar(select(TriageContentVersion)).status = TriageContentVersionStatus.approved
    db.commit()
    response = client.get("/api/v1/triage/symptoms?limit=1")
    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["items"][0]["guidance"]) == 3
    assert client.get("/api/v1/triage/symptoms/search?q=تهوع").json()["total"] == 1
    assert client.get("/api/v1/triage/symptoms/1").status_code == 200


def test_authenticated_customer_can_preview_draft_only_in_explicit_development_mode(client, db):
    seed_content(db, approved=False)
    register_and_login(client, "draft-preview@example.com")
    app.dependency_overrides[get_settings] = lambda: Settings(database_url="sqlite://", app_env="development", triage_allow_draft_preview=False)
    try:
        assert client.get("/api/v1/triage/symptoms").json()["total"] == 0
        app.dependency_overrides[get_settings] = lambda: Settings(database_url="sqlite://", app_env="development", triage_allow_draft_preview=True)
        assert client.get("/api/v1/triage/symptoms").json()["total"] == 2
        assert len(client.get("/api/v1/triage/questions").json()) == 1
        pet = client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat"}).json()
        assert client.post("/api/v1/triage/sessions", json={"pet_id": pet["id"]}).status_code == 201
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_authenticated_customer_cannot_preview_draft_in_production_mode(client, db):
    seed_content(db, approved=False)
    register_and_login(client, "draft-production@example.com")
    app.dependency_overrides[get_settings] = lambda: Settings(database_url="sqlite://", app_env="production", triage_allow_draft_preview=True)
    try:
        assert client.get("/api/v1/triage/symptoms").json()["total"] == 0
        assert client.get("/api/v1/triage/questions").json() == []
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_questions_and_session_preserve_multiple_symptoms(client, db):
    _, symptoms, question = seed_content(db)
    register_and_login(client, "triage-api@example.com")
    pet = client.post("/api/v1/pets", json={"name": "پشمک", "species": "cat"}).json()
    created = client.post("/api/v1/triage/sessions", json={"pet_id": pet["id"]})
    assert created.status_code == 201
    session_id = created.json()["id"]
    selected = client.put(f"/api/v1/triage/sessions/{session_id}/symptoms", json={"symptom_ids": [symptoms[0].id, symptoms[1].id]})
    assert selected.status_code == 200
    assert len(selected.json()["symptoms"]) == 2
    questions = client.get("/api/v1/triage/questions")
    assert questions.status_code == 200
    assert questions.json()[0]["options"][0]["label_original"] == "بله"
    option_id = question.options[0].id
    answered = client.put(f"/api/v1/triage/sessions/{session_id}/answers", json={"answers": [{"question_id": question.id, "selected_option_id": option_id}]})
    assert answered.status_code == 200
    completed = client.post(f"/api/v1/triage/sessions/{session_id}/complete")
    assert completed.status_code == 200
    body = completed.json()
    assert body["status"] == "completed"
    assert body["result"]["decision_status"] == "pending_rules"
    assert len(body["result"]["symptoms"]) == 2
    assert len(body["result"]["symptoms"][0]["guidance"]) == 3
    assert client.put(f"/api/v1/triage/sessions/{session_id}/symptoms", json={"symptom_ids": [symptoms[0].id]}).status_code == 409


def test_session_pet_and_session_ownership_are_enforced(client, db):
    _, symptoms, _ = seed_content(db)
    register_and_login(client, "owner-one@example.com")
    pet = client.post("/api/v1/pets", json={"name": "رمیو", "species": "dog"}).json()
    session = client.post("/api/v1/triage/sessions", json={"pet_id": pet["id"]}).json()
    client.post("/api/v1/auth/logout")
    register_and_login(client, "owner-two@example.com")
    assert client.post("/api/v1/triage/sessions", json={"pet_id": pet["id"]}).status_code == 404
    assert client.get(f"/api/v1/triage/sessions/{session['id']}").status_code == 404
    assert client.put(f"/api/v1/triage/sessions/{session['id']}/symptoms", json={"symptom_ids": [symptoms[0].id]}).status_code == 404


def test_answer_option_must_belong_to_question(client, db):
    _, symptoms, question = seed_content(db)
    register_and_login(client, "answer-validation@example.com")
    pet = client.post("/api/v1/pets", json={"name": "هاپو", "species": "dog"}).json()
    session = client.post("/api/v1/triage/sessions", json={"pet_id": pet["id"]}).json()
    assert client.put(f"/api/v1/triage/sessions/{session['id']}/symptoms", json={"symptom_ids": [symptoms[0].id]}).status_code == 200
    assert client.put(f"/api/v1/triage/sessions/{session['id']}/answers", json={"answers": [{"question_id": question.id, "selected_option_id": 99999}]}).status_code == 400
    assert client.put(f"/api/v1/triage/sessions/{session['id']}/answers", json={"answers": [{"question_id": question.id, "selected_option_id": question.options[0].id, "text_value": "conflict"}]}).status_code == 422
