import pytest
from sqlalchemy import select

from app.core import search_catalog
from app.core.collector import build_params, url_hash
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.material import Material
from app.models.model import Model
from app.models.review import ReviewItem
from app.models.tool import Tool

CHANNEL_FIELDS = {
    "platform",
    "name",
    "endpoint",
    "keywordParam",
    "pagination",
    "contentTypes",
}
CONDITION_KEYS = ["keyword", "sort", "publishTime", "contentType", "duration", "pageSize"]
BATCH_FIELDS = {
    "id",
    "name",
    "platform",
    "type",
    "mode",
    "tool",
    "toolName",
    "endpoint",
    "status",
    "collected",
    "total",
    "startedAt",
    "finishedAt",
    "createdAt",
    "duration",
    "owner",
    "filters",
    "aiModel",
    "promptVersion",
    "presetId",
    "error",
    "diagnostics",
}
CHANNELS = ["douyin", "xhs", "bili", "weibo", "wx", "zhihu"]


@pytest.fixture()
def number_range_channel(monkeypatch):
    platform = "test_range"
    monkeypatch.setitem(search_catalog.CHANNELS, platform, {
        "keywordParam": "keyword",
        "conditions": {
            "keyword": {"param": "keyword"},
            "duration": {
                "param": "lower_bound / upper_bound",
                "type": "numberrange",
                "unit": "秒",
            },
        },
    })
    return platform


def _schema(client, headers, platform=None):
    response = client.get(
        "/api/v1/collect/schema",
        headers=headers,
        params={"platform": platform} if platform else None,
    )
    assert response.status_code == 200
    return response.json()["data"]


def _conditions(client, headers, platform):
    return {item["key"]: item for item in _schema(client, headers, platform)["conditions"]}


def _tool(client, headers, platform):
    response = client.get(
        "/api/v1/tools", headers=headers, params={"platform": platform, "kind": "api"}
    )
    assert response.status_code == 200
    matched = response.json()["data"]
    assert len(matched) == 1, platform
    return matched[0]


def _create(client, headers, **payload):
    return client.post("/api/v1/collect/batches", json=payload, headers=headers)


def test_schema_requires_token(client):
    assert client.get("/api/v1/collect/schema").status_code == 401


def test_schema_forbidden_without_perm(client, viewer_headers):
    response = client.get("/api/v1/collect/schema", headers=viewer_headers)
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_schema_lists_bindable_channels(client, auth_headers):
    data = _schema(client, auth_headers)
    channels = data["channels"]
    assert [item["platform"] for item in channels] == CHANNELS
    for item in channels:
        assert set(item) == CHANNEL_FIELDS
        assert item["endpoint"]
        assert item["keywordParam"]
        assert item["pagination"]

    douyin = next(item for item in channels if item["platform"] == "douyin")
    assert douyin["name"] == "抖音"
    assert douyin["contentTypes"] == [
        {"value": "article", "label": "文章"},
    ]
    wx = next(item for item in channels if item["platform"] == "wx")
    assert wx["contentTypes"] == [{"value": "article", "label": "文章"}]


def test_schema_lists_all_conditions_and_disables_unsupported(client, auth_headers):
    conditions = _schema(client, auth_headers, "weibo")["conditions"]
    # @doc REQ-008 R4：6 项统一条件全部列出，顺序固定
    assert [item["key"] for item in conditions] == CONDITION_KEYS
    assert [item["label"] for item in conditions] == [
        "关键词",
        "排序",
        "发布时间",
        "内容垂类",
        "时长",
        "每页条数",
    ]
    for item in conditions:
        assert {"key", "label", "type", "required", "supported", "param", "options"} <= set(item)

    by_key = {item["key"]: item for item in conditions}
    # 微博接口没有排序、时长、每页条数
    assert {key for key, item in by_key.items() if item["supported"]} == {
        "keyword",
        "publishTime",
        "contentType",
    }
    for key in ("sort", "duration", "pageSize"):
        assert by_key[key]["param"] is None
        assert by_key[key]["options"] == []
    assert by_key["keyword"]["param"] == "q"
    assert by_key["publishTime"]["param"] == "timescope"
    assert by_key["publishTime"]["type"] == "daterange"
    assert by_key["contentType"]["param"] == "include_type"
    assert by_key["contentType"]["options"]


