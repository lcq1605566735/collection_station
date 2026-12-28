from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    # @doc ADR-001：库内只存前缀与 hash，明文只在创建与轮换时返回
    key_prefix: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    owner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    # 次/分钟；出参 rateLimit 的展示串（60/分钟）由 api_keys 路由拼接
    rate_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    scope: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quota_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quota_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    last_used: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
