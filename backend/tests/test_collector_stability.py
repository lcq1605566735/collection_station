import json
import os
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy import select

from app.core import collector, worker
from app.core.collector import build_params, fetch_payload, parse_page, parse_weibo_time
from app.core.search_catalog import CHANNELS, content_type_options, validate_conds
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.preset import CollectPreset
from app.models.tool import Tool


def _payload(platform, more=True):
    data = {
        "douyin": {"data": [], "has_more": more, "cursor": 20},
        "xhs": {"code": 0, "success": True, "data": {"items": []}, "has_more": more,
                "page": 1, "next_page": 2, "search_id": "first", "search_session_id": "session"},
        "bili": {"code": 0, "data": {"result": [], "page": 1, "numPages": 2 if more else 1}},
        "weibo": {"parsed_data": {"results": [{"type": "noncontent"}] if more else [],
                                  "parse_success": True, "pagination": {}}},
        "wx": {"items": [], "business_type": 2, "continue_flag": int(more), "no_more": None,
               "cursor": "next-cursor", "offset": 39},
        "zhihu": {"data": [], "paging": {"is_end": not more,
                  "next": "https://www.zhihu.com/api/v4/search_v3?offset=20&search_hash_id=hash-1"}},
    }[platform]
    return {"code": 200, "data": data}


def _zhihu_row(kind="answer", row_type="search_result"):
    return {"type": row_type, "object": {
        "id": "123", "type": kind, "title": "标题", "excerpt": "摘要",
        "url": "https://api.zhihu.com/answers/123" if kind == "answer" else "https://api.zhihu.com/articles/123",
        "question": {"url": "https://api.zhihu.com/questions/456"} if kind == "answer" else {},
        "author": {"name": "作者"}, "voteup_count": 3, "comment_count": 2,
        "created_time": 1765000000,
        "thumbnail_info": {"thumbnails": [{"data_url": "", "url": "//pic.zhimg.com/test.jpg"}]},
    }}


def test_zhihu_server_offset_session_ad_and_thumbnail():
    payload = _payload("zhihu")
    rows = [_zhihu_row(), _zhihu_row("article"), _zhihu_row("zvideo"),
            _zhihu_row(row_type="knowledge_ad"), _zhihu_row("topic"), {"type": "relevant_query"}]
    payload["data"]["data"] = rows
    payload["data"]["paging"]["next"] += "&q=wrong&limit=999&sort=wrong&search_source=Normal&advert_count=1"
    original = deepcopy(payload)
    result = parse_page("zhihu", payload, {"offset": 0})
    assert len(result.items) == 3
    assert result.items[0].url == "https://www.zhihu.com/question/456/answer/123"
    assert result.items[1].url == "https://www.zhihu.com/p/123"
    assert all(item.cover_url == "https://pic.zhimg.com/test.jpg" for item in result.items)
    assert result.state == {"offset": 20, "search_hash_id": "hash-1"}
    conds = {"keyword": "医美", "sort": "upvoted_count", "contentType": "answer", "pageSize": 5}
    params = build_params("zhihu", conds, result.state)
    assert params == {"keyword": "医美", "sort": "upvoted_count", "vertical": "answer",
                      "limit": "5", "offset": "20", "search_hash_id": "hash-1", "search_source": "Filter"}
    assert payload == original


@pytest.mark.parametrize("conditions,filtered", [({}, False), ({"pageSize": 1}, False),
    ({"sort": "", "contentType": ""}, False), ({"sort": "upvoted_count"}, True),
    ({"contentType": "answer"}, True), ({"contentType": "article"}, True)])
def test_zhihu_filter_switch(conditions, filtered):
    params = build_params("zhihu", {"keyword": "测试", **conditions}, {"search_source": "Normal"})
    assert (params.get("search_source") == "Filter") is filtered


@pytest.mark.parametrize("next_link", [None, "", "https://www.zhihu.com/search?limit=20",
    "?offset=-1", "?offset=abc", "?offset=1.5", "?offset=", "?offset=20&offset=40",
    "?offset=20&search_hash_id=a&search_hash_id=b", "?offset=1"])
