"""@doc REQ-036：工具接口调用日志的写入、保留与查询接口。"""

import httpx
import pytest
from sqlalchemy import func, select

from app.core import call_log, collector, tikhub, xhs_custom
from app.core.db import SessionLocal
from app.models.tool_call_log import ToolCallLog


class _Response:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


def _rows(db):
    db.expire_all()
    return list(db.scalars(select(ToolCallLog).order_by(ToolCallLog.id)).all())


def test_gateway_failure_logs_reason_and_upstream_error(db, monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "test-key")
    monkeypatch.setattr(
        xhs_custom.httpx,
        "request",
        lambda *args, **kwargs: _Response(401, {"success": False, "code": "unauthorized"}),
    )
    with pytest.raises(xhs_custom.CustomError):
        xhs_custom._request(
            "POST", xhs_custom.DEFAULT_BASE_URL, xhs_custom.SEARCH_PATH,
            action="search", request={"keyword": "露营", "page": 1}, json={},
        )
    row, = _rows(db)
    assert row.source == "xhs_custom"
    assert row.action == "search"
    assert row.target == xhs_custom.SEARCH_PATH
    assert row.ok is False
    assert row.http_status == 401
    assert row.upstream_code == "unauthorized"
    # @doc REQ-036 R3：本系统原因与上游报错都要有
    assert "XHS_API_KEY" in row.message
    assert "unauthorized" in row.upstream_error
    assert row.duration_ms is not None
    # @doc REQ-036 R5：凭据不入库
    assert "test-key" not in (row.request or "") + (row.message or "") + (row.upstream_error or "")


def test_gateway_success_logs_result_summary(db, monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "test-key")
    monkeypatch.setattr(
        xhs_custom.httpx,
        "request",
        lambda *args, **kwargs: _Response(
            200, {"success": True, "has_more": True, "notes": [{"note_id": "a"}, {"note_id": "b"}]}
        ),
    )
    payload = xhs_custom._request(
        "POST", xhs_custom.DEFAULT_BASE_URL, xhs_custom.SEARCH_PATH,
        action="search", request={"keyword": "露营", "page": 2}, json={},
    )
    assert payload["success"] is True
    row, = _rows(db)
    assert row.ok is True
    assert row.http_status == 200
    assert row.upstream_error is None
    assert "2 条" in row.message and "has_more=是" in row.message
    assert "露营" in row.request and '"page": 2' in row.request


def test_detail_log_keeps_note_id_without_token(db, monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "test-key")
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(
        xhs_custom.httpx,
        "request",
        lambda *args, **kwargs: _Response(200, {"success": True, "note": {"note_id": "a", "type": "video"}}),
    )
    link = "https://www.xiaohongshu.com/explore/abc123?xsec_token=tok-secret&xsec_source=pc_search"
    note = xhs_custom._detail(xhs_custom.DEFAULT_BASE_URL, link)
    assert note["note_id"] == "a"
    row, = _rows(db)
    assert row.action == "detail"
    assert row.request == "abc123"
    assert "tok-secret" not in (row.request or "") + (row.message or "") + (row.upstream_error or "")
    assert "video" in row.message


