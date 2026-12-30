"""@doc REQ-036：工具接口调用日志。独立会话写入，写失败只打服务日志，不影响采集、探测与测试连接。"""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import delete, func, select

from app.core.db import SessionLocal
from app.models.tool_call_log import ToolCallLog

# @doc REQ-036 R6：只保留最近 2000 条，写入时自动清理更早记录
KEEP = 2000
MAX_TEXT = 500
MAX_TARGET = 255
MAX_CODE = 64

logger = logging.getLogger(__name__)


def compact(value: Any) -> str:
    """请求摘要用紧凑 JSON，序列化失败时退化为字符串。"""
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)


def _clip(value: Any, limit: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    text = value if isinstance(value, str) else compact(value)
    text = text.strip()
    return text[:limit] if text else None


def record(
    *,
    source: str,
    action: str,
    target: str,
    request: Any = None,
    ok: bool = False,
    http_status: int | None = None,
    upstream_code: Any = None,
    message: Any = None,
    upstream_error: Any = None,
    duration_ms: int | None = None,
) -> None:
    """@doc REQ-036 R3/R7：成功记结果摘要，失败同时记本系统原因与上游报错；凭据与 token 由调用方不入参。"""
    try:
        with SessionLocal() as session:
            session.add(
                ToolCallLog(
                    source=source,
                    action=action,
                    target=str(target)[:MAX_TARGET],
                    request=_clip(request),
                    ok=bool(ok),
                    http_status=http_status,
                    upstream_code=_clip(upstream_code, MAX_CODE),
                    message=_clip(message),
                    upstream_error=_clip(upstream_error),
                    duration_ms=duration_ms,
                )
            )
            session.flush()
            total = session.scalar(select(func.count()).select_from(ToolCallLog)) or 0
            if total > KEEP:
                cutoff = session.scalar(
                    select(ToolCallLog.id)
                    .order_by(ToolCallLog.id.desc())
                    .offset(KEEP - 1)
                    .limit(1)
                )
                if cutoff is not None:
                    session.execute(delete(ToolCallLog).where(ToolCallLog.id < cutoff))
            session.commit()
    except Exception:  # noqa: BLE001
        logger.warning("写工具调用日志失败：%s %s", source, action, exc_info=True)
