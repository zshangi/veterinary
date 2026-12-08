from __future__ import annotations

from datetime import datetime, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.auth import get_optional_current_user, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import (
    Pet,
    TriageAnswer,
    TriageContentVersion,
    TriageContentVersionStatus,
    TriageDecisionStatus,
    TriageGuidance,
    TriageGuidanceAvailability,
    TriageQuestion,
    TriageQuestionOption,
    TriageResult,
    TriageResultGuidance,
    TriageSession,
    TriageSessionStatus,
    TriageSessionSymptom,
    TriageSeverity,
    TriageSymptom,
    User,
    UserRole,
)

router = APIRouter(prefix="/triage", tags=["triage"])


class GuidanceResponse(BaseModel):
    severity: TriageSeverity
    guidance_original: str | None
    availability_status: TriageGuidanceAvailability
    source_cell: str
    display_order: int


class SymptomResponse(BaseModel):
    id: int
    title_original: str
    category: str | None
    species_scope: str | None
    source_sheet: str
    source_row: int
    guidance: list[GuidanceResponse]


class SymptomPage(BaseModel):
    items: list[SymptomResponse]
    total: int
    offset: int
    limit: int


class QuestionOptionResponse(BaseModel):
    id: int
    option_key: str
    label_original: str
    value: str
    display_order: int


class QuestionResponse(BaseModel):
    id: int
    question_key: str
    question_text_original: str
    answer_type: str
    required: bool
    display_order: int
    scope: str
    options: list[QuestionOptionResponse]


class TriageSessionCreate(BaseModel):
    pet_id: int = Field(gt=0)


class SessionSymptomUpdate(BaseModel):
    symptom_ids: list[int] = Field(min_length=1, max_length=100)


class AnswerInput(BaseModel):
    question_id: int = Field(gt=0)
    selected_option_id: int | None = Field(default=None, gt=0)
    boolean_value: bool | None = None
    numeric_value: float | None = None
    text_value: str | None = None

    @model_validator(mode="after")
    def has_one_value(self) -> "AnswerInput":
        values = [self.selected_option_id, self.boolean_value, self.numeric_value, self.text_value]
        if sum(value is not None for value in values) != 1:
            raise ValueError("هر پاسخ باید دقیقاً یک مقدار داشته باشد")
        return self


class SessionAnswersUpdate(BaseModel):
    answers: list[AnswerInput] = Field(min_length=1, max_length=100)


class SessionNotesUpdate(BaseModel):
    additional_notes: str | None = Field(default=None, max_length=5000)


class ResultResponse(BaseModel):
    id: int
    overall_severity: TriageSeverity | None
    calculation_rule_version: str | None
    decision_status: TriageDecisionStatus
    action_type: str | None
    symptoms: list[SymptomResponse]


class SessionResponse(BaseModel):
    id: int
    user_id: int
    pet_id: int
    content_version_id: int
    status: TriageSessionStatus
    started_at: datetime | None
    completed_at: datetime | None
    additional_notes: str | None
    symptoms: list[SymptomResponse]
    answers: list[dict[str, object]]
    result: ResultResponse | None

    model_config = ConfigDict(from_attributes=True)


def _normalized_query(value: str) -> str:
    value = value.replace("\u200c", "").replace("\u200f", "").replace("\u200e", "")
    return re.sub(r"[\s\u0640]+", "", value).casefold()


def _visible_version(db: Session, user: User | None, settings: Settings) -> TriageContentVersion | None:
    approved = db.scalar(
        select(TriageContentVersion)
        .where(TriageContentVersion.status == TriageContentVersionStatus.approved)
        .order_by(TriageContentVersion.id.desc())
    )
    if approved is not None:
        return approved
    if user is None or user.role != UserRole.customer:
        return None
    if settings.app_env != "development" or not settings.triage_allow_draft_preview:
        return None
    return db.scalar(
        select(TriageContentVersion)
        .where(TriageContentVersion.status == TriageContentVersionStatus.draft)
        .order_by(TriageContentVersion.id.desc())
    )


