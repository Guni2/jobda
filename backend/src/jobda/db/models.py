from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from jobda.db.base import Base


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    base_domain: Mapped[str] = mapped_column(Text, unique=True)
    asset_domains: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default=text("'{}'"))
    list_url: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    fetch_mode: Mapped[str] = mapped_column(Text, default="crawl", server_default="crawl")
    disabled_reason: Mapped[str | None] = mapped_column(Text)
    request_delay_sec: Mapped[float] = mapped_column(Float, default=3.0, server_default="3.0")
    max_requests_per_run: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    cache_ttl_hours: Mapped[int] = mapped_column(Integer, default=24, server_default="24")
    robots_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    robots_allowed: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CrawlPattern(Base):
    __tablename__ = "crawl_patterns"
    __table_args__ = (
        UniqueConstraint("site_id", "page_type", "version"),
        Index(
            "uq_crawl_patterns_active",
            "site_id",
            "page_type",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    page_type: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    fields: Mapped[dict[str, str]] = mapped_column(JSONB)
    sample_url: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_test: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    trigger: Mapped[str] = mapped_column(Text, default="manual")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, default="running")


class PipelineStepRun(Base):
    __tablename__ = "pipeline_step_runs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id"))
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id"))
    step: Mapped[str] = mapped_column(Text)
    in_count: Mapped[int] = mapped_column(Integer, default=0)
    out_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float | None] = mapped_column(Float)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class RawPosting(Base):
    __tablename__ = "raw_postings"
    __table_args__ = (UniqueConstraint("site_id", "source_id"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    source_id: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    api_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    html_path: Mapped[str | None] = mapped_column(Text)
    frame_html_path: Mapped[str | None] = mapped_column(Text)
    image_paths: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    raw_hash: Mapped[str] = mapped_column(Text)
    crawl_status: Mapped[str] = mapped_column(Text, default="ok")
    status: Mapped[str] = mapped_column(Text, default="fetched")
    duplicate_of: Mapped[int | None] = mapped_column(ForeignKey("raw_postings.id"))
    pattern_version: Mapped[int] = mapped_column(Integer, default=1)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("pipeline_runs.id"))
    error: Mapped[str | None] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ParsedPosting(Base):
    __tablename__ = "parsed_postings"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    raw_id: Mapped[int] = mapped_column(ForeignKey("raw_postings.id"), unique=True)
    fields: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'"))
    missing_fields: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    text_from_ocr: Mapped[str] = mapped_column(Text, default="")
    ocr_engine: Mapped[str] = mapped_column(Text, default="fake")
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    norm_text_hash: Mapped[str] = mapped_column(Text, default="")
    parsed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_location", "location_sido", "location_sigungu"),
        Index("ix_jobs_career", "career_type", "career_min"),
        Index("ix_jobs_deadline", "deadline"),
        Index("ix_jobs_skills", "required_skills", postgresql_using="gin"),
        Index("ix_jobs_content_hash", "content_hash"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    raw_id: Mapped[int] = mapped_column(ForeignKey("raw_postings.id"), unique=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    company: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    body_status: Mapped[str] = mapped_column(Text, default="text", server_default="text")
    job_category: Mapped[str | None] = mapped_column(Text)
    location_sido: Mapped[str | None] = mapped_column(Text)
    location_sigungu: Mapped[str | None] = mapped_column(Text)
    career_type: Mapped[str | None] = mapped_column(Text)
    career_min: Mapped[int | None] = mapped_column(Integer)
    career_max: Mapped[int | None] = mapped_column(Integer)
    education: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[str | None] = mapped_column(Text)
    salary_text: Mapped[str | None] = mapped_column(Text)
    required_skills: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    preferred_skills: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    responsibilities: Mapped[str | None] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(Text)
    preferences: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[date | None] = mapped_column(Date)
    source_url: Mapped[str] = mapped_column(Text)
    refine_model: Mapped[str] = mapped_column(Text, default="fake")
    refine_prompt_version: Mapped[str] = mapped_column(Text, default="v1")
    content_hash: Mapped[str] = mapped_column(Text, default="")
    refined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JobChunk(Base):
    __tablename__ = "job_chunks"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    chunk_type: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(1024))
    embed_model: Mapped[str] = mapped_column(Text)


class FaqItem(Base):
    __tablename__ = "faq_items"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    embedding: Mapped[list[float]] = mapped_column(Vector(1024))


class ChatLog(Base):
    __tablename__ = "chat_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text)
    user_message: Mapped[str] = mapped_column(Text)
    route: Mapped[str] = mapped_column(Text)
    route_confidence: Mapped[float] = mapped_column(Float)
    router_name: Mapped[str] = mapped_column(Text)
    router_meta: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    slots: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    retrieved_job_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), default=list)
    answer_job_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), default=list)
    answer: Mapped[str] = mapped_column(Text)
    latency_ms: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(Text)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"))
    chat_log_id: Mapped[int | None] = mapped_column(ForeignKey("chat_logs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
