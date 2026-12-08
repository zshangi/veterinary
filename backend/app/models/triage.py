from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TriageContentVersionStatus(str, enum.Enum):
    draft = "draft"
    pending_review = "pending_review"
    approved = "approved"
    archived = "archived"


class TriageSeverity(str, enum.Enum):
    green = "green"
    yellow = "yellow"
    red = "red"


class TriageGuidanceAvailability(str, enum.Enum):
    provided = "provided"
    intentionally_not_applicable = "intentionally_not_applicable"
    missing_review = "missing_review"


class TriageQuestionAnswerType(str, enum.Enum):
    boolean = "boolean"
    single_choice = "single_choice"
    multi_choice = "multi_choice"
    number = "number"
    text = "text"


class TriageQuestionScope(str, enum.Enum):
    global_scope = "global"
    conditional = "conditional"


class TriageSessionStatus(str, enum.Enum):
    draft = "draft"
    in_progress = "in_progress"
    completed = "completed"
    abandoned = "abandoned"


class TriageDecisionStatus(str, enum.Enum):
    pending_rules = "pending_rules"
    calculated = "calculated"
    unavailable = "unavailable"


class TriageActionType(str, enum.Enum):
    online_consultation = "online_consultation"
    physical_examination = "physical_examination"
    emergency_referral = "emergency_referral"
    home_guidance = "home_guidance"


class TriageContentVersion(Base):
    __tablename__ = "triage_content_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    source_filename: Mapped[str] = mapped_column(String(255))
    source_checksum: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[TriageContentVersionStatus] = mapped_column(Enum(TriageContentVersionStatus, name="triage_content_version_status"), default=TriageContentVersionStatus.draft, server_default="draft")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    symptoms: Mapped[list[TriageSymptom]] = relationship(back_populates="content_version", cascade="all, delete-orphan")