def test_schema_marks_required_conditions(client, auth_headers):
    by_key = _conditions(client, auth_headers, "bili")
    assert by_key["keyword"]["required"] is True
    assert by_key["sort"]["required"] is True
    assert by_key["pageSize"]["required"] is True
    assert by_key["pageSize"]["unit"] == "条"
    assert by_key["publishTime"]["required"] is False
    assert by_key["publishTime"]["type"] == "daterange"
    assert by_key["duration"]["supported"] is True
    assert by_key["contentType"]["supported"] is False


def test_schema_supports_generic_number_range(number_range_channel):
    by_key = {item["key"]: item for item in search_catalog.condition_specs(number_range_channel)}
    assert by_key["duration"]["type"] == "numberrange"
    assert by_key["duration"]["unit"] == "秒"
    assert by_key["duration"]["options"] == []
    for key in ("publishTime", "contentType", "pageSize"):
        assert by_key[key]["supported"] is False


@pytest.mark.parametrize("value,expected", [
    ({"min": 30}, {"min": 30}),
    ({"max": "90"}, {"max": 90}),
    ({"min": "0", "max": "90"}, {"min": 0, "max": 90}),
    ({"min": 30, "max": 30}, {"min": 30, "max": 30}),
    ({"min": "", "max": 90}, {"max": 90}),
])
def test_generic_number_range_validation_and_params(number_range_channel, value, expected):
    conds = search_catalog.validate_conds(number_range_channel, {"keyword": "  露营  ", "duration": value})
    assert conds == {"keyword": "露营", "duration": expected}
    params = {"keyword": "露营"}
    if "min" in expected:
        params["lower_bound"] = expected["min"]
    if "max" in expected:
        params["upper_bound"] = expected["max"]
    assert build_params(number_range_channel, conds, {}) == params


@pytest.mark.parametrize("value,message", [
    ({"min": 90, "max": 30}, "最小值不能大于最大值"),
    ({}, "至少填写最小值或最大值"),
    ({"min": -1}, "不能为负数"),
    ({"min": True}, "必须为整数"),
    ({"max": "1.5"}, "必须为整数"),
    (30, "需要最小值或最大值"),
])
def test_generic_number_range_rejects_invalid_values(number_range_channel, value, message):
    with pytest.raises(ValueError, match=message):
        search_catalog.validate_conds(number_range_channel, {"keyword": "露营", "duration": value})


def test_schema_wx_vertical_defaults_to_article(client, auth_headers):
    by_key = _conditions(client, auth_headers, "wx")
    assert by_key["contentType"]["param"] == "business_type"
    assert by_key["contentType"]["default"] == "article"


def test_schema_rejects_channel_without_search_endpoint(client, auth_headers):
    for platform in ("toutiao", "baidu", "google", "youtube", "xigua"):
        response = client.get(
            "/api/v1/collect/schema",
            headers=auth_headers,
            params={"platform": platform},
        )
        assert response.status_code == 400, platform
        assert response.json()["message"] == "该渠道没有关键词列表查询接口"


def test_create_batch_requires_token(client):
    assert client.post("/api/v1/collect/batches", json={}).status_code == 401


def test_create_batch_forbidden_without_perm(client, viewer_headers):
    response = _create(client, viewer_headers, channel="douyin", tool=1)
    assert response.status_code == 403


@pytest.mark.parametrize("limit,expected", [(None, 20), (1, 1), (200, 200), (201, 201), (500, 500)])
def test_create_batch_limit_default_and_advisory(client, auth_headers, db, limit, expected):
    tool = _tool(client, auth_headers, "douyin")
    payload = {"channel": "douyin", "tool": tool["id"], "conds": {"keyword": "露营"}}
    if limit is not None:
        payload["limit"] = limit
    response = _create(client, auth_headers, **payload)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == expected
    db.expire_all()
    assert db.get(CollectBatch, data["id"]).total == expected


def test_create_batch_default_keeps_existing_batch(client, auth_headers, db):
    tool = _tool(client, auth_headers, "douyin")
    payload = {"channel": "douyin", "tool": tool["id"], "conds": {"keyword": "露营"}}
    old_response = _create(client, auth_headers, **payload, limit=500)
    assert old_response.status_code == 200
    old_id = old_response.json()["data"]["id"]
    db.expire_all()
    record = db.get(CollectBatch, old_id)
    before = {column.name: getattr(record, column.name) for column in CollectBatch.__table__.columns}
    response = _create(client, auth_headers, **payload)
    assert response.status_code == 200
    assert response.json()["data"]["total"] == 20
    db.expire_all()
    record = db.get(CollectBatch, old_id)
    assert {column.name: getattr(record, column.name) for column in CollectBatch.__table__.columns} == before


