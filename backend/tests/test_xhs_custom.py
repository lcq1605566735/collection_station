"""@doc REQ-035：自定义小红书工具对接第三方网关的请求、解析与本地筛选。"""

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


@pytest.fixture(autouse=True)
def _api_key(monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "test-key")


def _note(note_id, liked, kind="normal", token=True):
    return {
        "note_id": note_id,
        "xsec_token": f"tok-{note_id}" if token else "",
        "type": kind,
        "title": f"笔记{note_id}",
        "user": {"user_id": f"u-{note_id}", "nickname": "作者", "avatar": "http://img/a.jpg"},
        "liked_count": liked,
        "cover_url": "http://img/1.jpg",
        "width": 1080,
        "height": 1440,
    }


def _detail(note_id, liked="10", comments="5", shares="2", moment=1790000000000):
    return {
        "success": True,
        "account_id": "acc-1",
        "note": {
            "note_id": note_id,
            "type": "image",
            "title": "详情标题",
            "desc": "正文",
            "time": moment,
            "last_update_time": moment,
            "ip_location": "上海",
            "author": {"user_id": "u-1", "nickname": "详情作者", "avatar": "http://img/a.jpg"},
            "interact": {
                "liked_count": liked,
                "collected_count": "3",
                "comment_count": comments,
                "share_count": shares,
            },
            "tags": ["话题"],
            "images": ["http://img/2.jpg"],
            "video": None,
        },
    }


def _clean(note_id):
    return f"https://www.xiaohongshu.com/explore/{note_id}"


def test_count_parses_display_text():
    assert xhs_custom.count("155") == 155
    assert xhs_custom.count("999+") == 999
    assert xhs_custom.count("1.2万") == 12000
    assert xhs_custom.count("3亿") == 300000000
    assert xhs_custom.count(None) == 0


def test_search_page_posts_body_and_fetches_detail_for_liked_notes(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append((method, base_url, path, kwargs))
        if path == xhs_custom.SEARCH_PATH:
            return {
                "success": True,
                "account_id": "acc-1",
                "search_id": "sid-1",
                "page": 1,
                "has_more": True,
                "notes": [
                    _note("a", "10"),
                    _note("b", "9"),
                    _note("c", "10"),
                    _note("d", "1.2万"),
                    None,
                ],
            }
        note_id = kwargs["json"]["url"].split("/explore/")[1].split("?")[0]
        if note_id == "d":
            return _detail(note_id, liked="1.2万", comments="999+", shares="30")
        return _detail(note_id)

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        xhs_custom.DEFAULT_BASE_URL,
        {"sort": "popularity_descending"},
        {"keyword": "露营"},
        {"likes": 10, "comments": 5, "shares": 2},
    )
    assert [item.url for item in page.items] == [_clean(note_id) for note_id in "abcd"]
    assert page.has_more is True
    assert page.state == {"keyword": "露营", "page": 2, "search_id": "sid-1"}
    # 搜索层只有点赞数：仅点赞达标的 a、c、d 请求详情，评论与转发阈值在详情回来后判定
    assert [path for _, _, path, _ in calls] == [
        xhs_custom.SEARCH_PATH,
        xhs_custom.DETAIL_PATH,
        xhs_custom.DETAIL_PATH,
        xhs_custom.DETAIL_PATH,
    ]
    assert calls[0][0] == "POST"
    assert calls[0][1] == xhs_custom.DEFAULT_BASE_URL
    assert calls[0][3]["json"] == {
        "keyword": "露营", "page": 1, "sort": 2, "note_type": 0, "note_time": 0,
    }
    assert calls[1][3]["json"] == {
        "url": f"{_clean('a')}?xsec_token=tok-a&xsec_source=pc_search"
    }
    first, second, fourth = page.items[0], page.items[1], page.items[3]
    assert first.original_url == f"{_clean('a')}?xsec_token=tok-a&xsec_source=pc_search"
    assert (first.content, first.title, first.author) == ("正文", "详情标题", "详情作者")
    assert first.publish_at is not None
    assert (first.likes, first.comments, first.shares) == (10, 5, 2)
    assert (second.likes, second.comments, second.shares) == (9, 0, 0)
    assert second.content == "" and second.author == "作者"
    assert (fourth.likes, fourth.comments, fourth.shares) == (12000, 999, 30)