def _guidance_response(item: TriageGuidance) -> GuidanceResponse:
    return GuidanceResponse(
        severity=item.severity,
        guidance_original=item.guidance_original,
        availability_status=item.availability_status,
        source_cell=item.source_cell,
        display_order=item.display_order,
    )


def _symptom_response(item: TriageSymptom) -> SymptomResponse:
    guidance = sorted(item.guidance, key=lambda value: value.display_order)
    return SymptomResponse(
        id=item.id,
        title_original=item.title_original,
        category=item.category,
        species_scope=item.species_scope,
        source_sheet=item.source_sheet,
        source_row=item.source_row,
        guidance=[_guidance_response(value) for value in guidance],
    )


def _symptom_query(version_id: int):
    return (
        select(TriageSymptom)
        .where(
            TriageSymptom.content_version_id == version_id,
            TriageSymptom.is_active.is_(True),
        )
        .options(selectinload(TriageSymptom.guidance))
    )


@router.get("/symptoms", response_model=SymptomPage)
def list_triage_symptoms(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    user: User | None = Depends(get_optional_current_user),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SymptomPage:
    version = _visible_version(db, user, settings)
    if version is None:
        return SymptomPage(items=[], total=0, offset=offset, limit=limit)
    base = _symptom_query(version.id)
    total = db.scalar(select(func.count()).select_from(base.order_by(None).subquery())) or 0
    symptoms = list(db.scalars(base.order_by(TriageSymptom.id.asc()).offset(offset).limit(limit)).all())
    return SymptomPage(items=[_symptom_response(item) for item in symptoms], total=total, offset=offset, limit=limit)


@router.get("/symptoms/search", response_model=SymptomPage)
def search_triage_symptoms(
    q: str = Query(min_length=1, max_length=120),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    user: User | None = Depends(get_optional_current_user),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SymptomPage:
    version = _visible_version(db, user, settings)
    if version is None:
        return SymptomPage(items=[], total=0, offset=offset, limit=limit)
    normalized = _normalized_query(q)
    base = _symptom_query(version.id).where(TriageSymptom.title_search_normalized.ilike(f"%{normalized}%"))
    total = db.scalar(select(func.count()).select_from(base.order_by(None).subquery())) or 0
    symptoms = list(db.scalars(base.order_by(TriageSymptom.id.asc()).offset(offset).limit(limit)).all())
    return SymptomPage(items=[_symptom_response(item) for item in symptoms], total=total, offset=offset, limit=limit)


@router.get("/symptoms/{symptom_id}", response_model=SymptomResponse)
def get_triage_symptom(
    symptom_id: int,
    user: User | None = Depends(get_optional_current_user),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SymptomResponse:
    version = _visible_version(db, user, settings)
    if version is None:
        raise HTTPException(status_code=404, detail="علامت پیدا نشد")
    symptom = db.scalar(_symptom_query(version.id).where(TriageSymptom.id == symptom_id))
    if symptom is None:
        raise HTTPException(status_code=404, detail="علامت پیدا نشد")
    return _symptom_response(symptom)


@router.get("/questions", response_model=list[QuestionResponse])
def list_triage_questions(
    user: User | None = Depends(get_optional_current_user),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> list[QuestionResponse]:
    if _visible_version(db, user, settings) is None:
        return []
    questions = list(
        db.scalars(
            select(TriageQuestion)
            .where(TriageQuestion.is_active.is_(True))
            .options(selectinload(TriageQuestion.options))
            .order_by(TriageQuestion.display_order.asc(), TriageQuestion.id.asc())
        ).all()
    )
    return [
        QuestionResponse(
            id=item.id,
            question_key=item.question_key,
            question_text_original=item.question_text_original,
            answer_type=item.answer_type.value,
            required=item.required,
            display_order=item.display_order,
            scope=item.scope.value,
            options=[
                QuestionOptionResponse(
                    id=option.id,
                    option_key=option.option_key,
                    label_original=option.label_original,
                    value=option.value,
                    display_order=option.display_order,
                )
                for option in sorted(item.options, key=lambda value: value.display_order)
            ],
        )
        for item in questions
    ]


def _session_query(user: User):
    return (
        select(TriageSession)
        .where(TriageSession.user_id == user.id)
        .options(
            selectinload(TriageSession.symptoms).selectinload(TriageSessionSymptom.symptom).selectinload(TriageSymptom.guidance),
            selectinload(TriageSession.answers),
            selectinload(TriageSession.result).selectinload(TriageResult.guidance),
        )
    )


def _session_or_404(db: Session, session_id: int, user: User) -> TriageSession:
    session = db.scalar(_session_query(user).where(TriageSession.id == session_id))
    if session is None:
        raise HTTPException(status_code=404, detail="جلسه تریاژ پیدا نشد")
    return session


def _ensure_editable(session: TriageSession) -> None:
    if session.status == TriageSessionStatus.completed:
        raise HTTPException(status_code=409, detail="جلسه تکمیل‌شده قابل ویرایش نیست")


def _answer_response(answer: TriageAnswer) -> dict[str, object]:
    return {
        "question_id": answer.question_id,
        "selected_option_id": answer.selected_option_id,
        "boolean_value": answer.boolean_value,
        "numeric_value": answer.numeric_value,
        "text_value": answer.text_value,
    }


def _result_response(result: TriageResult | None, session: TriageSession) -> ResultResponse | None:
    if result is None:
        return None
    return ResultResponse(
        id=result.id,
        overall_severity=result.overall_severity,
        calculation_rule_version=result.calculation_rule_version,
        decision_status=result.decision_status,
        action_type=result.action_type.value if result.action_type else None,
        symptoms=[_symptom_response(item.symptom) for item in session.symptoms],
    )


def _session_response(session: TriageSession) -> SessionResponse:
    return SessionResponse(
        id=session.id,
        user_id=session.user_id,
        pet_id=session.pet_id,
        content_version_id=session.content_version_id,
        status=session.status,
        started_at=session.started_at,
        completed_at=session.completed_at,
        additional_notes=session.additional_notes,
        symptoms=[_symptom_response(item.symptom) for item in session.symptoms],
        answers=[_answer_response(item) for item in session.answers],
        result=_result_response(session.result, session),
    )


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_triage_session(
    payload: TriageSessionCreate,
    user: User = Depends(require_roles(UserRole.customer)),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> SessionResponse:
    version = _visible_version(db, user, settings)
    if version is None:
        raise HTTPException(status_code=409, detail="محتوای تاییدشده تریاژ در دسترس نیست")
    pet = db.scalar(select(Pet).where(Pet.id == payload.pet_id, Pet.owner_id == user.id))
    if pet is None:
        raise HTTPException(status_code=404, detail="حیوان خانگی پیدا نشد")
    session = TriageSession(
        user_id=user.id,
        pet_id=pet.id,
        content_version_id=version.id,
        started_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()
    session = _session_or_404(db, session.id, user)
    return _session_response(session)


@router.get("/sessions", response_model=list[SessionResponse])
def list_triage_sessions(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> list[SessionResponse]:
    sessions = list(db.scalars(_session_query(user).order_by(TriageSession.created_at.desc()).offset(offset).limit(limit)).all())
    return [_session_response(item) for item in sessions]


@router.get("/sessions/{session_id}", response_model=SessionResponse)
def get_triage_session(
    session_id: int,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> SessionResponse:
    return _session_response(_session_or_404(db, session_id, user))


@router.patch("/sessions/{session_id}", response_model=SessionResponse)
def update_triage_session_notes(
    session_id: int,
    payload: SessionNotesUpdate,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> SessionResponse:
    session = _session_or_404(db, session_id, user)
    _ensure_editable(session)
    session.additional_notes = payload.additional_notes
    db.commit()
    return _session_response(_session_or_404(db, session_id, user))


@router.put("/sessions/{session_id}/symptoms", response_model=SessionResponse)
def replace_session_symptoms(
    session_id: int,
    payload: SessionSymptomUpdate,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> SessionResponse:
    session = _session_or_404(db, session_id, user)
    _ensure_editable(session)
    if len(set(payload.symptom_ids)) != len(payload.symptom_ids):
        raise HTTPException(status_code=422, detail="یک علامت نمی‌تواند دوبار انتخاب شود")
    symptoms = list(
        db.scalars(
            select(TriageSymptom)
            .where(
                TriageSymptom.id.in_(payload.symptom_ids),
                TriageSymptom.content_version_id == session.content_version_id,
                TriageSymptom.is_active.is_(True),
            )
            .options(selectinload(TriageSymptom.guidance))
        ).all()
    )
    by_id = {item.id: item for item in symptoms}
    if len(by_id) != len(payload.symptom_ids):
        raise HTTPException(status_code=400, detail="یک یا چند علامت متعلق به نسخه فعال تریاژ نیست")
    session.symptoms = [
        TriageSessionSymptom(symptom=by_id[symptom_id], selection_order=order)
        for order, symptom_id in enumerate(payload.symptom_ids, start=1)
    ]
    if session.status == TriageSessionStatus.draft:
        session.status = TriageSessionStatus.in_progress
    db.commit()
    return _session_response(_session_or_404(db, session_id, user))


@router.put("/sessions/{session_id}/answers", response_model=SessionResponse)
def replace_session_answers(
    session_id: int,
    payload: SessionAnswersUpdate,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> SessionResponse:
    session = _session_or_404(db, session_id, user)
    _ensure_editable(session)
    question_ids = [answer.question_id for answer in payload.answers]
    if len(set(question_ids)) != len(question_ids):
        raise HTTPException(status_code=422, detail="برای هر سؤال فقط یک پاسخ مجاز است")
    questions = list(
        db.scalars(
            select(TriageQuestion)
            .where(TriageQuestion.id.in_(question_ids), TriageQuestion.is_active.is_(True))
            .options(selectinload(TriageQuestion.options))
        ).all()
    )
    question_map = {item.id: item for item in questions}
    if len(question_map) != len(question_ids):
        raise HTTPException(status_code=400, detail="یک یا چند سؤال معتبر نیست")
    for answer in payload.answers:
        question = question_map[answer.question_id]
        option_ids = {option.id for option in question.options}
        if answer.selected_option_id is not None and answer.selected_option_id not in option_ids:
            raise HTTPException(status_code=400, detail="گزینه انتخاب‌شده متعلق به سؤال نیست")
    session.answers = [TriageAnswer(**answer.model_dump()) for answer in payload.answers]
    db.commit()
    return _session_response(_session_or_404(db, session_id, user))


@router.post("/sessions/{session_id}/complete", response_model=SessionResponse)
def complete_triage_session(
    session_id: int,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> SessionResponse:
    session = _session_or_404(db, session_id, user)
    if session.status == TriageSessionStatus.completed:
        return _session_response(session)
    if not session.symptoms:
        raise HTTPException(status_code=400, detail="حداقل یک علامت را انتخاب کنید")
    session.status = TriageSessionStatus.completed
    session.completed_at = datetime.now(timezone.utc)
    result = TriageResult(decision_status=TriageDecisionStatus.pending_rules)
    session.result = result
    db.add(result)
    db.flush()
    for selected in session.symptoms:
        for guidance in selected.symptom.guidance:
            if guidance.guidance_original is not None:
                db.add(
                    TriageResultGuidance(
                        result_id=result.id,
                        symptom_id=selected.symptom_id,
                        severity=guidance.severity,
                        guidance_original=guidance.guidance_original,
                        source_guidance_id=guidance.id,
                    )
                )
    db.commit()
    return _session_response(_session_or_404(db, session_id, user))


@router.get("/sessions/{session_id}/result", response_model=ResultResponse)
def get_triage_result(
    session_id: int,
    user: User = Depends(require_roles(UserRole.customer)),
    db: Session = Depends(get_db),
) -> ResultResponse:
    session = _session_or_404(db, session_id, user)
    if session.result is None:
        raise HTTPException(status_code=404, detail="نتیجه تریاژ هنوز ایجاد نشده است")
    return _result_response(session.result, session)
