from sqlalchemy import select

from app.models.batch import CollectBatch
from app.models.preset import CollectPreset
from app.models.tool import Tool

PRESET_FIELDS = {
    "id",
    "name",
    "icon",
    "color",
    "scope",
    "channels",
    "desc",
    "filter",
    "author",
    "createdAt",
    "runs",
}


def _create(client, headers, **payload):
    return client.post("/api/v1/presets", json=payload, headers=headers)


def _tool(client, headers, platform):
    response = client.get("/api/v1/tools", headers=headers, params={"platform": platform})
    assert response.status_code == 200
    return response.json()["data"][0]


def test_presets_require_token_and_perm(client, viewer_headers):
    assert client.get("/api/v1/presets").status_code == 401
    # 访客没有 collect.view
    assert client.get("/api/v1/presets", headers=viewer_headers).status_code == 403
    assert _create(client, viewer_headers, name="露营", channels=["douyin"]).status_code == 403


def test_create_preset_persists_record(client, auth_headers, db):
    response = _create(
        client,
        auth_headers,
        name="  露营装备种草  ",
        desc="近 30 天高赞露营内容",
        scope="article",
        channels=["douyin", "bili", "douyin"],
        keyword="露营装备",
        publish="近 30 天",
        likes=1000,
        views=50000,
        upvotes=200,
        zone="户外",
        notes="标题带数字优先",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "预设已创建"
    data = body["data"]
    assert set(data) == PRESET_FIELDS
    assert data["name"] == "露营装备种草"
    assert data["scope"] == "article"
    assert data["channels"] == ["douyin", "bili"]
    assert data["desc"] == "近 30 天高赞露营内容"
    assert data["author"] == "林墨"
    assert data["runs"] == 0
    assert data["icon"] == "filter"
    assert data["color"] == "#3b82f6"
    assert data["filter"] == {
        "keyword": "露营装备",
        "publish": "近 30 天",
        "likes": 1000,
        "views": 50000,
        "upvotes": 200,
        "zone": "户外",
        "notes": "标题带数字优先",
        "limit": 20,
    }

    db.expire_all()
    record = db.get(CollectPreset, data["id"])
    assert record is not None
    assert record.created_by is not None
    assert record.filters == data["filter"]


def test_create_preset_rejects_invalid_input(client, auth_headers):
    cases = [
        ("名称为空", {"name": "   ", "channels": ["douyin"]}, 400),
        ("名称过长", {"name": "露" * 65, "channels": ["douyin"]}, 400),
        ("范围非法", {"name": "露营", "channels": ["douyin"], "scope": "video"}, 400),
        ("渠道为空", {"name": "露营", "channels": []}, 400),
        ("渠道不存在", {"name": "露营", "channels": ["youtube"]}, 400),
        ("点赞为负", {"name": "露营", "channels": ["douyin"], "likes": -1}, 400),
    ]
    for label, payload, status in cases:
        response = _create(client, auth_headers, **payload)
        assert response.status_code == status, label
        assert response.json()["code"] != 0, label


def test_list_presets_orders_by_created_at_desc(client, auth_headers):
    first = _create(client, auth_headers, name="露营", channels=["douyin"]).json()["data"]
    second = _create(client, auth_headers, name="徒步", channels=["bili"]).json()["data"]

    data = client.get("/api/v1/presets", headers=auth_headers).json()["data"]
    assert [item["id"] for item in data["items"]] == [second["id"], first["id"]]

    limited = client.get(
        "/api/v1/presets", headers=auth_headers, params={"limit": 1}
    ).json()["data"]
    assert [item["id"] for item in limited["items"]] == [second["id"]]


def test_update_preset_keeps_unpassed_fields_and_replaces_filter(client, auth_headers):
    created = _create(
        client,
        auth_headers,
        name="露营",
        desc="旧说明",
        channels=["douyin", "bili"],
        keyword="露营装备",
        likes=1000,
    ).json()["data"]

    renamed = client.put(
        f"/api/v1/presets/{created['id']}",
        json={"name": "露营装备 2"},
        headers=auth_headers,
    )
    assert renamed.status_code == 200
    data = renamed.json()["data"]
    assert data["name"] == "露营装备 2"
    assert data["desc"] == "旧说明"
    assert data["channels"] == ["douyin", "bili"]
    # @doc REQ-013 R4：没有传 filter 字段时保留原 filter
    assert data["filter"] == {"keyword": "露营装备", "likes": 1000, "limit": 20}

    replaced = client.put(
        f"/api/v1/presets/{created['id']}",
        json={"likes": 2000, "zone": "户外"},
        headers=auth_headers,
    )
    assert replaced.status_code == 200
    # @doc REQ-025 R4：未传 limit 时保留已存条数
    assert replaced.json()["data"]["filter"] == {"likes": 2000, "zone": "户外", "limit": 20}

    bad = client.put(
        f"/api/v1/presets/{created['id']}",
        json={"channels": ["youtube"]},
        headers=auth_headers,
    )
    assert bad.status_code == 400
    assert client.put(
        "/api/v1/presets/99999", json={"name": "x"}, headers=auth_headers
    ).status_code == 404


def test_preset_limit_is_saved_and_validated(client, auth_headers, db):
    created = _create(
        client,
        auth_headers,
        name="露营",
        channels=["douyin"],
        keyword="露营装备",
        limit=120,
    ).json()["data"]
    assert created["filter"] == {"keyword": "露营装备", "limit": 120}

    updated = client.put(
        f"/api/v1/presets/{created['id']}", json={"limit": 60}, headers=auth_headers
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["filter"] == {"limit": 60}

    for bad in (0, 201, -5, None):
        response = client.put(
            f"/api/v1/presets/{created['id']}", json={"limit": bad}, headers=auth_headers
        )
        assert response.status_code == 400, bad
        assert response.json()["message"] == "每次采集条数必须为 1–200 的整数", bad
    for bad in (0, 201, -5):
        response = _create(client, auth_headers, name="露营", channels=["douyin"], limit=bad)
        assert response.status_code == 400, bad
        assert response.json()["message"] == "每次采集条数必须为 1–200 的整数", bad

    db.expire_all()
    assert db.get(CollectPreset, created["id"]).filters == {"limit": 60}


def test_run_preset_uses_preset_limit(client, auth_headers, db, monkeypatch):
    monkeypatch.setattr("app.routers.presets.start_batch", lambda batch_id: None)
    preset = _create(
        client,
        auth_headers,
        name="露营",
        channels=["douyin"],
        keyword="露营装备",
        likes=1000,
        limit=88,
    ).json()["data"]

    response = client.post(f"/api/v1/presets/{preset['id']}/run", headers=auth_headers)
    assert response.status_code == 200
    batch = response.json()["data"]["batches"][0]
    # @doc REQ-025 R5/R6：未传 limit 时取预设条数，条数不写入批次 filters
    assert batch["total"] == 88

    db.expire_all()
    record = db.get(CollectBatch, batch["id"])
    assert record.total == 88
    assert record.filters == {"keyword": "露营装备", "likes": 1000}

    override = client.post(
        f"/api/v1/presets/{preset['id']}/run", headers=auth_headers, params={"limit": 30}
    )
    assert override.status_code == 200
    assert override.json()["data"]["batches"][0]["total"] == 30


def test_run_preset_falls_back_when_limit_missing(client, auth_headers, db, monkeypatch):
    monkeypatch.setattr("app.routers.presets.start_batch", lambda batch_id: None)
    preset = _create(
        client, auth_headers, name="露营", channels=["douyin"], keyword="露营装备"
    ).json()["data"]
    record = db.get(CollectPreset, preset["id"])
    record.filters = {"keyword": "露营装备"}
    db.commit()

    listed = client.get("/api/v1/presets", headers=auth_headers).json()["data"]["items"][0]
    assert "limit" not in listed["filter"]

    response = client.post(f"/api/v1/presets/{preset['id']}/run", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["batches"][0]["total"] == 20


def test_run_preset_starts_batches_per_channel(client, auth_headers, db, monkeypatch):
    started: list[int] = []
    monkeypatch.setattr("app.routers.presets.start_batch", started.append)

    preset = _create(
        client,
        auth_headers,
        name="露营装备",
        channels=["douyin", "bili", "toutiao"],
        keyword="露营装备",
        likes=1000,
        publish="近 30 天",
    ).json()["data"]

    response = client.post(
        f"/api/v1/presets/{preset['id']}/run", headers=auth_headers, params={"limit": 50}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "已启动 2 个批次"
    data = body["data"]
    assert [item["platform"] for item in data["batches"]] == ["douyin", "bili"]
    assert data["skipped"] == [
        {"channel": "toutiao", "reason": "该渠道没有关键词列表查询接口"}
    ]
    assert sorted(started) == sorted(item["id"] for item in data["batches"])

    douyin, bili = data["batches"]
    assert douyin["status"] == "running"
    assert douyin["total"] == 50
    assert douyin["presetId"] == preset["id"]
    assert douyin["name"] == "露营装备 · 抖音"
    # 批次的 filters 是查询条件；预设筛选条件落在 batch.filters，由执行体读取
    assert douyin["filters"] == {"keyword": "露营装备"}
    # @doc REQ-013 R6：按渠道补齐必填条件
    assert bili["filters"] == {"keyword": "露营装备", "sort": "totalrank", "pageSize": 20}
    assert bili["endpoint"] == "GET /api/v1/bilibili/web/fetch_general_search"

    db.expire_all()
    record = db.get(CollectBatch, douyin["id"])
    # 预设筛选条件落在 batch.filters，执行体按 likes / publish 过滤
    assert record.filters == {"keyword": "露营装备", "likes": 1000, "publish": "近 30 天"}
    assert record.conds == douyin["filters"]

    listed = client.get("/api/v1/presets", headers=auth_headers).json()["data"]
    assert listed["items"][0]["runs"] == 1


def test_run_preset_keeps_default_and_maximum_limit(client, auth_headers, db):
    preset = _create(
        client, auth_headers, name="露营", channels=["douyin"], keyword="露营装备"
    ).json()["data"]
    for params, expected in (({}, 20), ({"limit": 200}, 200)):
        response = client.post(
            f"/api/v1/presets/{preset['id']}/run", headers=auth_headers, params=params
        )
        assert response.status_code == 200
        batches = response.json()["data"]["batches"]
        assert len(batches) == 1
        assert batches[0]["total"] == expected
        db.expire_all()
        assert db.get(CollectBatch, batches[0]["id"]).total == expected


def test_run_preset_rejects_invalid_limit_and_missing_keyword(client, auth_headers):
    preset = _create(
        client, auth_headers, name="露营", channels=["douyin"], keyword="露营装备"
    ).json()["data"]
    for limit in (0, 201):
        response = client.post(
            f"/api/v1/presets/{preset['id']}/run", headers=auth_headers, params={"limit": limit}
        )
        assert response.status_code == 422, limit

    no_keyword = _create(client, auth_headers, name="空关键词", channels=["douyin"]).json()["data"]
    response = client.post(f"/api/v1/presets/{no_keyword['id']}/run", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["message"] == "预设没有配置关键词，无法执行"
    assert client.post("/api/v1/presets/99999/run", headers=auth_headers).status_code == 404


def test_run_preset_reports_channel_without_enabled_tool(client, auth_headers, db, monkeypatch):
    started: list[int] = []
    monkeypatch.setattr("app.routers.presets.start_batch", started.append)
    tool = _tool(client, auth_headers, "douyin")
    record = db.get(Tool, tool["id"])
    record.enabled = False
    db.commit()

    preset = _create(
        client, auth_headers, name="露营", channels=["douyin"], keyword="露营装备"
    ).json()["data"]
    response = client.post(f"/api/v1/presets/{preset['id']}/run", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "没有可启动的渠道"
    assert body["data"]["batches"] == []
    assert body["data"]["skipped"] == [
        {"channel": "douyin", "reason": "该渠道没有启用且已配置采集内容类型的工具"}
    ]
    assert started == []
    assert client.get("/api/v1/presets", headers=auth_headers).json()["data"]["items"][0]["runs"] == 0


def test_delete_preset_keeps_batches(client, auth_headers, db, monkeypatch):
    monkeypatch.setattr("app.routers.presets.start_batch", lambda batch_id: None)
    preset = _create(
        client, auth_headers, name="露营", channels=["douyin"], keyword="露营装备"
    ).json()["data"]
    run = client.post(f"/api/v1/presets/{preset['id']}/run", headers=auth_headers)
    assert run.status_code == 200
    batch_id = run.json()["data"]["batches"][0]["id"]

    response = client.delete(f"/api/v1/presets/{preset['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"id": preset["id"], "deleted": True}

    db.expire_all()
    assert db.get(CollectPreset, preset["id"]) is None
    batch = db.get(CollectBatch, batch_id)
    assert batch is not None
    assert batch.preset_id is None
    assert db.scalars(select(CollectBatch)).all()
    assert client.delete(f"/api/v1/presets/{preset['id']}", headers=auth_headers).status_code == 404


def test_preset_rules_saved_validated_and_moved_into_conds(client, auth_headers, db, monkeypatch):
    monkeypatch.setattr("app.routers.presets.start_batch", lambda batch_id: None)
    created = _create(
        client,
        auth_headers,
        name="露营",
        channels=["douyin"],
        keyword="露营装备",
        rules=[
            {"name": " 核心 ", "terms": [" 露营 ", "", "Retens"]},
            {"name": "空", "terms": []},
        ],
    ).json()["data"]
    assert created["filter"]["rules"] == [{"name": "核心", "terms": ["露营", "Retens"]}]

    for bad in ("x", [1], [{"name": "a", "terms": "b"}], [{"name": "a", "terms": ["x"]}] * 21):
        response = _create(
            client, auth_headers, name="露营", channels=["douyin"], keyword="露营", rules=bad
        )
        assert response.status_code == 400, bad

    response = client.post(f"/api/v1/presets/{created['id']}/run", headers=auth_headers)
    assert response.status_code == 200
    batch = response.json()["data"]["batches"][0]

    db.expire_all()
    record = db.get(CollectBatch, batch["id"])
    assert record.conds["rules"] == [{"name": "核心", "terms": ["露营", "Retens"]}]
    assert record.filters == {"keyword": "露营装备"}

    kept = client.put(
        f"/api/v1/presets/{created['id']}", json={"likes": 10}, headers=auth_headers
    ).json()["data"]
    assert kept["filter"]["rules"] == [{"name": "核心", "terms": ["露营", "Retens"]}]

    cleared = client.put(
        f"/api/v1/presets/{created['id']}", json={"rules": []}, headers=auth_headers
    ).json()["data"]
    assert "rules" not in cleared["filter"]