class TriageSymptom(Base):
    __tablename__ = "triage_symptoms"
    __table_args__ = (UniqueConstraint("content_version_id", "source_sheet", "source_row", name="uq_triage_symptoms_source"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    content_version_id: Mapped[int] = mapped_column(ForeignKey("triage_content_versions.id", ondelete="CASCADE"), index=True)
    title_original: Mapped[str] = mapped_column(Text)
    title_search_normalized: Mapped[str] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    species_scope: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    source_sheet: Mapped[str] = mapped_column(String(255))
    source_row: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    content_version: Mapped[TriageContentVersion] = relationship(back_populates="symptoms")
    guidance: Mapped[list[TriageGuidance]] = relationship(back_populates="symptom", cascade="all, delete-orphan", order_by="TriageGuidance.display_order")


class TriageGuidance(Base):
    __tablename__ = "triage_guidance"
    __table_args__ = (UniqueConstraint("symptom_id", "severity", name="uq_triage_guidance_symptom_severity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    symptom_id: Mapped[int] = mapped_column(ForeignKey("triage_symptoms.id", ondelete="CASCADE"), index=True)
    severity: Mapped[TriageSeverity] = mapped_column(Enum(TriageSeverity, name="triage_severity"))
    guidance_original: Mapped[str | None] = mapped_column(Text, nullable=True)
    availability_status: Mapped[TriageGuidanceAvailability] = mapped_column(Enum(TriageGuidanceAvailability, name="triage_guidance_availability"))
    source_cell: Mapped[str] = mapped_column(String(20))
    display_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    symptom: Mapped[TriageSymptom] = relationship(back_populates="guidance")


class TriageQuestion(Base):
    __tablename__ = "triage_questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    question_text_original: Mapped[str] = mapped_column(Text)
    answer_type: Mapped[TriageQuestionAnswerType] = mapped_column(Enum(TriageQuestionAnswerType, name="triage_question_answer_type"))
    required: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    display_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    scope: Mapped[TriageQuestionScope] = mapped_column(
    Enum(
        TriageQuestionScope,
        name="triage_question_scope",
        values_callable=lambda enum_cls: [item.value for item in enum_cls],
    ),
    default=TriageQuestionScope.global_scope,
    server_default="global",
)    
    options: Mapped[list[TriageQuestionOption]] = relationship(back_populates="question", cascade="all, delete-orphan", order_by="TriageQuestionOption.display_order")


class TriageQuestionOption(Base):
    __tablename__ = "triage_question_options"
    __table_args__ = (UniqueConstraint("question_id", "option_key", name="uq_triage_question_options_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("triage_questions.id", ondelete="CASCADE"), index=True)
    option_key: Mapped[str] = mapped_column(String(120))
    label_original: Mapped[str] = mapped_column(Text)
    value: Mapped[str] = mapped_column(String(120))
    display_order: Mapped[int] = mapped_column(Integer)
    question: Mapped[TriageQuestion] = relationship(back_populates="options")


class TriageSession(Base):
    __tablename__ = "triage_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id", ondelete="CASCADE"), index=True)
    content_version_id: Mapped[int] = mapped_column(ForeignKey("triage_content_versions.id", ondelete="RESTRICT"), index=True)
    status: Mapped[TriageSessionStatus] = mapped_column(Enum(TriageSessionStatus, name="triage_session_status"), default=TriageSessionStatus.draft, server_default="draft", index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    additional_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    symptoms: Mapped[list[TriageSessionSymptom]] = relationship(back_populates="session", cascade="all, delete-orphan", order_by="TriageSessionSymptom.selection_order")
    answers: Mapped[list[TriageAnswer]] = relationship(back_populates="session", cascade="all, delete-orphan")
    result: Mapped[TriageResult | None] = relationship(back_populates="session", cascade="all, delete-orphan", uselist=False)


class TriageSessionSymptom(Base):
    __tablename__ = "triage_session_symptoms"
    __table_args__ = (UniqueConstraint("session_id", "symptom_id", name="uq_triage_session_symptoms"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("triage_sessions.id", ondelete="CASCADE"), index=True)
    symptom_id: Mapped[int] = mapped_column(ForeignKey("triage_symptoms.id", ondelete="RESTRICT"), index=True)
    selection_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    session: Mapped[TriageSession] = relationship(back_populates="symptoms")
    symptom: Mapped[TriageSymptom] = relationship()


class TriageAnswer(Base):
    __tablename__ = "triage_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_triage_answers_session_question"),
        CheckConstraint("(CASE WHEN selected_option_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN boolean_value IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN numeric_value IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN text_value IS NOT NULL THEN 1 ELSE 0 END) <= 1", name="ck_triage_answer_one_value"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("triage_sessions.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("triage_questions.id", ondelete="RESTRICT"), index=True)
    selected_option_id: Mapped[int | None] = mapped_column(ForeignKey("triage_question_options.id", ondelete="RESTRICT"), nullable=True)
    boolean_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    numeric_value: Mapped[float | None] = mapped_column(nullable=True)
    text_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    session: Mapped[TriageSession] = relationship(back_populates="answers")
    question: Mapped[TriageQuestion] = relationship()
    selected_option: Mapped[TriageQuestionOption | None] = relationship()


class TriageResult(Base):
    __tablename__ = "triage_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("triage_sessions.id", ondelete="CASCADE"), unique=True, index=True)
    overall_severity: Mapped[TriageSeverity | None] = mapped_column(Enum(TriageSeverity, name="triage_result_severity"), nullable=True)
    calculation_rule_version: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_status: Mapped[TriageDecisionStatus] = mapped_column(Enum(TriageDecisionStatus, name="triage_decision_status"), default=TriageDecisionStatus.pending_rules, server_default="pending_rules")
    action_type: Mapped[TriageActionType | None] = mapped_column(Enum(TriageActionType, name="triage_action_type"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    session: Mapped[TriageSession] = relationship(back_populates="result")
    guidance: Mapped[list[TriageResultGuidance]] = relationship(back_populates="result", cascade="all, delete-orphan")


class TriageResultGuidance(Base):
    __tablename__ = "triage_result_guidance"
    __table_args__ = (UniqueConstraint("result_id", "symptom_id", "severity", name="uq_triage_result_guidance"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("triage_results.id", ondelete="CASCADE"), index=True)
    symptom_id: Mapped[int] = mapped_column(ForeignKey("triage_symptoms.id", ondelete="RESTRICT"), index=True)
    severity: Mapped[TriageSeverity] = mapped_column(Enum(TriageSeverity, name="triage_result_guidance_severity"))
    guidance_original: Mapped[str] = mapped_column(Text)
    source_guidance_id: Mapped[int | None] = mapped_column(ForeignKey("triage_guidance.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    result: Mapped[TriageResult] = relationship(back_populates="guidance")