def test_zhihu_bad_next_is_error_not_exhaustion(next_link):
    payload = _payload("zhihu")
    payload["data"]["paging"]["next"] = next_link
    with pytest.raises(ValueError):
        parse_page("zhihu", payload, {"offset": 10})


def test_zhihu_missing_next_session_keeps_previous_and_no_cover_stays_empty():
    payload = _payload("zhihu")
    row = _zhihu_row()
    row["object"].pop("thumbnail_info")
    payload["data"]["data"] = [row]
    payload["data"]["paging"]["next"] = "?offset=40"
    page = parse_page("zhihu", payload, {"offset": 20, "search_hash_id": "keep"})
    assert page.state == {"offset": 40, "search_hash_id": "keep"}
    assert page.items[0].cover_url == ""


@pytest.mark.parametrize("text,seconds", [("20秒前 转赞人数超过90", 20),
    ("3分钟前 转赞人数超过30", 180), ("刚刚 转赞人数超过10", 0)])
def test_weibo_known_suffix_uses_fixed_reference(text, seconds):
    now = datetime(2026, 12, 16, 4)
    assert parse_weibo_time(text, now) == now - timedelta(seconds=seconds)
    aware = now.replace(tzinfo=timezone.utc).astimezone(timezone(timedelta(hours=8)))
    assert parse_weibo_time(text, aware) == now - timedelta(seconds=seconds)


@pytest.mark.parametrize("text", ["未知时间 转赞人数超过90", "20秒前 未知尾注", "2026-02-30",
    "今天 99:00", "02月30日 12:00", "转赞人数超过90", "999999999999999999999秒前"])
def test_weibo_unknown_or_invalid_time_is_not_invented(text):
    assert parse_weibo_time(text, datetime(2026, 12, 16, 4)) is None


@pytest.mark.parametrize("platform", list(CHANNELS))
@pytest.mark.parametrize("more", [False, True])
def test_empty_or_noncontent_page_obeys_upstream_metadata(platform, more):
    page = parse_page(platform, _payload(platform, more), {})
    assert page.items == []
    assert page.has_more is more


@pytest.mark.parametrize("platform", list(CHANNELS))
@pytest.mark.parametrize("value", [None, {}, "bad"])
def test_malformed_channel_lists_are_not_empty_success(platform, value):
    payload = _payload(platform, False)
    data = payload["data"]
    if platform in ("douyin", "zhihu"):
        data["data"] = value
    elif platform == "xhs":
        data["data"]["items"] = value
    elif platform == "bili":
        data["data"]["result"] = value
    elif platform == "weibo":
        data["parsed_data"]["results"] = value
    else:
        data["items"] = value
    with pytest.raises(ValueError):
        parse_page(platform, payload, {})


@pytest.mark.parametrize("platform,data", [
    ("douyin", {"status_code": 4}), ("xhs", {"success": False, "code": -1}),
    ("bili", {"code": -412}), ("weibo", {"parsed_data": {"parse_success": False, "results": []}}),
    ("zhihu", {"error": {"code": 100}}), ("wx", {"error": {"code": 1}}),
])
def test_nested_business_failure_is_not_exhaustion(platform, data):
    with pytest.raises(ValueError):
        parse_page(platform, {"code": 200, "data": data}, {})


@pytest.mark.parametrize("platform", list(CHANNELS))
def test_outer_failure_rejected_even_with_valid_content(platform):
    payload = _payload(platform, False)
    payload["code"] = 400
    with pytest.raises(ValueError, match="业务失败"):
        parse_page(platform, payload, {})


@pytest.mark.parametrize("platform,field", [("xhs", "has_more"), ("wx", "continue_flag"),
    ("wx", "no_more"), ("zhihu", "is_end"), ("weibo", "parse_success")])
def test_invalid_flags_are_not_truthy_or_empty_success(platform, field):
    payload = _payload(platform)
    node = payload["data"]
    if platform == "zhihu":
        node = node["paging"]
    elif platform == "weibo":
        node = node["parsed_data"]
    node[field] = "unknown"
    with pytest.raises(ValueError):
        parse_page(platform, payload, {})


