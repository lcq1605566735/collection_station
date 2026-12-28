"""@doc REQ-014：自定义小红书工具对接本机采集服务的请求、解析与本地筛选。"""

import pytest

from app.core import xhs_custom


class _Response:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


def _note(note_id, liked, comments, shares, kind="normal"):
    return {
        "id": note_id,
        "type": kind,
        "title": f"笔记{note_id}",
        "author": {"name": "作者"},
        "liked": liked,
        "comments": comments,
        "shares": shares,
        "cover": "http://img/1.jpg",
        "xsec_token": f"tok-{note_id}",
        "link": f"https://www.xiaohongshu.com/explore/{note_id}?xsec_token=tok-{note_id}",
    }


def test_count_parses_display_text():
    assert xhs_custom.count("155") == 155
    assert xhs_custom.count("999+") == 999
    assert xhs_custom.count("1.2万") == 12000
    assert xhs_custom.count("3亿") == 300000000
    assert xhs_custom.count(None) == 0


def test_search_page_filters_and_fetches_detail(monkeypatch):
    calls = []

    def fake_get(base_url, path, params):
        calls.append((path, dict(params)))
        if path == "/api/search/notes":
            return {
                "search_id": "sid-1",
                "has_more": True,
                "notes": [
                    _note("a", "10", "5", "2"),
                    _note("b", "9", "5", "2"),
                    _note("c", "10", "5", "1"),
                    _note("d", "1.2万", "999+", "30"),
                    None,
                ],
            }
        return {
            "note_id": params["note_id"],
            "title": "详情标题",
            "desc": "正文",
            "author": {"name": "详情作者"},
            "time": 1790000000000,
        }

    monkeypatch.setattr(xhs_custom, "_get", fake_get)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        "http://127.0.0.1:8765",
        {"sort": "popularity_descending"},
        {"keyword": "露营"},
        {"likes": 10, "comments": 5, "shares": 2},
        "acc-1",
    )
    assert [item.url for item in page.items] == [
        f"https://www.xiaohongshu.com/explore/{note_id}" for note_id in "abcd"
    ]
    assert page.has_more is True
    assert page.state == {"keyword": "露营", "page": 2, "search_id": "sid-1"}
    passed = [item for item in page.items if item.likes >= 10 and item.comments >= 5 and item.shares >= 2]
    assert [item.url[-1] for item in passed] == ["a", "d"]
    assert passed[0].content == "正文"
    assert passed[0].title == "详情标题"
    assert passed[0].author == "详情作者"
    assert passed[0].publish_at is not None
    assert (passed[1].likes, passed[1].comments, passed[1].shares) == (12000, 999, 30)
    assert page.items[0].original_url == "https://www.xiaohongshu.com/explore/a?xsec_token=tok-a"
    assert page.items[0].url == "https://www.xiaohongshu.com/explore/a"
    assert [path for path, _ in calls] == [
        "/api/search/notes", "/api/search/note", "/api/search/note",
    ]
    search_params = calls[0][1]
    assert search_params["sort"] == 2
    assert search_params["page"] == 1
    assert search_params["account_id"] == "acc-1"
    assert search_params["min_liked"] == 10
    assert search_params["min_comments"] == 5
    assert calls[1][1]["note_id"] == "a"
    assert calls[1][1]["xsec_token"] == "tok-a"


def test_to_item_builds_link_from_token(monkeypatch):
    note = _note("a", "10", "5", "2")
    note.pop("link")
    item = xhs_custom._to_item(note)
    assert item.url == "https://www.xiaohongshu.com/explore/a"
    assert item.original_url == (
        "https://www.xiaohongshu.com/explore/a?xsec_token=tok-a&xsec_source=pc_search")


def test_search_page_keeps_note_when_detail_fails(monkeypatch):
    def fake_get(base_url, path, params):
        if path == "/api/search/notes":
            return {"has_more": False, "notes": [_note("a", "10", "5", "2")]}
        raise xhs_custom.CustomError("未取到笔记详情")

    monkeypatch.setattr(xhs_custom, "_get", fake_get)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page("http://127.0.0.1:8765", {}, {"keyword": "露营"}, {})
    assert len(page.items) == 1
    assert page.items[0].content == ""
    assert page.has_more is False


def test_search_page_drops_other_note_type(monkeypatch):
    monkeypatch.setattr(xhs_custom, "_get", lambda *args, **kwargs: {
        "has_more": False,
        "notes": [_note("a", "10", "5", "2", "video"), _note("b", "10", "5", "2")],
    })
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        "http://127.0.0.1:8765", {"contentType": "视频笔记"}, {"keyword": "露营"}, {})
    assert [item.url[-1] for item in page.items] == ["a"]


def test_get_maps_http_and_network_errors(monkeypatch):
    monkeypatch.setattr(xhs_custom.httpx, "get",
                        lambda *args, **kwargs: _Response(401, {"error": "尚未登录，请先添加账号"}))
    with pytest.raises(xhs_custom.CustomError, match="尚未登录"):
        xhs_custom._get("http://127.0.0.1:8765", "/api/accounts", {})

    def refuse(*args, **kwargs):
        raise xhs_custom.httpx.RequestError("refused")

    monkeypatch.setattr(xhs_custom.httpx, "get", refuse)
    with pytest.raises(xhs_custom.CustomError, match="不可达"):
        xhs_custom._get("http://127.0.0.1:8765", "/api/accounts", {})


def test_check_service_reports_account_state(monkeypatch):
    monkeypatch.setattr(xhs_custom, "_get", lambda *args, **kwargs: {"accounts": []})
    assert xhs_custom.check_service({})[1] == "down"
    accounts = [
        {"id": "acc-1", "name": "甲", "online": True, "active": True},
        {"id": "acc-2", "name": "乙", "online": False, "active": False, "error": "会话失效"},
    ]
    monkeypatch.setattr(xhs_custom, "_get", lambda *args, **kwargs: {"accounts": accounts})
    assert xhs_custom.check_service({})[1] == "ok"
    assert xhs_custom.check_service({"accountId": "acc-3"})[1] == "down"
    message, status = xhs_custom.check_service({"accountId": "acc-2"})
    assert status == "down" and "会话失效" in message