def test_search_page_sends_search_id_and_filters_on_next_page(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append((path, kwargs["json"]))
        return {
            "success": True,
            "search_id": "sid-1",
            "page": 2,
            "has_more": False,
            "notes": [_note("a", "10", "video"), _note("b", "10")],
        }

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        xhs_custom.DEFAULT_BASE_URL,
        {"contentType": "视频笔记", "publishTime": "一周内"},
        {"keyword": "露营", "page": 2, "search_id": "sid-1"},
        {"likes": 100},
    )
    assert calls == [(xhs_custom.SEARCH_PATH, {
        "keyword": "露营", "page": 2, "sort": 0, "note_type": 1, "note_time": 2,
        "search_id": "sid-1",
    })]
    assert [item.url for item in page.items] == [_clean("a")]
    assert page.has_more is False


def test_search_page_stops_at_page_cap_without_request(monkeypatch):
    monkeypatch.setattr(xhs_custom, "_request", lambda *args, **kwargs: pytest.fail("不应请求"))
    page = xhs_custom.search_page(
        xhs_custom.DEFAULT_BASE_URL, {}, {"keyword": "露营", "page": xhs_custom.MAX_PAGE + 1}, {}
    )
    assert page.items == [] and page.has_more is False


def test_to_item_builds_link_from_token():
    item = xhs_custom._to_item(_note("a", "10"))
    assert item.url == _clean("a")
    assert item.original_url == f"{_clean('a')}?xsec_token=tok-a&xsec_source=pc_search"
    assert item.author == "作者" and item.cover_url == "http://img/1.jpg"
    bare = xhs_custom._to_item(_note("a", "10", token=False))
    assert bare.original_url == _clean("a")
    assert xhs_custom._to_item({"title": "无 ID"}) is None


def test_search_page_skips_detail_without_token(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append(path)
        return {"success": True, "has_more": False, "notes": [_note("a", "10", token=False)]}

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    page = xhs_custom.search_page(xhs_custom.DEFAULT_BASE_URL, {}, {"keyword": "露营"}, {"likes": 1})
    assert calls == [xhs_custom.SEARCH_PATH]
    assert page.items[0].content == ""


def test_search_page_keeps_note_when_detail_fails(monkeypatch):
    def fake_request(method, base_url, path, **kwargs):
        if path == xhs_custom.SEARCH_PATH:
            return {"success": True, "has_more": False, "notes": [_note("a", "10")]}
        raise xhs_custom.CustomError("笔记不存在、已删除或链接已失效", "note_not_found")

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(xhs_custom.DEFAULT_BASE_URL, {}, {"keyword": "露营"}, {})
    assert len(page.items) == 1
    assert page.items[0].content == ""
    assert page.has_more is False


def test_search_page_drops_note_outside_publish_window(monkeypatch):
    def fake_request(method, base_url, path, **kwargs):
        if path == xhs_custom.SEARCH_PATH:
            return {"success": True, "has_more": False, "notes": [_note("a", "10"), _note("b", "10")]}
        note_id = kwargs["json"]["url"].split("/explore/")[1].split("?")[0]
        return _detail(note_id, moment=1790000000000 if note_id == "a" else 0)

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        xhs_custom.DEFAULT_BASE_URL, {"publishTime": "一天内"}, {"keyword": "露营"}, {}
    )
    assert [item.url for item in page.items] == [_clean("b")]


