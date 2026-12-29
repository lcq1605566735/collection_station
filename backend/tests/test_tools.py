import httpx

from app.core.config import settings
from app.core.tikhub import ProbeResult, probe_search
from app.models.tool import Tool

TOOL_FIELDS = {
    "id",
    "name",
    "vendor",
    "kind",
    "platform",
    "contentType",
    "status",
    "success",
    "calls",
    "lastRun",
    "enabled",
    "note",
    "config",
}
CONFIG_FIELDS = {"baseUrl", "key", "limit", "concurrency", "proxy"}

CHANNELS = ("douyin", "xhs", "bili", "weibo", "wx", "zhihu")

# 关键词列表查询端点，事实取自 doc/tech/tikhub.md
ENDPOINTS = {
    "douyin": "POST /api/v1/douyin/search/fetch_video_search_v1",
    "xhs": "GET /api/v1/xiaohongshu/app_v2/search_notes",
    "bili": "GET /api/v1/bilibili/web/fetch_general_search",
    "weibo": "GET /api/v1/weibo/web_v2/fetch_advanced_search",
    "wx": "POST /api/v1/wechat_search/v2/fetch_search",
    "zhihu": "GET /api/v1/zhihu/web/fetch_article_search_v3",
}

VALID_BINDING = {
    "name": "自建工具",
    "kind": "api",
    "platform": "douyin",
    "contentType": "article",
}


def _tools(client, headers, **params):
    query = {key: value for key, value in params.items() if value}
    response = client.get("/api/v1/tools", headers=headers, params=query or None)
    assert response.status_code == 200
    return response.json()["data"]


def _tool(client, headers, platform):
    matched = _tools(client, headers, kind='api', platform=platform)
    assert len(matched) == 1, platform
    return matched[0]


def test_custom_xhs_config_and_connection(client, auth_headers, db, monkeypatch):
    from app.core import xhs_custom
    tool, = _tools(client, auth_headers, kind='xhs_custom')
    url = f"/api/v1/tools/{tool['id']}"
    result = client.patch(url, headers=auth_headers, json={'config': {
        'baseUrl': ' https://internal-api.retens.cn ', 'accountId': 'acc-1', 'key': 'synthetic-test-key'}})
    # @doc REQ-035：自定义工具只保留网关地址，凭据取环境变量、账号由网关随机挑选，都不入库
    assert result.json()['data']['config'] == {'baseUrl': 'https://internal-api.retens.cn'}
    db.expire_all()
    config = db.get(Tool, tool['id']).config
    assert config['baseUrl'] == 'https://internal-api.retens.cn'
    assert 'encryptedKey' not in config and 'accountId' not in config

    calls = []

    def fake_request(method, base_url, path, **kwargs):
        calls.append((method, base_url, path))
        return {'success': True, 'account_id': 'acc-1',
                'channels': [{'id': 'homefeed_recommend', 'name': '推荐'}]}

    monkeypatch.setattr(xhs_custom.settings, 'XHS_API_KEY', 'test-key')
    monkeypatch.setattr(xhs_custom, '_request', fake_request)
    probe = client.post(url + '/test', headers=auth_headers)
    assert probe.status_code == 200 and '第三方网关可用' in probe.json()['message']
    assert probe.json()['data']['status'] == 'ok'
    assert probe.json()['data']['success'] == 100
    assert calls == [('GET', 'https://internal-api.retens.cn', '/api/xhs/home/channels')]

    def refuse(*args, **kwargs):
        raise xhs_custom.CustomError('第三方网关不可达（ConnectError）')

    monkeypatch.setattr(xhs_custom, '_request', refuse)
    down = client.post(url + '/test', headers=auth_headers)
    assert down.status_code == 200 and down.json()['data']['status'] == 'down'
    assert '不可达' in down.json()['message']

    def no_request(*args, **kwargs):
        raise AssertionError('未配置凭据时不应发起请求')

    monkeypatch.setattr(xhs_custom.settings, 'XHS_API_KEY', '')
    monkeypatch.setattr(xhs_custom, '_request', no_request)
    missing = client.post(url + '/test', headers=auth_headers)
    assert missing.status_code == 200 and missing.json()['data']['status'] == 'down'
    assert '未配置 XHS_API_KEY' in missing.json()['message']


def test_list_tools_requires_token(client):
    assert client.get("/api/v1/tools").status_code == 401