def test_bili_response_page_mismatch_rejected():
    with pytest.raises(ValueError, match="页码"):
        parse_page("bili", _payload("bili"), {"page": 2})


def test_xhs_first_session_is_preserved():
    result = parse_page("xhs", _payload("xhs"), {"page": 1, "search_id": "keep", "search_session_id": "keep-session"})
    assert result.state == {"page": 2, "search_id": "keep", "search_session_id": "keep-session"}


@pytest.mark.parametrize("platform", ["douyin", "wx", "xhs", "zhihu"])
def test_stalled_cursor_reaches_existing_worker_diagnostic(client, auth_headers, db, monkeypatch, platform):
    tool = db.scalar(select(Tool).where(Tool.platform == platform))
    response = client.post("/api/v1/collect/batches", headers=auth_headers,
                           json={"channel": platform, "tool": tool.id, "conds": {"keyword": "停滞"}})
    assert response.status_code == 200
    batch_id = response.json()["data"]["id"]
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        payload = _payload(platform)
        if platform == "xhs":
            payload["data"]["next_page"] = 1
        if platform == "douyin":
            payload["data"]["cursor"] = 0
        assert len(calls) <= 2
        return payload, None

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    worker.run_batch(batch_id)
    db.expire_all()
    batch = db.get(CollectBatch, batch_id)
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id))
    assert batch.status == "failed"
    assert job.diagnostics["stopReason"] == "cursor_stalled"
    assert len(calls) == (2 if platform in ("wx", "zhihu") else 1)


@pytest.mark.parametrize("platform", list(CHANNELS))
def test_comment_tool_create_and_rebind_refused(client, auth_headers, db, platform):
    tool = db.scalar(select(Tool).where(Tool.platform == platform))
    for response in (
        client.post("/api/v1/tools", headers=auth_headers,
                    json={"name": "评论", "platform": platform, "contentType": "comment"}),
        client.patch(f"/api/v1/tools/{tool.id}", headers=auth_headers, json={"contentType": "comment"}),
    ):
        assert response.status_code == 400
        assert "评论采集尚未实现" in response.json()["message"]
    db.expire_all()
    assert db.get(Tool, tool.id).content_type == "article"
    assert content_type_options(["文章", "评论"]) == [{"value": "article", "label": "文章"}]


def test_legacy_comment_tool_no_probe_or_enable_but_history_preserved(client, auth_headers, db, monkeypatch):
    tool = db.scalar(select(Tool).where(Tool.platform == "douyin"))
    tool.content_type, tool.enabled = "comment", False
    db.commit()
    monkeypatch.setattr("app.routers.tools.probe_search", lambda *args: pytest.fail("不应探测"))
    assert client.post(f"/api/v1/tools/{tool.id}/test", headers=auth_headers).status_code == 400
    assert client.patch(f"/api/v1/tools/{tool.id}/enabled", headers=auth_headers,
                        json={"enabled": True}).status_code == 400
    assert client.patch(f"/api/v1/tools/{tool.id}/enabled", headers=auth_headers,
                        json={"enabled": False}).status_code == 200
    db.expire_all()
    assert db.get(Tool, tool.id).content_type == "comment"
    assert db.get(Tool, tool.id).enabled is False


def test_comment_preset_rejected_and_legacy_execution_preserves_history(client, auth_headers, db):
    payload = {"name": "预设", "scope": "comment", "channels": ["douyin"], "keyword": "测试"}
    response = client.post("/api/v1/presets", headers=auth_headers, json=payload)
    assert response.status_code == 400 and "尚未实现" in response.json()["message"]
    payload["scope"] = "article"
    preset_id = client.post("/api/v1/presets", headers=auth_headers, json=payload).json()["data"]["id"]
    assert client.put(f"/api/v1/presets/{preset_id}", headers=auth_headers,
                      json={"scope": "comment"}).status_code == 400
    preset = db.get(CollectPreset, preset_id)
    preset.scope = "comment"
    db.commit()
    before = {c.name: getattr(preset, c.name) for c in CollectPreset.__table__.columns}
    result = client.post(f"/api/v1/presets/{preset_id}/run", headers=auth_headers)
    assert result.status_code == 400 and "尚未实现" in result.json()["message"]
    db.expire_all()
    assert {c.name: getattr(preset, c.name) for c in CollectPreset.__table__.columns} == before
    assert db.scalars(select(CollectBatch)).all() == []


