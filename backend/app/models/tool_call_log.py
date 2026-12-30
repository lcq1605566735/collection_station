from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class ToolCallLog(Base):
    """@doc REQ-036：工具接口调用日志，每次调用一条，只保留最近 2000 条。"""

    __tablename__ = "tool_call_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    # xhs_custom（第三方小红书网关）/ tikhub
    source: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    # search / detail / probe / collect
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    # 接口路径，不含域名与查询串
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    # 请求摘要，不含凭据与 xsec_token
    request: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    upstream_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 本系统日志信息：成功为结果摘要，失败为映射后的原因
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 上游具体报错：响应体片段或网络异常文本
    upstream_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