@pytest.mark.parametrize("limit,status", [(-1, 400), (0, 400), (1.5, 422)])
def test_create_batch_limit_keeps_positive_integer_validation(client, auth_headers, limit, status):
    tool = _tool(client, auth_headers, "douyin")
    response = _create(
        client, auth_headers, channel="douyin", tool=tool["id"],
        conds={"keyword": "露营"}, limit=limit,
    )
    assert response.status_code == status


def test_create_batch_persists_record(client, auth_headers, db):
    tool = _tool(client, auth_headers, "douyin")
    response = _create(
        client,
        auth_headers,
        channel="douyin",
        tool=tool["id"],
        conds={
            "keyword": "  露营装备  ",
            "sort": "1",
            "publishTime": "7",
            "contentType": "1",
            "duration": "0-1",
        },
        limit=300,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "批次已创建并开始采集"
    data = body["data"]
    assert set(data) == BATCH_FIELDS
    assert data["platform"] == "douyin"
    assert data["mode"] == "api"
    assert data["tool"] == tool["id"]
    assert data["toolName"] == tool["name"]
    assert data["endpoint"] == "POST /api/v1/douyin/search/fetch_video_search_v1"
    assert data["name"] == "抖音 · 露营装备"
    assert data["owner"] == "林墨"
    assert data["aiModel"] == "glint-gpt-4-ai"
    assert data["startedAt"] is not None
    assert data["finishedAt"] is None
    assert data["duration"] is None
    assert data["promptVersion"] is None
    assert data["presetId"] is None
    assert data["error"] is None
    # @doc REQ-013 R7：批次建好立即在后台线程采集
    assert data["status"] == "running"
    assert data["collected"] == 0
    assert data["total"] == 300
    # @doc REQ-008 R8：内容类型取自工具
    assert data["type"] == "article"
    assert data["filters"] == {
        "keyword": "露营装备",
        "sort": "1",
        "publishTime": "7",
        "contentType": "1",
        "duration": "0-1",
    }

    db.expire_all()
    record = db.get(CollectBatch, data["id"])
    assert record is not None
    assert record.status == "running"
    assert record.content_type == "article"
    assert record.conds == data["filters"]


def test_batch_type_follows_tool_and_ignores_client_type(client, auth_headers):
    tool = _tool(client, auth_headers, "douyin")
    rebound = client.patch(
        f"/api/v1/tools/{tool['id']}",
        json={"contentType": "comment"},
        headers=auth_headers,
    )
    assert rebound.status_code == 400
    assert "评论采集尚未实现" in rebound.json()["message"]

    response = _create(
        client,
        auth_headers,
        channel="douyin",
        tool=tool["id"],
        conds={"keyword": "露营"},
        type="article",
    )
    assert response.status_code == 200
    assert response.json()["data"]["type"] == "article"


def test_create_batch_accepts_ranges(client, auth_headers):
    bili = _tool(client, auth_headers, "bili")
    response = _create(
        client,
        auth_headers,
        channel="bili",
        tool=bili["id"],
        conds={
            "keyword": "露营",
            "sort": "click",
            "publishTime": {"start": "2026-01-01", "end": "2026-01-31"},
            "duration": "1",
            "pageSize": "20",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["filters"] == {
        "keyword": "露营",
        "sort": "click",
        "publishTime": {"start": "2026-01-01", "end": "2026-01-31"},
        "duration": "1",
        "pageSize": 20,
    }

def test_create_batch_rejects_invalid_input(client, auth_headers):
    douyin = _tool(client, auth_headers, "douyin")
    xhs = _tool(client, auth_headers, "xhs")
    bili = _tool(client, auth_headers, "bili")
    base = {"channel": "douyin", "tool": douyin["id"], "conds": {"keyword": "露营"}}
    bili_base = {
        "channel": "bili",
        "tool": bili["id"],
        "conds": {"keyword": "露营", "sort": "click", "pageSize": 20},
    }
    cases = [
        ("渠道无关键词列表查询接口", {**base, "channel": "toutiao"}, 400),
        ("渠道已移除", {**base, "channel": "xigua"}, 400),
        ("采集方式非 api", {**base, "mode": "crawler"}, 400),
        ("条数上限非正", {**base, "limit": 0}, 400),
        ("工具不存在", {**base, "tool": 99999}, 404),
        ("工具未绑定该渠道", {**base, "tool": xhs["id"]}, 400),
        ("缺关键词", {**base, "conds": {}}, 400),
        ("关键词为空白", {**base, "conds": {"keyword": "   "}}, 400),
        ("渠道不支持的条件", {**base, "conds": {"keyword": "露营", "pageSize": 20}}, 400),
        ("未知条件", {**base, "conds": {"keyword": "露营", "region": "北京"}}, 400),
        ("枚举外取值", {**base, "conds": {"keyword": "露营", "sort": "9"}}, 400),
        ("B 站缺排序", {"channel": "bili", "tool": bili["id"], "conds": {"keyword": "露营", "pageSize": 20}}, 400),
        ("B 站缺每页条数", {"channel": "bili", "tool": bili["id"], "conds": {"keyword": "露营", "sort": "click"}}, 400),
        ("B 站每页条数非正", {**bili_base, "conds": {**bili_base["conds"], "pageSize": 0}}, 400),
        (
            "B 站日期倒置",
            {**bili_base, "conds": {**bili_base["conds"], "publishTime": {"start": "2026-02-01", "end": "2026-01-01"}}},
            400,
        ),
        (
            "B 站日期格式",
            {**bili_base, "conds": {**bili_base["conds"], "publishTime": {"start": "2026/01/01", "end": "2026-01-31"}}},
            400,
        ),
    ]
    for label, payload, status in cases:
        response = _create(client, auth_headers, **payload)
        assert response.status_code == status, label
        assert response.json()["code"] != 0, label


def test_create_batch_rejects_disabled_tool(client, auth_headers):
    tool = _tool(client, auth_headers, "xhs")
    disabled = client.patch(
        f"/api/v1/tools/{tool['id']}/enabled",
        json={"enabled": False},
        headers=auth_headers,
    )
    assert disabled.status_code == 200

    response = _create(
        client, auth_headers, channel="xhs", tool=tool["id"], conds={"keyword": "露营"}
    )
    assert response.status_code == 400
    assert response.json()["message"] == "工具已停用"


def test_create_batch_rejects_tool_without_content_type(client, auth_headers, db):
    tool = _tool(client, auth_headers, "zhihu")
    record = db.get(Tool, tool["id"])
    record.content_type = None
    db.commit()

    response = _create(
        client, auth_headers, channel="zhihu", tool=tool["id"], conds={"keyword": "露营"}
    )
    assert response.status_code == 400
    assert response.json()["message"] == "工具未配置采集内容类型"


def test_batch_ai_model_is_null_without_enabled_model(client, auth_headers, db):
    for record in db.scalars(select(Model)).all():
        record.enabled = False
    db.commit()

    tool = _tool(client, auth_headers, "douyin")
    response = _create(
        client, auth_headers, channel="douyin", tool=tool["id"], conds={"keyword": "露营"}
    )
    assert response.status_code == 200
    assert response.json()["data"]["aiModel"] is None


def _douyin_batch(client, headers, keyword="露营"):
    tool = _tool(client, headers, "douyin")
    response = _create(client, headers, channel="douyin", tool=tool["id"], conds={"keyword": keyword})
    assert response.status_code == 200
    return response.json()["data"]


def test_list_batches_filters_by_status_and_counts(client, auth_headers):
    first = _douyin_batch(client, auth_headers, "露营")
    second = _douyin_batch(client, auth_headers, "徒步")

    response = client.get("/api/v1/collect/batches", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 2
    assert data["counts"]["all"] == 2
    assert data["counts"]["running"] == 2
    assert data["counts"]["done"] == 0
    assert [item["id"] for item in data["items"]] == [second["id"], first["id"]]

    paused = client.post(f"/api/v1/collect/batches/{first['id']}/pause", headers=auth_headers)
    assert paused.status_code == 200
    filtered = client.get(
        "/api/v1/collect/batches", headers=auth_headers, params={"status": "paused"}
    ).json()["data"]
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == first["id"]
    assert filtered["counts"] == {
        "running": 1,
        "paused": 1,
        "done": 0,
        "partial_done": 0,
        "failed": 0,
        "all": 2,
    }

    bad = client.get(
        "/api/v1/collect/batches", headers=auth_headers, params={"status": "queued"}
    )
    assert bad.status_code == 400


def test_batch_list_requires_token(client, viewer_headers):
    assert client.get("/api/v1/collect/batches").status_code == 401
    # 访客只有 batch.view，没有 collect.run，不能暂停
    assert client.get("/api/v1/collect/batches", headers=viewer_headers).status_code == 200
    assert client.post("/api/v1/collect/batches/1/pause", headers=viewer_headers).status_code == 403


def test_pause_and_resume_batch(client, auth_headers):
    batch = _douyin_batch(client, auth_headers)

    paused = client.post(f"/api/v1/collect/batches/{batch['id']}/pause", headers=auth_headers)
    assert paused.status_code == 200
    assert paused.json()["data"]["status"] == "paused"
    # @doc REQ-013 R13：只有执行中的批次可以暂停
    again = client.post(f"/api/v1/collect/batches/{batch['id']}/pause", headers=auth_headers)
    assert again.status_code == 400

    resumed = client.post(f"/api/v1/collect/batches/{batch['id']}/resume", headers=auth_headers)
    assert resumed.status_code == 200
    assert resumed.json()["data"]["status"] == "running"
    assert client.post(
        f"/api/v1/collect/batches/{batch['id']}/resume", headers=auth_headers
    ).status_code == 400


def test_pause_batch_rejects_unknown_id(client, auth_headers):
    assert client.post("/api/v1/collect/batches/99999/pause", headers=auth_headers).status_code == 404


def test_batch_detail_returns_progress_jobs_and_ai_groups(client, auth_headers, db):
    batch = _douyin_batch(client, auth_headers)
    db.add(
        CollectJob(
            batch_id=batch["id"],
            channel="douyin",
            status="done",
            total=2,
            collected=2,
            error=None,
        )
    )
    snap = {
        "model": "glint-gpt-4-ai",
        "provider": "OpenAI",
        "model_version": "gpt-4o-mini",
        "prompt_version": "p-12345678",
        "prompt_snapshot": "你是内容采集审核员",
        "params": {"temperature": 0.3},
    }
    for index, status in enumerate(("pass", "fail"), start=1):
        url = f"https://www.douyin.com/video/7300{index}"
        db.add(
            ReviewItem(
                batch_id=batch["id"],
                platform="douyin",
                content_type="article",
                title=f"露营视频 {index}",
                author="阿屋",
                content="正文摘录",
                url=url,
                url_hash=url_hash("douyin", url),
                stats_likes=100 * index,
                ai_status=status,
                ai_score=0.8 if status == "pass" else 0.2,
                ai_reason="理由",
                ai_suggested_tags=["露营"],
                ai_model_snap=snap,
                human_status="pending",
            )
        )
    # 执行体每落一条审核项就回写批次计数，这里按同样口径造数据
    db.get(CollectBatch, batch["id"]).collected = 2
    db.commit()

    response = client.get(f"/api/v1/collect/batches/{batch['id']}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {"batch", "progress", "jobs", "ai"}
    assert data["batch"]["id"] == batch["id"]
    assert data["progress"]["collected"] == 2
    assert data["progress"]["total"] == batch["total"]
    assert [job["channel"] for job in data["jobs"]] == ["douyin"]
    assert data["jobs"][0]["collected"] == 2
    assert data["jobs"][0]["diagnostics"] is None
    assert data["batch"]["diagnostics"] is None

    group = data["ai"][0]
    assert group["model"] == "glint-gpt-4-ai"
    assert group["provider"] == "OpenAI"
    assert group["promptVersion"] == "p-12345678"
    assert (group["total"], group["pass"], group["fail"], group["timeout"]) == (2, 1, 1, 0)
    assert group["passRate"] == 0.5
    assert len(group["samples"]) == 2
    assert group["samples"][0]["ai"]["promptSnapshot"] == "你是内容采集审核员"

    assert client.get("/api/v1/collect/batches/99999", headers=auth_headers).status_code == 404


def test_diagnostics_contract_matches_list_detail_and_pause(client, auth_headers, db, monkeypatch):
    from app.core.config import settings
    from app.core.worker import run_batch

    monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", 1)
    monkeypatch.setattr("app.core.worker.fetch_payload", lambda *args: (
        {"data": {"data": [{"type": 2}], "has_more": "1", "cursor": 20}}, None
    ))
    batch = _douyin_batch(client, auth_headers, "甲||乙")
    run_batch(batch["id"])
    detail = client.get(f"/api/v1/collect/batches/{batch['id']}", headers=auth_headers).json()["data"]
    listed = client.get("/api/v1/collect/batches", headers=auth_headers).json()["data"]["items"][0]
    diagnostics = detail["batch"]["diagnostics"]
    assert diagnostics == listed["diagnostics"] == detail["jobs"][0]["diagnostics"]
    assert set(diagnostics) == {"version", "pageLimit", "completeHistory", "stopReason", "targetReached", "counts", "keywords"}
    assert diagnostics["stopReason"] == "page_cap"
    assert diagnostics["targetReached"] is False
    assert diagnostics["completeHistory"] is True
    assert diagnostics["counts"]["requestedPages"] == 2
    assert [k["stopReason"] for k in diagnostics["keywords"]] == ["page_cap", "page_cap"]
    assert all(set(k) == {"keyword", "stopReason", "counts"} for k in diagnostics["keywords"])
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch["id"]))
    assert "state" in job.diagnostics["keywords"][0]
    db.get(CollectBatch, batch["id"]).status = "running"
    db.commit()
    paused = client.post(f"/api/v1/collect/batches/{batch['id']}/pause", headers=auth_headers).json()["data"]
    assert paused["diagnostics"]["stopReason"] == "paused"
    resumed = client.post(f"/api/v1/collect/batches/{batch['id']}/resume", headers=auth_headers).json()["data"]
    assert resumed["diagnostics"]["stopReason"] is None
    assert resumed["diagnostics"]["counts"] == diagnostics["counts"]


def test_historical_batch_has_no_fabricated_diagnostics(client, auth_headers, db):
    batch = _douyin_batch(client, auth_headers)
    record = db.get(CollectBatch, batch["id"])
    record.status, record.collected, record.total = "done", 104, 500
    job = CollectJob(batch_id=record.id, channel=record.platform, status="done", total=139, collected=104)
    db.add(job)
    db.commit()
    for _ in range(2):
        detail = client.get(f"/api/v1/collect/batches/{record.id}", headers=auth_headers).json()["data"]
        listed = client.get("/api/v1/collect/batches", headers=auth_headers).json()["data"]["items"][0]
        assert listed["diagnostics"] is detail["batch"]["diagnostics"] is detail["jobs"][0]["diagnostics"] is None
        assert (listed["status"], listed["collected"], listed["total"]) == ("done", 104, 500)
        assert detail["jobs"][0]["total"] == 139
    db.refresh(job)
    assert job.diagnostics is None
    from sqlalchemy import text
    assert db.scalar(text("SELECT diagnostics IS NULL FROM collect_jobs WHERE id=:id"), {"id": job.id}) == 1


def test_diagnostics_column_mysql_ddl_is_nullable_json():
    from sqlalchemy.dialects import mysql
    from sqlalchemy.schema import CreateColumn

    column = CollectJob.__table__.c.diagnostics
    assert column.nullable is True
    assert str(CreateColumn(column).compile(dialect=mysql.dialect())) == "diagnostics JSON"


def _failed_batch(client, headers, db, keyword="露营"):
    batch = _douyin_batch(client, headers, keyword)
    record = db.get(CollectBatch, batch["id"])
    record.status = "failed"
    record.error = "上游请求失败"
    db.commit()
    return batch


def _batch_children(db, batch_id, jobs=1, items=2):
    for _ in range(jobs):
        db.add(
            CollectJob(
                batch_id=batch_id,
                channel="douyin",
                status="failed",
                total=3,
                collected=0,
                error="上游请求失败",
            )
        )
    created = []
    for index in range(items):
        url = f"https://www.douyin.com/video/9100{index}"
        item = ReviewItem(
            batch_id=batch_id,
            platform="douyin",
            content_type="article",
            title=f"待删审核项 {index}",
            url=url,
            url_hash=url_hash("douyin", url),
        )
        db.add(item)
        created.append(item)
    db.commit()
    return created


def test_delete_failed_batch_removes_jobs_and_review_items(client, auth_headers, db):
    batch = _failed_batch(client, auth_headers, db)
    items = _batch_children(db, batch["id"])
    review_item_id = items[0].id
    material = Material(
        platform="douyin",
        content_type="article",
        title="已入库素材",
        review_item_id=review_item_id,
        source_batch_id=batch["id"],
    )
    db.add(material)
    db.commit()
    material_id = material.id

    response = client.delete(f"/api/v1/collect/batches/{batch['id']}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "批次已删除"
    assert body["data"] == {"id": batch["id"], "deletedJobs": 1, "deletedReviewItems": 2}

    db.expire_all()
    assert db.get(CollectBatch, batch["id"]) is None
    assert db.scalars(select(CollectJob).where(CollectJob.batch_id == batch["id"])).all() == []
    assert db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch["id"])).all() == []
    kept = db.get(Material, material_id)
    assert kept is not None
    assert kept.review_item_id == review_item_id
    assert kept.source_batch_id == batch["id"]

    listed = client.get("/api/v1/collect/batches", headers=auth_headers).json()["data"]
    assert listed["total"] == 0
    assert listed["counts"]["failed"] == 0
    assert client.get(f"/api/v1/collect/batches/{batch['id']}", headers=auth_headers).status_code == 404


@pytest.mark.parametrize("status", ["running", "paused", "done", "partial_done"])
def test_delete_batch_rejects_non_failed_status(client, auth_headers, db, status):
    batch = _douyin_batch(client, auth_headers)
    _batch_children(db, batch["id"], jobs=1, items=1)
    record = db.get(CollectBatch, batch["id"])
    record.status = status
    db.commit()

    response = client.delete(f"/api/v1/collect/batches/{batch['id']}", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["message"] == "只有失败的批次可以删除"

    db.expire_all()
    assert db.get(CollectBatch, batch["id"]).status == status
    assert len(db.scalars(select(CollectJob).where(CollectJob.batch_id == batch["id"])).all()) == 1
    assert len(db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch["id"])).all()) == 1


def test_delete_batch_unknown_id_returns_404(client, auth_headers):
    assert client.delete("/api/v1/collect/batches/99999", headers=auth_headers).status_code == 404


def test_delete_batch_requires_run_perm(client, auth_headers, viewer_headers, db):
    batch = _failed_batch(client, auth_headers, db)
    assert client.delete(f"/api/v1/collect/batches/{batch['id']}").status_code == 401
    assert client.delete(
        f"/api/v1/collect/batches/{batch['id']}", headers=viewer_headers
    ).status_code == 403
    db.expire_all()
    assert db.get(CollectBatch, batch["id"]) is not None


def test_create_batch_persists_match_rules(client, auth_headers, db):
    tool = _tool(client, auth_headers, "douyin")
    response = _create(
        client,
        auth_headers,
        channel="douyin",
        tool=tool["id"],
        conds={
            "keyword": "露营",
            "rules": [
                {"name": " 核心 ", "terms": [" 露营 ", "", "Retens"]},
                {"name": "空", "terms": ["   "]},
            ],
        },
        limit=1,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["filters"]["rules"] == [{"name": "核心", "terms": ["露营", "Retens"]}]

    db.expire_all()
    assert db.get(CollectBatch, data["id"]).conds["rules"] == [
        {"name": "核心", "terms": ["露营", "Retens"]}
    ]


def test_create_batch_rejects_invalid_match_rules(client, auth_headers):
    tool = _tool(client, auth_headers, "douyin")
    cases = [
        ("规则非列表", "x"),
        ("规则非对象", [1]),
        ("词条非列表", [{"name": "a", "terms": "b"}]),
        ("规则超限", [{"name": "a", "terms": ["x"]}] * 21),
        ("词条超限", [{"name": "a", "terms": ["x"] * 31}]),
        ("词条过长", [{"name": "a", "terms": ["字" * 31]}]),
    ]
    for label, rules in cases:
        response = _create(
            client,
            auth_headers,
            channel="douyin",
            tool=tool["id"],
            conds={"keyword": "露营", "rules": rules},
            limit=1,
        )
        assert response.status_code == 400, label
        assert response.json()["code"] != 0, label