def test_gateway_network_error_logs_exception_text(db, monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "test-key")

    def refuse(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(xhs_custom.httpx, "request", refuse)
    with pytest.raises(xhs_custom.CustomError):
        xhs_custom._request(
            "GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH, action="probe"
        )
    row, = _rows(db)
    assert row.ok is False
    assert row.http_status is None
    assert "不可达" in row.message
    assert "ConnectError" in row.upstream_error


def test_tikhub_probe_logs_upstream_error(db, monkeypatch):
    monkeypatch.setattr(
        tikhub.httpx,
        "request",
        lambda *args, **kwargs: _Response(401, {"detail": "Invalid token"}),
    )
    result = tikhub.probe_search(
        "https://api.tikhub.io", "tk-test", "GET /api/v1/xiaohongshu/app_v2/search_notes", "keyword"
    )
    assert result.status == "down"
    row, = _rows(db)
    assert row.source == "tikhub"
    assert row.action == "probe"
    assert row.target == "/api/v1/xiaohongshu/app_v2/search_notes"
    assert row.request == "keyword"
    assert row.ok is False
    assert row.http_status == 401
    assert "401" in row.message
    assert "Invalid token" in row.upstream_error
    assert "tk-test" not in (row.request or "") + (row.message or "") + (row.upstream_error or "")


def test_tikhub_probe_timeout_logs_network_error(db, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(tikhub.httpx, "request", timeout)
    result = tikhub.probe_search("https://api.tikhub.io", "tk-test", "GET /x", "keyword")
    assert result.message == "连接超时"
    row, = _rows(db)
    assert row.ok is False
    assert row.http_status is None
    assert "TimeoutException" in row.upstream_error


def test_collect_logs_success_and_failure(db, monkeypatch):
    monkeypatch.setattr(
        collector.httpx,
        "request",
        lambda *args, **kwargs: _Response(200, {"code": 200, "data": {}}),
    )
    body, error = collector.fetch_payload("https://api.tikhub.io", "tk-test", "GET /x", {"keyword": "露营"})
    assert error is None and body == {"code": 200, "data": {}}

    monkeypatch.setattr(
        collector.httpx,
        "request",
        lambda *args, **kwargs: _Response(400, {"detail": "参数错误"}),
    )
    body, error = collector.fetch_payload("https://api.tikhub.io", "tk-test", "GET /x", {"keyword": "露营"})
    assert body is None and "400" in error

    ok_row, fail_row = _rows(db)
    assert ok_row.action == "collect" and ok_row.ok is True and ok_row.upstream_error is None
    assert fail_row.ok is False
    assert fail_row.http_status == 400
    assert "参数错误" in fail_row.message
    assert "参数错误" in fail_row.upstream_error
    assert "露营" in fail_row.request
    assert "tk-test" not in (fail_row.request or "") + (fail_row.message or "") + (fail_row.upstream_error or "")


def test_write_failure_does_not_break_caller(db, monkeypatch):
    def boom():
        raise RuntimeError("库不可用")

    monkeypatch.setattr(call_log, "SessionLocal", boom)
    call_log.record(source="tikhub", action="probe", target="/x", ok=True, message="连接正常")
    assert _rows(db) == []


def test_keeps_only_latest_2000(db):
    with SessionLocal() as session:
        session.add_all(
            ToolCallLog(source="tikhub", action="probe", target="/x", ok=True, message=f"第 {i} 条")
            for i in range(call_log.KEEP)
        )
        session.commit()
    call_log.record(source="tikhub", action="probe", target="/x", ok=True, message="最新一条")
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(ToolCallLog)) == call_log.KEEP
    newest = db.scalar(select(ToolCallLog).order_by(ToolCallLog.id.desc()))
    assert newest.message == "最新一条"
    assert db.scalar(select(ToolCallLog).order_by(ToolCallLog.id)) .message == "第 1 条"


def test_logs_endpoint_requires_permission(client, viewer_headers):
    assert client.get("/api/v1/tools/logs").status_code == 401
    assert client.get("/api/v1/tools/logs", headers=viewer_headers).status_code == 403


def test_logs_endpoint_filters_and_orders(client, auth_headers):
    call_log.record(source="xhs_custom", action="search", target="/a", ok=True, message="成功")
    call_log.record(source="tikhub", action="collect", target="/b", ok=False, message="失败", upstream_error="上游报错")
    call_log.record(source="tikhub", action="probe", target="/c", ok=False, message="探测失败", http_status=500)

    response = client.get("/api/v1/tools/logs", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 3
    assert data["kept"] == call_log.KEEP
    assert [item["target"] for item in data["items"]] == ["/c", "/b", "/a"]
    newest = data["items"][0]
    assert set(newest) == {
        "id", "createdAt", "source", "action", "target", "request", "ok",
        "httpStatus", "upstreamCode", "message", "upstreamError", "durationMs",
    }
    assert newest["httpStatus"] == 500 and newest["ok"] is False

    failed = client.get("/api/v1/tools/logs", headers=auth_headers, params={"failed": True})
    assert [item["target"] for item in failed.json()["data"]["items"]] == ["/c", "/b"]
    assert failed.json()["data"]["total"] == 2

    tikhub_only = client.get("/api/v1/tools/logs", headers=auth_headers, params={"source": "tikhub"})
    assert [item["target"] for item in tikhub_only.json()["data"]["items"]] == ["/c", "/b"]

    limited = client.get("/api/v1/tools/logs", headers=auth_headers, params={"limit": 1})
    assert len(limited.json()["data"]["items"]) == 1
    assert limited.json()["data"]["total"] == 3

    assert client.get("/api/v1/tools/logs", headers=auth_headers, params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/tools/logs", headers=auth_headers, params={"limit": 501}).status_code == 422