def test_list_tools_forbidden_without_perm(client, viewer_headers):
    response = client.get("/api/v1/tools", headers=viewer_headers)
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_channel_tools_are_seeded(client, auth_headers):
    tools = _tools(client, auth_headers)
    assert len(tools) == len(CHANNELS) + 1
    for channel in CHANNELS:
        tool = _tool(client, auth_headers, channel)
        assert set(tool) == TOOL_FIELDS
        assert tool["kind"] == "api"
        assert tool["enabled"] is True
        assert tool["contentType"] == "article"
        config = tool["config"]
        assert CONFIG_FIELDS <= set(config)
        assert config["baseUrl"] == "https://api.tikhub.io"
        assert config["keyEnv"] == "TIKHUB_API_KEY"
        # @doc REQ-008 R2：接口地址由渠道目录内置，工具里只存搜索端点
        assert config["endpoints"] == {"search": ENDPOINTS[channel]}
        assert "searchParams" not in config


def test_only_keyword_list_tools_remain(client, auth_headers):
    tools = _tools(client, auth_headers)
    assert {tool["platform"] for tool in tools} == set(CHANNELS)
    assert {tool["kind"] for tool in tools} == {"api", "xhs_custom"}
    # @doc REQ-008 R9：住宅代理池与通用正文抽取器已从工具管理移除
    assert {tool["name"] for tool in tools}.isdisjoint({"住宅代理池", "通用正文抽取器"})


def test_channels_without_search_endpoint_have_no_tools(client, auth_headers):
    platforms = {tool["platform"] for tool in _tools(client, auth_headers)}
    assert platforms.isdisjoint({"toutiao", "baidu", "google"})


def test_list_tools_filters_by_kind(client, auth_headers):
    api_tools = _tools(client, auth_headers, kind="api")
    assert len(api_tools) == len(CHANNELS)
    assert {tool["kind"] for tool in api_tools} == {"api"}
    assert _tools(client, auth_headers, kind="crawler") == []


def test_list_tools_filters_by_platform(client, auth_headers):
    douyin = _tools(client, auth_headers, platform="douyin")
    assert [tool["platform"] for tool in douyin] == ["douyin"]
    assert _tools(client, auth_headers, platform="toutiao") == []


