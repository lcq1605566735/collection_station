import httpx
from sqlalchemy import select

from app.core.llm import ProbeResult, chat_url, probe_chat
from app.core.screening import DEFAULT_PROMPT, MAX_PROMPT_CHARS, prompt_version
from app.core.security import decrypt_secret, encrypt_secret
from app.models.model import DEFAULT_BREAKDOWN_PROMPT, Model, load_breakdown_setting

MODEL_FIELDS = {
    "id",
    "name",
    "vendor",
    "kind",
    "baseUrl",
    "key",
    "modelName",
    "status",
    "success",
    "calls",
    "lastRun",
    "enabled",
    "purpose",
    "systemPrompt",
    "params",
}
MODEL_NAMES = [
    "glint-gpt-4-ai",
    "glint-claude-review",
    "glint-qwen-local",
]


def _models(client, headers):
    response = client.get("/api/v1/models", headers=headers)
    assert response.status_code == 200
    return response.json()["data"]


def _model(client, headers, name):
    return next(model for model in _models(client, headers) if model["name"] == name)


def _enabled_flags(client, headers):
    return [model["enabled"] for model in _models(client, headers)]


def test_list_models_requires_token(client):
    assert client.get("/api/v1/models").status_code == 401


def test_list_models_forbidden_without_perm(client, viewer_headers):
    response = client.get("/api/v1/models", headers=viewer_headers)
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_list_models_returns_seeded_models(client, auth_headers):
    models = _models(client, auth_headers)
    assert [model["name"] for model in models] == MODEL_NAMES
    for model in models:
        assert set(model) == MODEL_FIELDS
        assert isinstance(model["success"], int)
    # 初始只有第一个模型启用
    assert _enabled_flags(client, auth_headers) == [True, False, False]

    first = models[0]
    assert first["key"] == "sk-proj••••••••••a1f3"
    assert first["baseUrl"] == "https://api.openai.com/v1/chat/completions"
    assert first["modelName"] == "gpt-4o-mini"
    assert first["params"] == {"temperature": 0.3, "maxTokens": 320}
    assert models[2]["key"] == "—"
    assert models[2]["status"] == "offline"
    assert models[2]["success"] == 0
    assert models[2]["lastRun"] is None


def test_enable_model_disables_all_others(client, auth_headers):
    target = _model(client, auth_headers, "glint-claude-review")

    response = client.put(f"/api/v1/models/{target['id']}/enabled", headers=auth_headers)
    assert response.status_code == 200
    states = {model["name"]: model["enabled"] for model in response.json()["data"]}
    assert states == {
        "glint-gpt-4-ai": False,
        "glint-claude-review": True,
        "glint-qwen-local": False,
    }
    assert _enabled_flags(client, auth_headers) == [False, True, False]

    again = client.put(f"/api/v1/models/{target['id']}/enabled", headers=auth_headers)
    assert again.status_code == 200
    assert _enabled_flags(client, auth_headers) == [False, True, False]


def test_disable_last_enabled_model_returns_409(client, auth_headers):
    current = _model(client, auth_headers, "glint-gpt-4-ai")

    response = client.put(
        f"/api/v1/models/{current['id']}/enabled",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] != 0
    assert _enabled_flags(client, auth_headers) == [True, False, False]


