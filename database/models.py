"""SQLAlchemy 2.x persistence models.

Implements the normalized schema for jobs, resumes, and candidate_analyses,
enforcing strict privacy constraints (no resume text or bytes stored) and JSON arrays.
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.enums import DBAnalysisStatus, DBExtractionStatus, JobStatus


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class JobModel(Base):
    """Job record representing a specific Job Description evaluation batch."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=JobStatus.CREATED.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    # Relationships
    resumes: Mapped[List["ResumeModel"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    analyses: Mapped[List["CandidateAnalysisModel"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ResumeModel(Base):
    """Resume record holding upload metadata, processing status, and safe error details.

    PRIVACY ENFORCEMENT: Never stores file bytes, raw PDFs, or extracted text.
    """

    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=DBExtractionStatus.NOT_STARTED.value,
    )
    analysis_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=DBAnalysisStatus.NOT_STARTED.value,
    )
    error_stage: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    # Relationships
    job: Mapped["JobModel"] = relationship(back_populates="resumes")
    analysis: Mapped[Optional["CandidateAnalysisModel"]] = relationship(
        back_populates="resume",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class CandidateAnalysisModel(Base):
    """Persisted structured analysis result produced by the AI layer.

    Created ONLY for successful analyses. Failed analyses record errors on ResumeModel.
    """

    __tablename__ = "candidate_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    skill_match_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    llm_skill_match_percentage: Mapped[int] = mapped_column(Integer, nullable=False)
    fit_category: Mapped[str] = mapped_column(String(50), nullable=False)
    justification: Mapped[str] = mapped_column(Text, nullable=False)

    # Structured list fields stored as native JSON arrays in SQLite
    required_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    matching_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    missing_skills: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    strengths: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    improvement_areas: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    technical_questions: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    behavioural_questions: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    warnings: Mapped[List[str]] = mapped_column(JSON, nullable=False)

    # Provenance and Model Metadata
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    # Relationships
    job: Mapped["JobModel"] = relationship(back_populates="analyses")
    resume: Mapped["ResumeModel"] = relationship(back_populates="analysis")