def test_article_preset_does_not_fallback_to_comment_tool(client, auth_headers, db):
    tool = db.scalar(select(Tool).where(Tool.platform == "douyin"))
    tool.content_type = "comment"
    db.commit()
    payload = {"name": "预设", "channels": ["douyin"], "keyword": "测试"}
    preset_id = client.post("/api/v1/presets", headers=auth_headers, json=payload).json()["data"]["id"]
    response = client.post(f"/api/v1/presets/{preset_id}/run", headers=auth_headers)
    assert response.json()["data"]["batches"] == []
    assert len(response.json()["data"]["skipped"]) == 1
    db.expire_all()
    assert db.get(CollectPreset, preset_id).runs == 0


def test_historical_comment_tool_cannot_create_batch(client, auth_headers, db):
    tool = db.scalar(select(Tool).where(Tool.platform == "douyin"))
    tool.content_type = "comment"
    db.commit()
    response = client.post("/api/v1/collect/batches", headers=auth_headers,
                           json={"channel": "douyin", "tool": tool.id,
                                 "conds": {"keyword": "测试"}, "limit": 1})
    assert response.status_code == 400
    assert "评论" in response.json()["message"]
    db.expire_all()
    assert db.scalars(select(CollectBatch)).all() == []


def test_historical_comment_batch_cannot_resume(client, auth_headers, db):
    tool = db.scalar(select(Tool).where(Tool.platform == "douyin"))
    batch = CollectBatch(
        name="历史评论批次",
        platform="douyin",
        content_type="comment",
        tool_id=tool.id,
        tool_name=tool.name,
        endpoint=CHANNELS["douyin"]["endpoint"],
        mode="api",
        status="paused",
        total=10,
        collected=0,
        conds={"keyword": "测试"},
        owner="林墨",
    )
    db.add(batch)
    db.commit()
    response = client.post(f"/api/v1/collect/batches/{batch.id}/resume", headers=auth_headers)
    assert response.status_code == 400
    assert "评论" in response.json()["message"]
    db.expire_all()
    assert db.get(CollectBatch, batch.id).status == "paused"


@pytest.mark.parametrize("vertical", ["all", "account", "video", "sticker", "comment"])
def test_wx_nonarticle_refused_before_request(client, auth_headers, db, vertical):
    conds = {"keyword": "测试", "contentType": vertical}
    for operation in (lambda: validate_conds("wx", conds), lambda: build_params("wx", conds, {})):
        with pytest.raises(ValueError, match="仅实现文章"):
            operation()
    tool = db.scalar(select(Tool).where(Tool.platform == "wx"))
    response = client.post("/api/v1/collect/batches", headers=auth_headers,
                           json={"channel": "wx", "tool": tool.id, "conds": conds})
    assert response.status_code == 400
    assert "仅实现文章" in response.json()["message"]
    assert db.scalars(select(CollectBatch)).all() == []