def test_disable_model_that_is_not_enabled(client, auth_headers):
    target = _model(client, auth_headers, "glint-qwen-local")

    response = client.put(
        f"/api/v1/models/{target['id']}/enabled",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert _enabled_flags(client, auth_headers) == [True, False, False]

    missing = client.put("/api/v1/models/99999/enabled", headers=auth_headers)
    assert missing.status_code == 404


def test_set_model_enabled_requires_perm(client, viewer_headers):
    response = client.put("/api/v1/models/1/enabled", headers=viewer_headers)
    assert response.status_code == 403


def test_delete_disabled_model_keeps_enabled_one(client, auth_headers):
    target = _model(client, auth_headers, "glint-claude-review")

    response = client.delete(f"/api/v1/models/{target['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] is True
    assert [model["name"] for model in _models(client, auth_headers)] == [
        "glint-gpt-4-ai",
        "glint-qwen-local",
    ]
    assert _enabled_flags(client, auth_headers) == [True, False]


def test_delete_enabled_model_is_rejected(client, auth_headers):
    current = _model(client, auth_headers, "glint-gpt-4-ai")

    response = client.delete(f"/api/v1/models/{current['id']}", headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["message"] == "AI 初筛正在使用该模型，请先切换初筛模型"
    assert [model["name"] for model in _models(client, auth_headers)] == MODEL_NAMES
    assert _enabled_flags(client, auth_headers) == [True, False, False]


def test_delete_last_model_is_rejected(client, auth_headers):
    for name in ("glint-claude-review", "glint-qwen-local"):
        target = _model(client, auth_headers, name)
        response = client.delete(f"/api/v1/models/{target['id']}", headers=auth_headers)
        assert response.status_code == 200

    remaining = _models(client, auth_headers)
    assert [model["name"] for model in remaining] == ["glint-gpt-4-ai"]

    response = client.delete(f"/api/v1/models/{remaining[0]['id']}", headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["message"] == "至少保留一个模型"
    assert [model["name"] for model in _models(client, auth_headers)] == ["glint-gpt-4-ai"]

    missing = client.delete("/api/v1/models/99999", headers=auth_headers)
    assert missing.status_code == 404


def test_update_model_config(client, auth_headers):
    target = _model(client, auth_headers, "glint-gpt-4-ai")

    response = client.patch(
        f"/api/v1/models/{target['id']}",
        json={
            "kind": "human-assist",
            "systemPrompt": "新的提示词",
            "params": {"temperature": 0.5, "maxTokens": 256},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == MODEL_FIELDS
    assert data["kind"] == "human-assist"
    assert data["systemPrompt"] == "新的提示词"
    assert data["params"] == {"temperature": 0.5, "maxTokens": 256}

    saved = _model(client, auth_headers, "glint-gpt-4-ai")
    assert saved["kind"] == "human-assist"
    assert saved["params"] == {"temperature": 0.5, "maxTokens": 256}


def test_vector_kind_and_dimensions_are_rejected(client, auth_headers):
    target = _model(client, auth_headers, "glint-gpt-4-ai")

    rejected = client.patch(
        f"/api/v1/models/{target['id']}",
        json={"kind": "vector"},
        headers=auth_headers,
    )
    assert rejected.status_code == 400
    assert rejected.json()["code"] != 0

    ignored = client.patch(
        f"/api/v1/models/{target['id']}",
        json={"params": {"dimensions": 1024}},
        headers=auth_headers,
    )
    assert ignored.status_code == 200
    assert ignored.json()["data"]["params"] == {"temperature": 0.3, "maxTokens": 320}

    created = client.post(
        "/api/v1/models",
        json={"name": "glint-vector", "kind": "vector"},
        headers=auth_headers,
    )
    assert created.status_code == 400
    assert [model["name"] for model in _models(client, auth_headers)] == MODEL_NAMES


def test_update_model_rejects_unknown_kind_and_missing_model(client, auth_headers):
    target = _model(client, auth_headers, "glint-gpt-4-ai")

    bad_kind = client.patch(
        f"/api/v1/models/{target['id']}",
        json={"kind": "robot"},
        headers=auth_headers,
    )
    assert bad_kind.status_code == 400
    assert bad_kind.json()["code"] != 0

    missing = client.patch(
        "/api/v1/models/99999",
        json={"kind": "human-assist"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_model_test_calls_upstream_and_marks_ok(client, auth_headers, monkeypatch):
    plain = "sk-or-v1-abcdef1234567890"
    created = client.post(
        "/api/v1/models",
        json={
            "name": "glint-minimax",
            "vendor": "OpenRouter",
            "baseUrl": "https://openrouter.ai/api/v1",
            "key": plain,
            "modelName": "minimax/minimax-m4",
        },
        headers=auth_headers,
    )
    assert created.status_code == 200
    target = created.json()["data"]

    calls = []

    def fake_probe(base_url, api_key, model_name):
        calls.append((base_url, api_key, model_name))
        return ProbeResult("ok", "连接正常")

    monkeypatch.setattr("app.routers.models.probe_chat", fake_probe)
    response = client.post(f"/api/v1/models/{target['id']}/test", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "连接正常"
    assert body["data"]["status"] == "ok"
    assert body["data"]["success"] == 100
    assert body["data"]["lastRun"] is not None
    assert plain not in response.text
    assert calls == [("https://openrouter.ai/api/v1", plain, "minimax/minimax-m4")]

    missing = client.post("/api/v1/models/99999/test", headers=auth_headers)
    assert missing.status_code == 404


def test_model_test_maps_warn_and_offline(client, auth_headers, monkeypatch):
    target = _model(client, auth_headers, "glint-claude-review")

    for status, message in (("warn", "上游限流（429）"), ("offline", "连接超时")):
        monkeypatch.setattr(
            "app.routers.models.probe_chat",
            lambda *args, _status=status, _message=message: ProbeResult(_status, _message),
        )
        response = client.post(f"/api/v1/models/{target['id']}/test", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["message"] == message
        data = response.json()["data"]
        assert data["status"] == status
        assert data["success"] == 0
        assert data["lastRun"] == target["lastRun"]


def test_model_test_without_config_skips_upstream(client, auth_headers, monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("缺配置时不应发起上游请求")

    monkeypatch.setattr("app.routers.models.probe_chat", boom)

    # 夹具里的密钥是占位符「—」，按未配置处理
    placeholder = _model(client, auth_headers, "glint-qwen-local")
    response = client.post(f"/api/v1/models/{placeholder['id']}/test", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "未配置接口地址、密钥或上游模型名"
    assert response.json()["data"]["status"] == "offline"
    assert response.json()["data"]["success"] == 0
    assert response.json()["data"]["lastRun"] is None

    empty = client.post(
        "/api/v1/models",
        json={"name": "glint-empty"},
        headers=auth_headers,
    )
    assert empty.status_code == 200
    response = client.post(
        f"/api/v1/models/{empty.json()['data']['id']}/test",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "未配置接口地址、密钥或上游模型名"
    assert response.json()["data"]["status"] == "offline"


def test_chat_url_appends_only_when_needed():
    assert chat_url("https://openrouter.ai/api/v1") == "https://openrouter.ai/api/v1/chat/completions"
    assert chat_url("https://openrouter.ai/api/v1/") == "https://openrouter.ai/api/v1/chat/completions"
    assert (
        chat_url("https://api.openai.com/v1/chat/completions")
        == "https://api.openai.com/v1/chat/completions"
    )


class _FakeResponse:
    def __init__(self, status_code: int, payload: object):
        self.status_code = status_code
        self._payload = payload

    def json(self) -> object:
        return self._payload


def test_probe_chat_sends_openrouter_style_request(monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(url=url, headers=headers, json=json, timeout=timeout)
        return _FakeResponse(200, {"choices": []})

    monkeypatch.setattr("app.core.llm.httpx.post", fake_post)
    result = probe_chat("https://openrouter.ai/api/v1", "sk-or-test", "minimax/minimax-m4")

    assert result.status == "ok"
    assert result.ok is True
    assert result.message == "连接正常"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-or-test"
    assert captured["headers"]["Content-Type"] == "application/json"
    assert captured["headers"]["HTTP-Referer"] == "https://glint.studio"
    assert captured["headers"]["X-OpenRouter-Title"] == "GLINT"
    assert captured["json"] == {
        "model": "minimax/minimax-m4",
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
    }


def test_probe_chat_maps_error_responses(monkeypatch):
    def responder(status_code: int, payload: object):
        return lambda *args, **kwargs: _FakeResponse(status_code, payload)

    monkeypatch.setattr(
        "app.core.llm.httpx.post",
        responder(401, {"error": {"message": "No auth credentials found"}}),
    )
    denied = probe_chat("https://openrouter.ai/api/v1", "bad-key", "minimax/minimax-m4")
    assert denied.status == "offline"
    assert denied.ok is False
    assert "401" in denied.message
    assert "No auth credentials found" in denied.message

    monkeypatch.setattr("app.core.llm.httpx.post", responder(429, {}))
    limited = probe_chat("https://openrouter.ai/api/v1", "sk-or-test", "minimax/minimax-m4")
    assert limited.status == "warn"
    assert limited.message == "上游限流（429）"

    monkeypatch.setattr("app.core.llm.httpx.post", responder(500, "not json"))
    failed = probe_chat("https://openrouter.ai/api/v1", "sk-or-test", "minimax/minimax-m4")
    assert failed.status == "offline"
    assert failed.message == "上游返回 500"

    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr("app.core.llm.httpx.post", timeout)
    timed_out = probe_chat("https://openrouter.ai/api/v1", "sk-or-test", "minimax/minimax-m4")
    assert timed_out.status == "offline"
    assert timed_out.message == "连接超时"

    def invalid_url(*args, **kwargs):
        raise httpx.InvalidURL("bad url")

    monkeypatch.setattr("app.core.llm.httpx.post", invalid_url)
    invalid = probe_chat("not-a-url", "sk-or-test", "minimax/minimax-m4")
    assert invalid.status == "offline"
    assert invalid.message == "接口地址无效"


def test_create_model_returns_masked_key(client, auth_headers):
    response = client.post(
        "/api/v1/models",
        json={
            "name": "glint-deepseek",
            "vendor": "DeepSeek",
            "kind": "ai-screen",
            "baseUrl": "https://api.deepseek.com/v1/chat/completions",
            "key": "sk-deepseek-abcdefghij1234",
            "modelName": "deepseek-chat",
            "purpose": "AI 初筛",
            "systemPrompt": "你是初筛助手",
            "params": {"temperature": 0.2, "maxTokens": 512},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == MODEL_FIELDS
    assert data["name"] == "glint-deepseek"
    assert data["vendor"] == "DeepSeek"
    assert data["modelName"] == "deepseek-chat"
    assert data["purpose"] == "AI 初筛"
    assert data["systemPrompt"] == "你是初筛助手"
    assert data["params"] == {"temperature": 0.2, "maxTokens": 512}
    assert data["enabled"] is False
    assert data["key"] == "sk-dee••••••1234"
    assert "sk-deepseek-abcdefghij1234" not in response.text

    assert [model["name"] for model in _models(client, auth_headers)] == MODEL_NAMES + ["glint-deepseek"]
    assert _enabled_flags(client, auth_headers) == [True, False, False, False]


def test_create_model_rejects_blank_name_and_bad_kind(client, auth_headers):
    blank = client.post("/api/v1/models", json={"name": "   "}, headers=auth_headers)
    assert blank.status_code == 400
    assert blank.json()["code"] != 0

    bad_kind = client.post(
        "/api/v1/models",
        json={"name": "glint-x", "kind": "robot"},
        headers=auth_headers,
    )
    assert bad_kind.status_code == 400

    assert [model["name"] for model in _models(client, auth_headers)] == MODEL_NAMES


def test_create_model_requires_perm(client, viewer_headers):
    response = client.post("/api/v1/models", json={"name": "glint-x"}, headers=viewer_headers)
    assert response.status_code == 403


def test_edit_model_updates_info_and_replaces_key(client, auth_headers):
    target = _model(client, auth_headers, "glint-qwen-local")

    response = client.put(
        f"/api/v1/models/{target['id']}",
        json={
            "name": "glint-qwen-pro",
            "vendor": "阿里云",
            "kind": "human-assist",
            "baseUrl": "https://dashscope.aliyuncs.com/v1/chat/completions",
            "modelName": "qwen-max",
            "purpose": "复筛辅助",
            "systemPrompt": "新提示词",
            "key": "sk-qwen-abcdefghij5678",
            "params": {"temperature": 0.4, "maxTokens": 800},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == MODEL_FIELDS
    assert data["name"] == "glint-qwen-pro"
    assert data["vendor"] == "阿里云"
    assert data["kind"] == "human-assist"
    assert data["baseUrl"] == "https://dashscope.aliyuncs.com/v1/chat/completions"
    assert data["modelName"] == "qwen-max"
    assert data["purpose"] == "复筛辅助"
    assert data["systemPrompt"] == "新提示词"
    assert data["key"] == "sk-qwe••••••5678"
    assert "sk-qwen-abcdefghij5678" not in response.text

    saved = _model(client, auth_headers, "glint-qwen-pro")
    assert saved["params"] == {"temperature": 0.4, "maxTokens": 800}
    assert saved["enabled"] is False
    assert saved["status"] == "offline"


def test_edit_model_keeps_key_when_blank(client, auth_headers):
    target = _model(client, auth_headers, "glint-gpt-4-ai")

    response = client.put(
        f"/api/v1/models/{target['id']}",
        json={"name": "glint-gpt-4-ai", "key": ""},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["key"] == target["key"]


def test_edit_model_rejects_blank_name_bad_kind_and_missing(client, auth_headers):
    target = _model(client, auth_headers, "glint-gpt-4-ai")

    blank = client.put(
        f"/api/v1/models/{target['id']}",
        json={"name": "  "},
        headers=auth_headers,
    )
    assert blank.status_code == 400

    bad_kind = client.put(
        f"/api/v1/models/{target['id']}",
        json={"kind": "robot"},
        headers=auth_headers,
    )
    assert bad_kind.status_code == 400

    missing = client.put("/api/v1/models/99999", json={"name": "glint-x"}, headers=auth_headers)
    assert missing.status_code == 404

    assert [model["name"] for model in _models(client, auth_headers)] == MODEL_NAMES


def test_edit_model_requires_perm(client, viewer_headers):
    response = client.put("/api/v1/models/1", json={"name": "glint-x"}, headers=viewer_headers)
    assert response.status_code == 403


def test_get_screen_prompt_returns_builtin_by_default(client, auth_headers):
    response = client.get("/api/v1/models/screen-prompt", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {"systemPrompt", "isDefault", "promptVersion"}
    assert data["isDefault"] is True
    assert data["systemPrompt"] == DEFAULT_PROMPT
    assert data["promptVersion"] == prompt_version(DEFAULT_PROMPT)


def test_save_screen_prompt_is_independent_from_model_switch(client, auth_headers):
    # @doc REQ-022：保存提示词不动启用状态，切换启用模型不动提示词
    saved = client.put(
        "/api/v1/models/screen-prompt",
        json={"systemPrompt": "  新的初筛提示词  "},
        headers=auth_headers,
    )
    assert saved.status_code == 200
    assert saved.json()["data"]["systemPrompt"] == "新的初筛提示词"
    assert saved.json()["data"]["isDefault"] is False
    assert saved.json()["data"]["promptVersion"] == prompt_version("新的初筛提示词")
    assert _enabled_flags(client, auth_headers) == [True, False, False]

    other = _model(client, auth_headers, "glint-claude-review")
    switched = client.put(f"/api/v1/models/{other['id']}/enabled", headers=auth_headers)
    assert switched.status_code == 200
    assert _enabled_flags(client, auth_headers) == [False, True, False]

    current = client.get("/api/v1/models/screen-prompt", headers=auth_headers).json()["data"]
    assert current["systemPrompt"] == "新的初筛提示词"
    assert _model(client, auth_headers, "glint-claude-review")["systemPrompt"] != current["systemPrompt"]


def test_save_screen_prompt_blank_restores_builtin(client, auth_headers):
    client.put(
        "/api/v1/models/screen-prompt",
        json={"systemPrompt": "临时提示词"},
        headers=auth_headers,
    )
    restored = client.put(
        "/api/v1/models/screen-prompt",
        json={"systemPrompt": "   "},
        headers=auth_headers,
    )
    assert restored.status_code == 200
    assert restored.json()["data"]["isDefault"] is True
    assert restored.json()["data"]["systemPrompt"] == DEFAULT_PROMPT

    current = client.get("/api/v1/models/screen-prompt", headers=auth_headers).json()["data"]
    assert current["systemPrompt"] == DEFAULT_PROMPT
    assert current["promptVersion"] == prompt_version(DEFAULT_PROMPT)


def test_save_screen_prompt_rejects_too_long(client, auth_headers):
    too_long = client.put(
        "/api/v1/models/screen-prompt",
        json={"systemPrompt": "字" * (MAX_PROMPT_CHARS + 1)},
        headers=auth_headers,
    )
    assert too_long.status_code == 400
    assert too_long.json()["code"] != 0
    assert client.get("/api/v1/models/screen-prompt", headers=auth_headers).json()["data"]["isDefault"] is True


def test_screen_prompt_requires_token_and_perm(client, viewer_headers):
    assert client.get("/api/v1/models/screen-prompt").status_code == 401
    assert client.get("/api/v1/models/screen-prompt", headers=viewer_headers).status_code == 403
    saving = client.put(
        "/api/v1/models/screen-prompt",
        json={"systemPrompt": "越权提示词"},
        headers=viewer_headers,
    )
    assert saving.status_code == 403


def test_breakdown_model_and_prompt_are_independent(client, auth_headers, db):
    path = "/api/v1/models/breakdown-setting"
    first, second, _ = [m["id"] for m in _models(client, auth_headers)]
    default = client.get(path, headers=auth_headers).json()["data"]
    assert default["modelId"] is None and default["isDefault"]
    assert default["systemPrompt"] == DEFAULT_BREAKDOWN_PROMPT
    for field in ("topic", "hook", "structure", "spread", "conversion", "data", "first3", "density",
                  "emotion", "editing", "audiovisual", "persona", "ending", "segments", "headline",
                  "layout", "images", "value", "search", "comments"):
        assert f'"{field}"' in default["systemPrompt"]

    def save(**body):
        response = client.put(path, headers=auth_headers, json=body)
        assert response.status_code == 200
        return response.json()["data"]

    saved = save(systemPrompt="  拆解专用  ")
    assert not saved["isDefault"] and saved["modelId"] is None
    for model_id in (first, second):
        assert save(modelId=model_id)["systemPrompt"] == "拆解专用"
    assert _enabled_flags(client, auth_headers) == [True, False, False]
    assert client.get("/api/v1/models/screen-prompt", headers=auth_headers).json()["data"]["systemPrompt"] == DEFAULT_PROMPT
    model, prompt = load_breakdown_setting(db)
    assert model.id == second and prompt == "拆解专用"
    assert client.delete(f"/api/v1/models/{second}", headers=auth_headers).status_code == 409
    assert save(systemPrompt=" ") == {**default, "modelId": second}
    assert save(modelId=None) == default
    assert client.delete(f"/api/v1/models/{second}", headers=auth_headers).status_code == 200


def test_breakdown_setting_rejects_invalid_or_unauthorized_changes(client, auth_headers, viewer_headers):
    path = "/api/v1/models/breakdown-setting"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=viewer_headers).status_code == 403
    assert client.put(path, headers=viewer_headers, json={"modelId": None}).status_code == 403
    assert client.put(path, headers=auth_headers, json={"modelId": 99999}).status_code == 404
    body = {"systemPrompt": "x" * (MAX_PROMPT_CHARS + 1)}
    assert client.put(path, headers=auth_headers, json=body).status_code == 400


def test_encrypt_decrypt_roundtrip():
    assert encrypt_secret(None) is None
    assert decrypt_secret(None) is None
    assert decrypt_secret(encrypt_secret("sk-roundtrip-0123456789")) == "sk-roundtrip-0123456789"


def test_seeded_model_keys_are_encrypted_at_rest(db):
    record = db.scalar(select(Model).where(Model.name == "glint-gpt-4-ai"))
    assert record.api_key != "sk-proj••••••••••a1f3"
    assert decrypt_secret(record.api_key) == "sk-proj••••••••••a1f3"


def test_created_model_key_is_encrypted_at_rest(client, auth_headers, db):
    plain = "sk-deepseek-abcdefghij1234"
    response = client.post(
        "/api/v1/models",
        json={"name": "glint-deepseek", "key": plain},
        headers=auth_headers,
    )
    assert response.status_code == 200

    record = db.scalar(select(Model).where(Model.name == "glint-deepseek"))
    assert plain not in record.api_key
    assert decrypt_secret(record.api_key) == plain


def test_edited_model_key_is_encrypted_at_rest(client, auth_headers, db):
    target = _model(client, auth_headers, "glint-qwen-local")
    plain = "sk-qwen-abcdefghij5678"
    response = client.put(
        f"/api/v1/models/{target['id']}",
        json={"key": plain},
        headers=auth_headers,
    )
    assert response.status_code == 200

    db.expire_all()
    record = db.get(Model, target["id"])
    assert plain not in record.api_key
    assert decrypt_secret(record.api_key) == plain
