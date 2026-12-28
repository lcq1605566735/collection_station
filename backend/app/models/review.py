from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    DateTime,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class ReviewItem(Base):
    """@doc REQ-013 R10/R18/R21-R25：采集结果审核项；AI 快照不可变，人工侧单独留痕。"""

    __tablename__ = "review_items"
    __table_args__ = (UniqueConstraint("platform", "url_hash", name="uq_review_platform_url"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    preset_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    content_type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    author: Mapped[str | None] = mapped_column(String(256), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    # @doc REQ-013 R10：去重按 sha1(platform + url)，url 超长也能稳定命中
    url_hash: Mapped[str] = mapped_column(String(40), nullable=False)
    stats_likes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_comments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_views: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats_upvotes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    publish_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    ai_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    ai_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    ai_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_suggested_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    ai_model_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_model_snap: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # @doc REQ-013 R24：人工覆盖 AI 结论时记录原因与时间
    ai_override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_override_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    human_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", index=True
    )
    human_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    human_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    human_actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    human_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    human_ai_override: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    final_status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    dedup_hit_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dedup_hit_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