def test_create_tool(client, auth_headers):
    response = client.post(
        "/api/v1/tools",
        json={
            "name": "  自建测试工具  ",
            "vendor": "自建",
            "kind": "api",
            "platform": "douyin",
            "contentType": "article",
            "note": "备注",
            "config": {"baseUrl": "https://example.com", "limit": 30},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == TOOL_FIELDS
    assert data["name"] == "自建测试工具"
    assert data["platform"] == "douyin"
    assert data["contentType"] == "article"
    assert data["status"] == "ok"
    assert data["enabled"] is True
    assert data["success"] == 0
    assert data["calls"] == "0"
    assert data["lastRun"] is None
    assert data["config"] == {
        "baseUrl": "https://example.com",
        "key": "—",
        "limit": 30,
        "concurrency": 2,
        "proxy": False,
        "endpoints": {"search": ENDPOINTS["douyin"]},
    }
    assert len(_tools(client, auth_headers, kind='api')) == len(CHANNELS) + 1


def test_create_tool_rejects_invalid_input(client, auth_headers, viewer_headers):
    cases = [
        {"name": "   "},
        {**VALID_BINDING, "kind": "crawler"},
        {**VALID_BINDING, "kind": "robot"},
        {**VALID_BINDING, "platform": None},
        {**VALID_BINDING, "platform": "toutiao"},
        {**VALID_BINDING, "platform": "baidu"},
        {**VALID_BINDING, "platform": "youtube"},
        {**VALID_BINDING, "platform": "xigua"},
        {**VALID_BINDING, "contentType": None},
        {**VALID_BINDING, "contentType": "video"},
        # @doc REQ-008 R3：公众号字典 kinds 只有「文章」
        {**VALID_BINDING, "platform": "wx", "contentType": "comment"},
    ]
    for payload in cases:
        response = client.post("/api/v1/tools", json=payload, headers=auth_headers)
        assert response.status_code == 400, payload

    forbidden = client.post("/api/v1/tools", json=VALID_BINDING, headers=viewer_headers)
    assert forbidden.status_code == 403


def test_update_tool_binding(client, auth_headers):
    tool = _tool(client, auth_headers, "wx")
    response = client.patch(
        f"/api/v1/tools/{tool['id']}",
        json={"platform": "douyin", "contentType": "article"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["platform"] == "douyin"
    assert data["contentType"] == "article"
    # @doc REQ-008 R9：改绑渠道后接口地址随渠道目录改写
    assert data["config"]["endpoints"] == {"search": ENDPOINTS["douyin"]}

    only_type = client.patch(
        f"/api/v1/tools/{tool['id']}",
        json={"contentType": "article"},
        headers=auth_headers,
    )
    assert only_type.status_code == 200
    assert only_type.json()["data"]["platform"] == "douyin"
    assert only_type.json()["data"]["config"]["endpoints"] == {"search": ENDPOINTS["douyin"]}


def test_update_tool_rejects_invalid_binding(client, auth_headers):
    tool = _tool(client, auth_headers, "wx")
    for payload in (
        {"platform": "toutiao"},
        {"platform": "baidu"},
        {"platform": "xigua"},
        {"contentType": "video"},
        {"contentType": "comment"},
    ):
        response = client.patch(
            f"/api/v1/tools/{tool['id']}", json=payload, headers=auth_headers
        )
        assert response.status_code == 400, payload

    unchanged = _tool(client, auth_headers, "wx")
    assert unchanged["platform"] == "wx"
    assert unchanged["contentType"] == "article"
    assert unchanged["config"]["endpoints"] == {"search": ENDPOINTS["wx"]}


def test_rebinding_drops_stale_search_params(client, auth_headers, db):
    tool = _tool(client, auth_headers, "wx")
    record = db.get(Tool, tool["id"])
    record.config = {**record.config, "searchParams": {"business_type": "article"}}
    db.commit()

    response = client.patch(
        f"/api/v1/tools/{tool['id']}",
        json={"platform": "weibo"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    config = response.json()["data"]["config"]
    assert config["endpoints"] == {"search": ENDPOINTS["weibo"]}
    assert "searchParams" not in config


def test_update_tool_config(client, auth_headers):
    tool = _tool(client, auth_headers, "douyin")
    response = client.patch(
        f"/api/v1/tools/{tool['id']}",
        json={
            "config": {
                "baseUrl": "https://api.tikhub.io/v2",
                "key": "tk_••••",
                "limit": 300,
                "concurrency": 5,
                "proxy": True,
            }
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    config = response.json()["data"]["config"]
    assert config["baseUrl"] == "https://api.tikhub.io/v2"
    assert config["key"] == "tk_••••"
    assert config["limit"] == 300
    assert config["concurrency"] == 5
    assert config["proxy"] is True
    # 未传的字段保持原值
    assert config["keyEnv"] == "TIKHUB_API_KEY"
    assert config["endpoints"] == tool["config"]["endpoints"]

    missing = client.patch(
        "/api/v1/tools/99999",
        json={"config": {"limit": 1}},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_toggle_tool_enabled(client, auth_headers):
    tool = _tool(client, auth_headers, "xhs")
    off = client.patch(
        f"/api/v1/tools/{tool['id']}/enabled",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert off.status_code == 200
    assert off.json()["data"]["enabled"] is False

    on = client.patch(
        f"/api/v1/tools/{tool['id']}/enabled",
        json={"enabled": True},
        headers=auth_headers,
    )
    assert on.status_code == 200
    assert on.json()["data"]["enabled"] is True

    missing = client.patch(
        "/api/v1/tools/99999/enabled",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_tool_test_calls_upstream_and_marks_ok(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk_live_test")
    tool = _tool(client, auth_headers, "douyin")
    calls = []

    def fake_probe(base_url, api_key, endpoint, keyword_param, extra=None):
        calls.append((base_url, api_key, endpoint, keyword_param, extra))
        return ProbeResult("ok", "连接正常")

    monkeypatch.setattr("app.routers.tools.probe_search", fake_probe)
    response = client.post(f"/api/v1/tools/{tool['id']}/test", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "连接正常"
    assert body["data"]["status"] == "ok"
    assert body["data"]["success"] == 100
    assert body["data"]["lastRun"] is not None
    # @doc REQ-012 R4：密钥不出现在响应里
    assert "tk_live_test" not in response.text
    # @doc REQ-012 R1：基址取工具配置，端点与关键词参数名取渠道目录
    assert calls == [
        ("https://api.tikhub.io", "tk_live_test", ENDPOINTS["douyin"], "keyword", None)
    ]

    missing = client.post("/api/v1/tools/99999/test", headers=auth_headers)
    assert missing.status_code == 404


def test_tool_test_passes_channel_probe_params(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk_live_test")
    calls = []

    def fake_probe(base_url, api_key, endpoint, keyword_param, extra=None):
        calls.append((endpoint, keyword_param, extra))
        return ProbeResult("ok", "连接正常")

    monkeypatch.setattr("app.routers.tools.probe_search", fake_probe)
    for platform, keyword_param, extra in (
        ("bili", "keyword", {"order": "totalrank", "page": 1, "page_size": 1}),
        ("weibo", "q", None),
        ("zhihu", "keyword", {"limit": "1"}),
        ("xhs", "keyword", {
            "page": 1, "sort_type": "general", "note_type": "不限",
            "time_filter": "不限", "source": "explore_feed", "ai_mode": 0,
        }),
        ("wx", "keyword", {
            "business_type": "article", "sort": 0, "publish_time": 0,
            "offset": 0, "cursor": None, "raw": False,
        }),
    ):
        tool = _tool(client, auth_headers, platform)
        response = client.post(f"/api/v1/tools/{tool['id']}/test", headers=auth_headers)
        assert response.status_code == 200
        assert calls[-1] == (ENDPOINTS[platform], keyword_param, extra)


def test_tool_test_maps_warn_and_down(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk_live_test")
    tool = _tool(client, auth_headers, "zhihu")

    for status, message in (("warn", "上游限流（429）"), ("down", "连接超时")):
        monkeypatch.setattr(
            "app.routers.tools.probe_search",
            lambda *args, _status=status, _message=message: ProbeResult(_status, _message),
        )
        response = client.post(f"/api/v1/tools/{tool['id']}/test", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["message"] == message
        data = response.json()["data"]
        assert data["status"] == status
        assert data["success"] == 0
        # @doc REQ-012 R2：非 ok 不刷新最近运行
        assert data["lastRun"] == tool["lastRun"]


def test_tool_test_connection_reports_unconfigured_key(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "")
    tool = _tool(client, auth_headers, "douyin")

    def boom(*args, **kwargs):
        raise AssertionError("缺密钥时不应发起上游请求")

    monkeypatch.setattr("app.routers.tools.probe_search", boom)
    response = client.post(f"/api/v1/tools/{tool['id']}/test", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "未配置"
    assert body["data"]["status"] == "down"
    assert body["data"]["success"] == 0
    assert body["data"]["lastRun"] is None


def test_tool_test_without_search_endpoint(client, auth_headers, db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk_live_test")
    tool = _tool(client, auth_headers, "douyin")
    record = db.get(Tool, tool["id"])
    record.platform = "toutiao"
    record.config = {key: value for key, value in record.config.items() if key != "endpoints"}
    db.commit()

    response = client.post(f"/api/v1/tools/{tool['id']}/test", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["message"] == "该工具未配置搜索端点"


class _FakeResponse:
    def __init__(self, status_code: int, payload: object):
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


def test_probe_search_sends_minimal_search_request(monkeypatch):
    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, timeout=None):
        captured.update(
            method=method, url=url, headers=headers, params=params, json=json, timeout=timeout
        )
        return _FakeResponse(200, {"code": 200, "data": {}})

    monkeypatch.setattr("app.core.tikhub.httpx.request", fake_request)
    result = probe_search(
        "https://api.tikhub.io",
        "tk_live_test",
        ENDPOINTS["bili"],
        "keyword",
        {"order": "totalrank", "page": 1, "page_size": 1},
    )
    assert result.status == "ok"
    assert result.ok is True
    assert result.message == "连接正常"
    assert captured["method"] == "GET"
    assert captured["url"] == "https://api.tikhub.io/api/v1/bilibili/web/fetch_general_search"
    assert captured["headers"] == {"Authorization": "Bearer tk_live_test"}
    assert captured["params"] == {
        "keyword": "测试",
        "order": "totalrank",
        "page": 1,
        "page_size": 1,
    }
    assert captured["json"] is None
    assert captured["timeout"] == 30.0

    probe_search("https://api.tikhub.io/", "tk_live_test", ENDPOINTS["wx"], "keyword")
    assert captured["method"] == "POST"
    assert captured["url"] == "https://api.tikhub.io/api/v1/wechat_search/v2/fetch_search"
    assert captured["json"] == {"keyword": "测试"}
    assert captured["params"] is None


def test_probe_search_maps_error_responses(monkeypatch):
    def responder(status_code: int, payload: object):
        return lambda *args, **kwargs: _FakeResponse(status_code, payload)

    def probe() -> ProbeResult:
        return probe_search("https://api.tikhub.io", "tk_live_test", ENDPOINTS["xhs"], "keyword")

    monkeypatch.setattr(
        "app.core.tikhub.httpx.request", responder(401, {"detail": "Invalid token"})
    )
    denied = probe()
    assert denied.status == "down"
    assert denied.ok is False
    assert "401" in denied.message
    assert "Invalid token" in denied.message

    monkeypatch.setattr("app.core.tikhub.httpx.request", responder(429, {}))
    limited = probe()
    assert limited.status == "warn"
    assert limited.message == "上游限流（429）"

    monkeypatch.setattr("app.core.tikhub.httpx.request", responder(500, "not json"))
    failed = probe()
    assert failed.status == "down"
    assert failed.message == "上游返回 500"

    monkeypatch.setattr(
        "app.core.tikhub.httpx.request",
        responder(200, {"code": 400, "message_zh": "关键词不能为空"}),
    )
    business = probe()
    assert business.status == "down"
    assert business.message == "上游返回业务码 400：关键词不能为空"

    # @doc REQ-012 R4：错误信息嵌在 detail 里时取其中的可读文案
    monkeypatch.setattr(
        "app.core.tikhub.httpx.request",
        responder(400, {"detail": {"code": 400, "request_id": "abc", "message": "Request failed"}}),
    )
    assert probe().message == "上游返回 400：Request failed"

    # @doc REQ-012 R4：上游错误信息不是字符串时退化为紧凑 JSON，同样截断到 120 字
    monkeypatch.setattr(
        "app.core.tikhub.httpx.request", responder(400, {"detail": [{"msg": "field required"}]})
    )
    assert probe().message == '上游返回 400：[{"msg": "field required"}]'

    # @doc REQ-012 R4：上游错误信息截断到 120 字
    monkeypatch.setattr("app.core.tikhub.httpx.request", responder(400, {"detail": "x" * 200}))
    assert probe().message == "上游返回 400：" + "x" * 120

    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr("app.core.tikhub.httpx.request", timeout)
    assert probe().message == "连接超时"

    def invalid_url(*args, **kwargs):
        raise httpx.InvalidURL("bad url")

    monkeypatch.setattr("app.core.tikhub.httpx.request", invalid_url)
    assert probe().message == "接口地址无效"


def test_recovered_tool_probes_send_defaults_without_changing_config(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk_live_test")
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return _FakeResponse(200, {"code": 200, "data": {}})

    monkeypatch.setattr("app.core.tikhub.httpx.request", fake_request)
    expected = {
        "xhs": {"keyword": "测试", "page": 1, "sort_type": "general", "note_type": "不限",
                "time_filter": "不限", "source": "explore_feed", "ai_mode": 0},
        "wx": {"keyword": "测试", "business_type": "article", "sort": 0, "publish_time": 0,
               "offset": 0, "cursor": None, "raw": False},
    }
    for platform in ("xhs", "wx"):
        before = _tool(client, auth_headers, platform)
        response = client.post(f"/api/v1/tools/{before['id']}/test", headers=auth_headers)
        assert response.status_code == 200
        after = _tool(client, auth_headers, platform)
        assert after["status"] == "ok" and after["success"] == 100
        assert after["config"] == before["config"]
        assert after["calls"] == before["calls"]
        assert after["enabled"] == before["enabled"]
        assert "tk_live_test" not in response.text
        method, url, kwargs = calls[-1]
        expected_method, path = ENDPOINTS[platform].split(" ", 1)
        assert method == expected_method
        assert url == f"https://api.tikhub.io{path}"
        assert kwargs["params" if method == "GET" else "json"] == expected[platform]
        assert ("json" if method == "GET" else "params") not in kwargs
        assert kwargs["headers"] == {"Authorization": "Bearer tk_live_test"}
        assert kwargs["timeout"] == 30.0
