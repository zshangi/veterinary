"""add triage content and session foundation

Revision ID: 0010_triage_foundation
Revises: 0009_chat_media_type_aliases
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0010_triage_foundation"
down_revision = "0009_chat_media_type_aliases"
branch_labels = None
depends_on = None


def _enum(name: str, *values: str):
    return postgresql.ENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    enums = [
        _enum("triage_content_version_status", "draft", "pending_review", "approved", "archived"),
        _enum("triage_severity", "green", "yellow", "red"),
        _enum("triage_guidance_availability", "provided", "intentionally_not_applicable", "missing_review"),
        _enum("triage_question_answer_type", "boolean", "single_choice", "multi_choice", "number", "text"),
        _enum("triage_question_scope", "global", "conditional"),
        _enum("triage_session_status", "draft", "in_progress", "completed", "abandoned"),
        _enum("triage_decision_status", "pending_rules", "calculated", "unavailable"),
        _enum("triage_action_type", "online_consultation", "physical_examination", "emergency_referral", "home_guidance"),
        _enum("triage_result_severity", "green", "yellow", "red"),
        _enum("triage_result_guidance_severity", "green", "yellow", "red"),
    ]
    for enum_type in enums:
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "triage_content_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.String(length=120), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("source_checksum", sa.String(length=64), nullable=False),
        sa.Column("status", enums[0], nullable=False, server_default="draft"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_triage_content_versions_version", "triage_content_versions", ["version"], unique=True)
    op.create_index("ix_triage_content_versions_source_checksum", "triage_content_versions", ["source_checksum"], unique=True)

    op.create_table(
        "triage_symptoms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_version_id", sa.Integer(), sa.ForeignKey("triage_content_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title_original", sa.Text(), nullable=False),
        sa.Column("title_search_normalized", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.Column("species_scope", sa.String(length=120), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("source_sheet", sa.String(length=255), nullable=False),
        sa.Column("source_row", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("content_version_id", "source_sheet", "source_row", name="uq_triage_symptoms_source"),
    )
    op.create_index("ix_triage_symptoms_content_version_id", "triage_symptoms", ["content_version_id"])

    op.create_table(
        "triage_guidance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symptom_id", sa.Integer(), sa.ForeignKey("triage_symptoms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", enums[1], nullable=False),
        sa.Column("guidance_original", sa.Text(), nullable=True),
        sa.Column("availability_status", enums[2], nullable=False),
        sa.Column("source_cell", sa.String(length=20), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("symptom_id", "severity", name="uq_triage_guidance_symptom_severity"),
    )
    op.create_index("ix_triage_guidance_symptom_id", "triage_guidance", ["symptom_id"])

    op.create_table(
        "triage_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("question_key", sa.String(length=120), nullable=False),
        sa.Column("question_text_original", sa.Text(), nullable=False),
        sa.Column("answer_type", enums[3], nullable=False),
        sa.Column("required", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("scope", enums[4], server_default="global", nullable=False),
    )
    op.create_index("ix_triage_questions_question_key", "triage_questions", ["question_key"], unique=True)

    op.create_table(
        "triage_question_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("triage_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("option_key", sa.String(length=120), nullable=False),
        sa.Column("label_original", sa.Text(), nullable=False),
        sa.Column("value", sa.String(length=120), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.UniqueConstraint("question_id", "option_key", name="uq_triage_question_options_key"),
    )
    op.create_index("ix_triage_question_options_question_id", "triage_question_options", ["question_id"])

    op.create_table(
        "triage_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pet_id", sa.Integer(), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content_version_id", sa.Integer(), sa.ForeignKey("triage_content_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", enums[5], server_default="draft", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("additional_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    for column in ("user_id", "pet_id", "content_version_id", "status"):
        op.create_index(f"ix_triage_sessions_{column}", "triage_sessions", [column])

    op.create_table(
        "triage_session_symptoms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symptom_id", sa.Integer(), sa.ForeignKey("triage_symptoms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("selection_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("session_id", "symptom_id", name="uq_triage_session_symptoms"),
    )
    op.create_index("ix_triage_session_symptoms_session_id", "triage_session_symptoms", ["session_id"])
    op.create_index("ix_triage_session_symptoms_symptom_id", "triage_session_symptoms", ["symptom_id"])

    op.create_table(
        "triage_answers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("triage_questions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("selected_option_id", sa.Integer(), sa.ForeignKey("triage_question_options.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("boolean_value", sa.Boolean(), nullable=True),
        sa.Column("numeric_value", sa.Float(), nullable=True),
        sa.Column("text_value", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("session_id", "question_id", name="uq_triage_answers_session_question"),
        sa.CheckConstraint("(CASE WHEN selected_option_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN boolean_value IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN numeric_value IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN text_value IS NOT NULL THEN 1 ELSE 0 END) <= 1", name="ck_triage_answer_one_value"),
    )
    for column in ("session_id", "question_id"):
        op.create_index(f"ix_triage_answers_{column}", "triage_answers", [column])

    op.create_table(
        "triage_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("triage_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("overall_severity", enums[8], nullable=True),
        sa.Column("calculation_rule_version", sa.String(length=120), nullable=True),
        sa.Column("decision_status", enums[6], server_default="pending_rules", nullable=False),
        sa.Column("action_type", enums[7], nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_triage_results_session_id", "triage_results", ["session_id"], unique=True)

    op.create_table(
        "triage_result_guidance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("result_id", sa.Integer(), sa.ForeignKey("triage_results.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symptom_id", sa.Integer(), sa.ForeignKey("triage_symptoms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("severity", enums[9], nullable=False),
        sa.Column("guidance_original", sa.Text(), nullable=False),
        sa.Column("source_guidance_id", sa.Integer(), sa.ForeignKey("triage_guidance.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("result_id", "symptom_id", "severity", name="uq_triage_result_guidance"),
    )
    for column in ("result_id", "symptom_id"):
        op.create_index(f"ix_triage_result_guidance_{column}", "triage_result_guidance", [column])


def downgrade() -> None:
    for index, table in (
        ("ix_triage_result_guidance_symptom_id", "triage_result_guidance"),
        ("ix_triage_result_guidance_result_id", "triage_result_guidance"),
    ):
        op.drop_index(index, table_name=table)
    op.drop_table("triage_result_guidance")
    op.drop_index("ix_triage_results_session_id", table_name="triage_results")
    op.drop_table("triage_results")
    for index, table in (("ix_triage_answers_question_id", "triage_answers"), ("ix_triage_answers_session_id", "triage_answers")):
        op.drop_index(index, table_name=table)
    op.drop_table("triage_answers")
    for index, table in (("ix_triage_session_symptoms_symptom_id", "triage_session_symptoms"), ("ix_triage_session_symptoms_session_id", "triage_session_symptoms")):
        op.drop_index(index, table_name=table)
    op.drop_table("triage_session_symptoms")
    for column in ("status", "content_version_id", "pet_id", "user_id"):
        op.drop_index(f"ix_triage_sessions_{column}", table_name="triage_sessions")
    op.drop_table("triage_sessions")
    op.drop_index("ix_triage_question_options_question_id", table_name="triage_question_options")
    op.drop_table("triage_question_options")
    op.drop_index("ix_triage_questions_question_key", table_name="triage_questions")
    op.drop_table("triage_questions")
    op.drop_index("ix_triage_guidance_symptom_id", table_name="triage_guidance")
    op.drop_table("triage_guidance")
    op.drop_index("ix_triage_symptoms_content_version_id", table_name="triage_symptoms")
    op.drop_table("triage_symptoms")
    op.drop_index("ix_triage_content_versions_source_checksum", table_name="triage_content_versions")
    op.drop_index("ix_triage_content_versions_version", table_name="triage_content_versions")
    op.drop_table("triage_content_versions")
    for name in (
        "triage_result_guidance_severity", "triage_result_severity", "triage_action_type", "triage_decision_status",
        "triage_session_status", "triage_question_scope", "triage_question_answer_type", "triage_guidance_availability",
        "triage_severity", "triage_content_version_status",
    ):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
