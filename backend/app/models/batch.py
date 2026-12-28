from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow



class CollectBatch(Base):
    __tablename__ = "collect_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    # @doc REQ-008 R8：采集内容类型取自工具，不接受客户端传入
    content_type: Mapped[str] = mapped_column(String(16), nullable=False)
    tool_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="api")
    # @doc REQ-013 R7/R13：running / paused / done / partial_done / failed，建好即后台执行
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conds: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    # @doc REQ-013 R1/R6/R11/R15：预设来源、预设后置筛选、初筛模型与提示词版本、执行时间与失败原因
    preset_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    filters: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    prompt_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ai_model_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)
