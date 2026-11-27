"""ORM 模型：认证与核心业务表（对齐现有 SQLite schema）。"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )

    applicant: Mapped[Applicant | None] = relationship(back_populates="user", uselist=False)


class Applicant(Base):
    __tablename__ = "applicants"

    applicant_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(50), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    resume_url: Mapped[str | None] = mapped_column(String(255))
    gender: Mapped[str | None] = mapped_column(String(20))
    birthdate: Mapped[date | None] = mapped_column(Date)
    education_level: Mapped[str | None] = mapped_column(String(20))
    work_years: Mapped[int | None] = mapped_column(Integer, default=0)
    expected_position: Mapped[str | None] = mapped_column(String(50))
    expected_salary: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )

    user: Mapped[User] = relationship(back_populates="applicant")


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"

    voice_profile_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, unique=True)
    storage_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False, default="application/octet-stream")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )


class LlmConfig(Base):
    __tablename__ = "llm_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    base_url: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    copilot_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    think_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    api_key_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class KnowledgeItem(Base):
    __tablename__ = "knowledge_items"
    __table_args__ = (UniqueConstraint("user_id", "content_hash", name="uq_knowledge_user_hash"),)

    item_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    role_tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    tech_tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    difficulty: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    core_conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_points: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    standard_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_ups: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    pitfalls: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source: Mapped[str | None] = mapped_column(String(240), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class Resume(Base):
    __tablename__ = "resumes"

    resume_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.applicant_id"), nullable=False, index=True)
    file_url: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    upload_date: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now)
    parsed_data: Mapped[dict | None] = mapped_column(JSON)


class PreparationPack(Base):
    __tablename__ = "preparation_packs"

    pack_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("interview_plans.plan_id"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    intro_30: Mapped[str | None] = mapped_column(Text, nullable=True)
    intro_60: Mapped[str | None] = mapped_column(Text, nullable=True)
    intro_90: Mapped[str | None] = mapped_column(Text, nullable=True)
    highlights: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    project_followups: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    risk_points: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    frequent_questions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    star_stories: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    review_topics: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source_evidence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class InterviewPlan(Base):
    __tablename__ = "interview_plans"

    plan_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    resume_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(120), nullable=False)
    position_name: Mapped[str] = mapped_column(String(120), nullable=False)
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    extra_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    level: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tech_tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active", index=True)
    preparation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CopilotSession(Base):
    __tablename__ = "copilot_sessions"

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("interview_plans.plan_id"), nullable=False, index=True)
    resume_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preparation_pack_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created", index=True)
    last_client_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=-1)
    current_turn_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    turns: Mapped[list["CopilotTurn"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="CopilotTurn.turn_number",
    )


class CopilotTurn(Base):
    __tablename__ = "copilot_turns"
    __table_args__ = (UniqueConstraint("session_id", "turn_number", name="uq_copilot_session_turn"),)

    turn_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("copilot_sessions.session_id"), nullable=False, index=True)
    turn_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="recording")
    partial_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    speaker: Mapped[str | None] = mapped_column(String(32), nullable=True)
    answer_points: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    reference_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up: Mapped[str | None] = mapped_column(Text, nullable=True)
    knowledge_item_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    session: Mapped[CopilotSession] = relationship(back_populates="turns")