def _saved_response(name):
    directory = os.environ.get("GLINT_STABILITY_EVIDENCE")
    if not directory:
        pytest.skip("设置 GLINT_STABILITY_EVIDENCE 可离线回放系统 Temp 真实响应")
    return json.loads((Path(directory) / "responses" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("platform,counts,covers,times", [
    ("douyin", [6, 7], [6, 7], [6, 7]), ("bili", [20, 20], [20, 20], [17, 19]),
    ("weibo", [19, 10], [10, 7], [19, 10]), ("wx", [39, 15], [39, 15], [39, 15]),
    ("zhihu", [18, 20], [5, 2], [18, 20]),
])
def test_saved_real_success_pages_offline(platform, counts, covers, times):
    for index in range(2):
        payload = _saved_response(f"{platform}-page{index + 1}.json")
        state = {"page": index + 1}
        result = parse_page(platform, payload, state)
        assert len(result.items) == counts[index]
        assert sum(bool(item.cover_url) for item in result.items) == covers[index]
        assert sum(item.publish_at is not None for item in result.items) == times[index]
        if platform == "zhihu":
            query = parse_qs(urlsplit(payload["data"]["paging"]["next"]).query)
            assert result.state["offset"] == int(query["offset"][0])
            assert result.state["search_hash_id"] == query["search_hash_id"][0]
            assert not any("/kvip/" in item.url for item in result.items)
        if platform == "wx":
            assert result.state["offset"] == payload["data"]["offset"]
            assert result.state["cursor"] == payload["data"]["cursor"]
        if platform == "weibo":
            assert all(item.publish_at is not None for item in result.items)


@pytest.mark.parametrize("filename", ["xhs-page1.json", "xhs-doc-example.json"])
def test_saved_real_xhs_failures_not_success_or_retry(filename, monkeypatch):
    payload = _saved_response(filename)
    calls = []

    def request(*args, **kwargs):
        calls.append(args)
        return httpx.Response(400, json=payload)

    monkeypatch.setattr(collector.httpx, "request", request)
    result, error = fetch_payload("https://api.tikhub.io", "offline", CHANNELS["xhs"]["endpoint"], {"keyword": "测试"})
    assert result is None and "400" in error
    assert len(calls) == 1


@pytest.mark.parametrize("platform", list(CHANNELS))
@pytest.mark.parametrize("failure,expected", [("timeout", "超时"), ("rate_limit", "429"), ("business", "业务码")])
def test_channel_request_failures_do_not_retry(platform, failure, expected, monkeypatch):
    calls = []

    def request(*args, **kwargs):
        calls.append(args)
        if failure == "timeout":
            raise httpx.ReadTimeout("offline")
        if failure == "rate_limit":
            return httpx.Response(429, json={})
        return httpx.Response(200, json={"code": 400, "data": {}})

    monkeypatch.setattr(collector.httpx, "request", request)
    result, error = fetch_payload("https://api.tikhub.io", "offline", CHANNELS[platform]["endpoint"], {})
    assert result is None and expected in error
    assert len(calls) == 1


@pytest.mark.parametrize("platform", list(CHANNELS))
def test_channel_parse_error_reaches_existing_worker_terminal_state(client, auth_headers, db, monkeypatch, platform):
    tool = db.scalar(select(Tool).where(Tool.platform == platform))
    conds = {"keyword": "异常"}
    if platform == "bili":
        conds.update(sort="totalrank", pageSize=20)
    response = client.post("/api/v1/collect/batches", headers=auth_headers,
                           json={"channel": platform, "tool": tool.id, "conds": conds})
    assert response.status_code == 200
    batch_id = response.json()["data"]["id"]
    calls = []

    def fetch(*args):
        calls.append(args)
        return {"code": 200, "data": {"error": {"code": 100}}}, None

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    worker.run_batch(batch_id)
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id))
    assert db.get(CollectBatch, batch_id).status == "failed"
    assert job.diagnostics["stopReason"] == "parse_error"
    assert job.diagnostics["counts"]["requestedPages"] == len(calls) == 1


@pytest.mark.parametrize("platform", ["xhs", "wx", "zhihu"])
def test_explicit_string_false_marks_end(platform):
    payload = _payload(platform)
    if platform == "xhs":
        payload["data"]["has_more"] = "false"
    elif platform == "wx":
        payload["data"]["continue_flag"] = "false"
    else:
        payload["data"]["paging"]["is_end"] = "true"
    assert parse_page(platform, payload, {}).has_more is False


@pytest.mark.parametrize("platform", ["xhs", "wx", "zhihu"])
def test_explicit_string_true_empty_page_keeps_paging(platform):
    payload = _payload(platform)
    if platform == "xhs":
        payload["data"]["has_more"] = "true"
    elif platform == "wx":
        payload["data"].update(continue_flag="true", no_more="false")
    else:
        payload["data"]["paging"]["is_end"] = "false"
    assert parse_page(platform, payload, {}).has_more is True
