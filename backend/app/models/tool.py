from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class Tool(Base):
    __tablename__ = "tools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    vendor: Mapped[str | None] = mapped_column(String(128), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="api")
    platform: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    # @doc REQ-008 R2/R3：工具绑定渠道与采集内容类型，内容类型取值 article / comment
    content_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    # 成功率按整数百分比落库（0-100）；calls 保留原型展示串，如 128.4k
    success: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    calls: Mapped[str] = mapped_column(String(32), nullable=False, default="0")
    last_run: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # @doc ADR-001：config 存 baseUrl、端点、限流、并发、代理
    config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