def test_search_page_retries_once_on_risk_control(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append(path)
        if len(calls) == 1:
            raise xhs_custom.CustomError("请求被小红书风控拦截，请降低频率后重试", "upstream_risk_control")
        return {"success": True, "has_more": False, "notes": [_note("a", "10")]}

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    page = xhs_custom.search_page(
        xhs_custom.DEFAULT_BASE_URL, {}, {"keyword": "露营"}, {"likes": 100}
    )
    assert calls == [xhs_custom.SEARCH_PATH, xhs_custom.SEARCH_PATH]
    assert [item.url for item in page.items] == [_clean("a")]


def test_search_page_does_not_retry_other_errors(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append(path)
        raise xhs_custom.CustomError("第三方网关上游读取超时", "upstream_timeout")

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    monkeypatch.setattr(xhs_custom.time, "sleep", lambda _seconds: None)
    with pytest.raises(xhs_custom.CustomError, match="读取超时"):
        xhs_custom.search_page(xhs_custom.DEFAULT_BASE_URL, {}, {"keyword": "露营"}, {})
    assert calls == [xhs_custom.SEARCH_PATH]


def test_request_sends_bearer_and_maps_errors(monkeypatch):
    seen = {}

    def respond(status_code, payload):
        def request(method, url, **kwargs):
            seen.update({"method": method, "url": url, "headers": kwargs["headers"]})
            return _Response(status_code, payload)

        return request

    monkeypatch.setattr(xhs_custom.httpx, "request", respond(401, {"success": False, "code": "unauthorized"}))
    with pytest.raises(xhs_custom.CustomError, match="XHS_API_KEY") as excinfo:
        xhs_custom._request("POST", xhs_custom.DEFAULT_BASE_URL, xhs_custom.SEARCH_PATH, json={})
    assert excinfo.value.code == "unauthorized"
    assert seen["method"] == "POST"
    assert seen["url"] == f"{xhs_custom.DEFAULT_BASE_URL}{xhs_custom.SEARCH_PATH}"
    assert seen["headers"] == {"Authorization": "Bearer test-key"}

    monkeypatch.setattr(xhs_custom.httpx, "request", respond(404, {"success": False, "code": "no_account"}))
    with pytest.raises(xhs_custom.CustomError, match="没有可用的采集账号"):
        xhs_custom._request("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)

    monkeypatch.setattr(xhs_custom.httpx, "request", respond(500, {"success": False, "code": "boom"}))
    with pytest.raises(xhs_custom.CustomError, match="HTTP 500（boom）"):
        xhs_custom._request("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)

    monkeypatch.setattr(xhs_custom.httpx, "request", respond(200, None))
    with pytest.raises(xhs_custom.CustomError, match="不是 JSON"):
        xhs_custom._request("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)

    def refuse(*args, **kwargs):
        raise xhs_custom.httpx.RequestError("refused")

    monkeypatch.setattr(xhs_custom.httpx, "request", refuse)
    with pytest.raises(xhs_custom.CustomError, match="不可达"):
        xhs_custom._request("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)


def test_request_requires_api_key(monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "")
    monkeypatch.setattr(xhs_custom.httpx, "request", lambda *args, **kwargs: pytest.fail("不应请求"))
    with pytest.raises(xhs_custom.CustomError, match="未配置 XHS_API_KEY"):
        xhs_custom._request("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)


def test_check_service_probes_channels_with_credential(monkeypatch):
    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append((method, base_url, path))
        return {"success": True, "account_id": "acc-1",
                "channels": [{"id": "homefeed_recommend", "name": "推荐"}]}

    monkeypatch.setattr(xhs_custom, "_request", fake_request)
    message, status = xhs_custom.check_service({})
    assert status == "ok"
    assert "acc-1" in message and "1 个" in message
    assert calls == [("GET", xhs_custom.DEFAULT_BASE_URL, xhs_custom.CHANNELS_PATH)]

    def refuse(*args, **kwargs):
        raise xhs_custom.CustomError("第三方网关凭据缺失或已失效，请检查 XHS_API_KEY", "unauthorized")

    monkeypatch.setattr(xhs_custom, "_request", refuse)
    message, status = xhs_custom.check_service({"baseUrl": "https://gateway.example"})
    assert status == "down" and "XHS_API_KEY" in message


def test_check_service_without_key_sends_no_request(monkeypatch):
    monkeypatch.setattr(xhs_custom.settings, "XHS_API_KEY", "")
    monkeypatch.setattr(xhs_custom.httpx, "request", lambda *args, **kwargs: pytest.fail("不应请求"))
    message, status = xhs_custom.check_service({})
    assert status == "down" and "未配置 XHS_API_KEY" in message
