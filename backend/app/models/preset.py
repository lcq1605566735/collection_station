from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class CollectPreset(Base):
    """@doc REQ-013 R2-R6：条件预设；filter 在 MySQL 里用 filters 列存，出参字段仍为 filter。"""

    __tablename__ = "collect_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="filter")
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#3b82f6")
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="article")
    channels: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # desc 是 MySQL 保留字，列名用 description，出参字段仍为 desc
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    filters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    author: Mapped[str] = mapped_column(String(64), nullable=False)
    runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, index=True
    )
