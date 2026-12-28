from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON, Boolean, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer,
    Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    # 出参字段为 type；type 在 MySQL 中为保留字，列名沿用蓝图 content_type
    content_type: Mapped[str] = mapped_column(String(16), nullable=False)
    cover: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    author: Mapped[str | None] = mapped_column(String(256), nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # @doc ADR-001：本轮不建批次表，batch 保留字符串
    batch: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    stats_likes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_comments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )
    starred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    # @doc REQ-013 R25：审核入库的来源留痕，一条素材只来自一个审核项
    review_item_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    source_batch_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    source_preset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_model_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ai_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ingest_actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ingest_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    media: Mapped["MaterialMedia | None"] = relationship(cascade="all, delete-orphan")
    video: Mapped["MaterialVideo | None"] = relationship(cascade="all, delete-orphan")
    breakdown: Mapped["MaterialBreakdown | None"] = relationship(cascade="all, delete-orphan")
    summary: Mapped["MaterialSummary | None"] = relationship(cascade="all, delete-orphan")
    template: Mapped["MaterialTemplate | None"] = relationship(cascade="all, delete-orphan")
    task: Mapped["MaterialBreakdownTask | None"] = relationship(cascade="all, delete-orphan")


class MaterialBreakdownTask(Base):
    """异步拆解任务：running 为拆解中，failed 保留失败原因待重试；成功后删除。"""

    __tablename__ = "material_breakdown_tasks"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class _GenerationSnapshot:
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True)
    model_id: Mapped[int] = mapped_column(Integer)
    model_name: Mapped[str] = mapped_column(String(128))
    system_prompt: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MaterialBreakdown(_GenerationSnapshot, Base):
    __tablename__ = "material_breakdowns"

    fields: Mapped[dict] = mapped_column(JSON)
    clips: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


    timing: Mapped["BreakdownTiming | None"] = relationship(cascade="all, delete-orphan")


class BreakdownTiming(Base):
    __tablename__ = "breakdown_timings"

    material_id: Mapped[int] = mapped_column(ForeignKey("material_breakdowns.material_id", ondelete="CASCADE"), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    completed_at: Mapped[datetime] = mapped_column(DateTime)


class MaterialSummary(_GenerationSnapshot, Base):
    __tablename__ = "material_summaries"

    text: Mapped[str] = mapped_column(Text)


class MaterialTemplate(Base):
    __tablename__ = "material_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id", ondelete="CASCADE"), unique=True)
    name: Mapped[str] = mapped_column(String(32))
    formula: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    uses: Mapped[int] = mapped_column(Integer, default=0)


class MaterialVideo(Base):
    __tablename__ = "material_videos"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True)
    video_url: Mapped[str | None] = mapped_column(Text)


class MaterialMedia(Base):
    __tablename__ = "material_media"

    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True)
    viral_note_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    source_url: Mapped[str] = mapped_column(Text)
    collects: Mapped[int] = mapped_column(Integer, default=0)
    cover_source: Mapped[str | None] = mapped_column(Text)
    # 正文图按原顺序保留来源与下载地址，封面不占用正文图序号。
    images: Mapped[list[dict]] = mapped_column(JSON, default=list)


class MaterialComment(Base):
    __tablename__ = "material_comments"
    __table_args__ = (
        UniqueConstraint("material_id", "external_id"),
        UniqueConstraint("material_id", "id"),
        # 复合外键确保回复和父评论属于同一素材。
        ForeignKeyConstraint(
            ["material_id", "parent_id"],
            ["material_comments.material_id", "material_comments.id"],
        ),
        Index("ix_material_comments_thread", "material_id", "parent_id", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materials.id"))
    parent_id: Mapped[int | None] = mapped_column(Integer)
    external_id: Mapped[str | None] = mapped_column(String(128))
    author: Mapped[str | None] = mapped_column(String(256))
    content: Mapped[str] = mapped_column(Text)
    likes: Mapped[int | None] = mapped_column(Integer)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
