import itertools

import pytest
from sqlalchemy import event, func, select, update
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session

from app.core.collector import url_hash
from app.core.db import SessionLocal
from app.core.screening import ScreenResult
from app.models.batch import CollectBatch
from app.models.material import Material
from app.models.review import ReviewItem
from app.routers.review import _get_item

ITEM_FIELDS = {
    "id",
    "title",
    "platform",
    "type",
    "author",
    "cover",
    "coverUrl",
    "content",
    "url",
    "stats",
    "presetId",
    "batchId",
    "createdAt",
    "publishAt",
    "finalStatus",
    "ai",
    "human",
    "aiOverride",
}
AI_FIELDS = {
    "status",
    "model",
    "provider",
    "modelVersion",
    "promptVersion",
    "promptSnapshot",
    "score",
    "reason",
    "suggestedTags",
    "ranAt",
}
HUMAN_FIELDS = {"status", "tags", "note", "actorId", "ranAt", "aiOverride"}

SNAP = {
    "model": "glint-gpt-4-ai",
    "provider": "OpenAI",
    "model_version": "gpt-4o-mini",
    "prompt_version": "p-12345678",
    "prompt_snapshot": "你是内容采集审核员",
    "params": {"temperature": 0.3},
}
_counter = itertools.count(1)


def _add(db, **kwargs) -> ReviewItem:
    index = next(_counter)
    platform = kwargs.pop("platform", "douyin")
    url = kwargs.pop("url", f"https://www.douyin.com/video/{index}")
    item = ReviewItem(
        batch_id=kwargs.pop("batch_id", index),
        platform=platform,
        content_type=kwargs.pop("content_type", "article"),
        title=kwargs.pop("title", f"露营视频 {index}"),
        author=kwargs.pop("author", "阿屋"),
        content=kwargs.pop("content", "正文摘录"),
        url=url,
        url_hash=url_hash(platform, url),
        **kwargs,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _list(client, headers, **params):
    return client.get("/api/v1/review/items", headers=headers, params=params)


def test_review_list_requires_token_and_perm(client, viewer_headers):
    assert _list(client, {}).status_code == 401
    assert _list(client, viewer_headers).status_code == 200
    # 访客有 library.view，没有 library.write
    assert client.patch(
        "/api/v1/review/items/1/human", json={"status": "ok"}, headers=viewer_headers
    ).status_code == 403
    assert client.post(
        "/api/v1/review/items/ingest", json={"ids": [1]}, headers=viewer_headers
    ).status_code == 403
    assert client.post(
        "/api/v1/review/items/delete", json={"ids": [1]}, headers=viewer_headers
    ).status_code == 403


def test_review_list_counts_and_status_filters(client, auth_headers, db):
    pending = _add(db, ai_status="pass", ai_model_snap=SNAP)
    _add(db, ai_status="fail", ai_model_snap=SNAP)
    _add(db, ai_status="timeout", ai_reason="模型调用超时")
    _add(db, ai_status="pending")
    approved = _add(db, ai_status="pass", human_status="ok", final_status="in_review")
    dropped = _add(db, ai_status="pass", human_status="drop", final_status="dropped")
    library = _add(db, ai_status="pass", human_status="ok", final_status="library")

    response = _list(client, auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {"items", "total", "page", "size", "counts", "modelDistribution"}
    assert data["total"] == 4
    assert data["counts"] == {
        "all": 4,
        "ai_pass": 1,
        "ai_fail": 1,
        "ai_timeout": 1,
    }
    visible = [
        item.id
        for item in db.scalars(select(ReviewItem).order_by(ReviewItem.id.desc())).all()
        if item.final_status != "library" and item.human_status not in ("ok", "drop")
    ]
    assert [item["id"] for item in data["items"]] == visible
    assert not {approved.id, dropped.id, library.id} & set(visible)

    item = data["items"][-1]
    assert set(item) == ITEM_FIELDS
    assert set(item["ai"]) == AI_FIELDS
    assert set(item["human"]) == HUMAN_FIELDS
    assert set(item["aiOverride"]) == {"reason", "at"}
    assert item["id"] == pending.id
    assert item["ai"]["model"] == "glint-gpt-4-ai"
    assert item["ai"]["promptVersion"] == "p-12345678"
    assert item["cover"] == pending.id % 6

    for status, total in {"all": 4, "ai_pass": 1, "ai_fail": 1, "ai_timeout": 1}.items():
        filtered = _list(client, auth_headers, status=status).json()["data"]
        assert filtered["total"] == total, status
    for status in ("pending", "human_ok", "human_drop", "library", "dropped"):
        assert _list(client, auth_headers, status=status).status_code == 400, status

    groups = {group["model"]: group for group in data["modelDistribution"]}
    assert set(groups) == {"glint-gpt-4-ai", "未记录"}
    assert groups["glint-gpt-4-ai"]["promptVersion"] == "p-12345678"
    assert groups["glint-gpt-4-ai"]["provider"] == "OpenAI"
    assert (groups["glint-gpt-4-ai"]["total"], groups["glint-gpt-4-ai"]["pass"]) == (2, 1)
    assert groups["glint-gpt-4-ai"]["fail"] == 1
    assert groups["glint-gpt-4-ai"]["passRate"] == 0.5
    assert (groups["未记录"]["total"], groups["未记录"]["timeout"]) == (2, 1)
    assert groups["未记录"]["pending"] == 1
    assert groups["未记录"]["promptVersion"] == "-"
    assert groups["未记录"]["passRate"] is None

    assert _list(client, auth_headers, status="unknown").status_code == 400


def test_review_list_filters_by_keyword_preset_batch_and_page(client, auth_headers, db):
    hit = _add(
        db,
        title="户外徒步攻略",
        content="正文提到露营装备",
        ai_reason="内容优质",
        human_note="人工备注",
        preset_id=7,
        batch_id=12,
        ai_status="pass",
    )
    _add(db, ai_status="pass")

    assert _list(client, auth_headers, q="徒步").json()["data"]["total"] == 1
    assert _list(client, auth_headers, q="露营装备").json()["data"]["total"] == 1
    assert _list(client, auth_headers, q="内容优质").json()["data"]["total"] == 1
    assert _list(client, auth_headers, q="人工备注").json()["data"]["total"] == 1
    assert _list(client, auth_headers, q="不存在的词").json()["data"]["total"] == 0

    by_preset = _list(client, auth_headers, presetId="7").json()["data"]
    assert by_preset["total"] == 1
    assert by_preset["items"][0]["id"] == hit.id
    assert _list(client, auth_headers, presetId="abc").status_code == 400

    by_batch = _list(client, auth_headers, batchId=12).json()["data"]
    assert by_batch["total"] == 1
    assert _list(client, auth_headers, batchId=99).json()["data"]["total"] == 0

    paged = _list(client, auth_headers, size=1, page=2).json()["data"]
    assert paged["total"] == 2
    assert len(paged["items"]) == 1
    assert paged["page"] == 2


def test_review_detail_returns_item_and_404(client, auth_headers, db):
    item = _add(db, ai_status="pass", ai_score=0.85, ai_suggested_tags=["露营"], ai_model_snap=SNAP)

    response = client.get(f"/api/v1/review/items/{item.id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == ITEM_FIELDS
    assert data["ai"]["score"] == 0.85
    assert data["ai"]["suggestedTags"] == ["露营"]
    assert data["ai"]["promptSnapshot"] == "你是内容采集审核员"
    assert data["human"]["status"] == "pending"
    assert data["aiOverride"] == {"reason": None, "at": None}

    assert client.get("/api/v1/review/items/99999", headers=auth_headers).status_code == 404


def test_update_human_syncs_final_status(client, auth_headers, db):
    item = _add(db, ai_status="pass")

    response = client.patch(
        f"/api/v1/review/items/{item.id}/human",
        json={"status": "ok", "tags": ["露营", "露营", "  "], "note": " 人工确认 "},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "人工复筛已保存"
    data = response.json()["data"]
    assert data["human"]["status"] == "ok"
    assert data["human"]["tags"] == ["露营"]
    assert data["human"]["note"] == "人工确认"
    assert data["human"]["actorId"] is not None
    assert data["human"]["ranAt"] is not None
    assert data["human"]["aiOverride"] is False
    assert data["finalStatus"] == "in_review"

    dropped = client.patch(
        f"/api/v1/review/items/{item.id}/human",
        json={"status": "drop"},
        headers=auth_headers,
    ).json()["data"]
    assert dropped["finalStatus"] == "dropped"
    assert dropped["human"]["tags"] == []
    assert dropped["human"]["note"] is None

    back = client.patch(
        f"/api/v1/review/items/{item.id}/human",
        json={"status": "pending"},
        headers=auth_headers,
    ).json()["data"]
    assert back["finalStatus"] == "queued"
    assert back["human"]["status"] == "pending"

    bad = client.patch(
        f"/api/v1/review/items/{item.id}/human", json={"status": "maybe"}, headers=auth_headers
    )
    assert bad.status_code == 400
    assert client.patch(
        "/api/v1/review/items/99999/human", json={"status": "ok"}, headers=auth_headers
    ).status_code == 404


def test_update_human_marks_ai_override_for_failed_ai(client, auth_headers, db):
    item = _add(db, ai_status="fail", ai_reason="模型判为低质")

    data = client.patch(
        f"/api/v1/review/items/{item.id}/human", json={"status": "ok"}, headers=auth_headers
    ).json()["data"]
    # @doc REQ-013 R21/R22：人工通过与 AI 结论不一致时留痕，AI 侧字段不改写
    assert data["human"]["aiOverride"] is True
    assert data["ai"]["status"] == "fail"
    assert data["ai"]["reason"] == "模型判为低质"


def test_batch_human_updates_and_skips(client, auth_headers, db):
    passed = _add(db, ai_status="pass")
    failed = _add(db, ai_status="fail")
    ingested = _add(db, ai_status="pass", human_status="ok", final_status="library")

    response = client.post(
        "/api/v1/review/items/batch-human",
        json={"ids": [passed.id, failed.id, ingested.id, 99999], "status": "ok", "tags": ["露营"], "note": "批量通过"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "已更新 2 条"
    data = response.json()["data"]
    assert data["updated"] == 2
    assert data["skipped"] == [
        {"id": ingested.id, "reason": "已入库，不能再修改"},
        {"id": 99999, "reason": "审核项不存在"},
    ]

    db.expire_all()
    assert db.get(ReviewItem, passed.id).final_status == "in_review"
    assert db.get(ReviewItem, failed.id).human_ai_override == 1
    assert db.get(ReviewItem, ingested.id).final_status == "library"

    dropped = client.post(
        "/api/v1/review/items/batch-human",
        json={"ids": [passed.id], "status": "drop"},
        headers=auth_headers,
    )
    assert dropped.status_code == 200
    db.expire_all()
    assert db.get(ReviewItem, passed.id).final_status == "dropped"

    assert client.post(
        "/api/v1/review/items/batch-human",
        json={"ids": [passed.id], "status": "pending"},
        headers=auth_headers,
    ).status_code == 400
    assert client.post(
        "/api/v1/review/items/batch-human", json={"ids": [], "status": "ok"}, headers=auth_headers
    ).status_code == 400


def test_ai_rerun_overwrites_snapshot(client, auth_headers, db, monkeypatch):
    item = _add(
        db,
        ai_status="fail",
        ai_score=0.2,
        ai_reason="旧理由",
        ai_suggested_tags=["旧标签"],
        ai_model_snap={"model": "旧模型", "prompt_version": "p-old"},
    )
    monkeypatch.setattr(
        "app.routers.review.load_model_config",
        lambda session: ({"id": 3, "name": "glint-m4"}, None),
    )
    monkeypatch.setattr(
        "app.routers.review.screen",
        lambda cfg, title, author, content: ScreenResult(
            "pass", 0.91, "新理由", ["露营", "装备"], SNAP
        ),
    )

    response = client.post(f"/api/v1/review/items/{item.id}/ai-rerun", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "AI 初筛已重跑"
    data = response.json()["data"]
    assert data["ai"]["status"] == "pass"
    assert data["ai"]["score"] == 0.91
    assert data["ai"]["reason"] == "新理由"
    assert data["ai"]["suggestedTags"] == ["露营", "装备"]
    assert data["ai"]["model"] == "glint-gpt-4-ai"
    assert data["ai"]["promptVersion"] == "p-12345678"
    assert data["ai"]["ranAt"] is not None

    db.expire_all()
    assert db.get(ReviewItem, item.id).ai_model_id == 3


def test_ai_rerun_marks_timeout_without_model(client, auth_headers, db, monkeypatch):
    item = _add(db, ai_status="pending")
    monkeypatch.setattr(
        "app.routers.review.load_model_config", lambda session: (None, "没有启用的模型")
    )

    response = client.post(f"/api/v1/review/items/{item.id}/ai-rerun", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "没有启用的模型"
    data = response.json()["data"]
    assert data["ai"]["status"] == "timeout"
    assert data["ai"]["reason"] == "没有启用的模型"

    assert client.post("/api/v1/review/items/99999/ai-rerun", headers=auth_headers).status_code == 404


def test_ai_override_writes_conclusion_and_audit(client, auth_headers, db):
    item = _add(db, ai_status="pass", ai_score=0.9, ai_reason="模型理由", ai_model_snap=SNAP)

    response = client.post(
        f"/api/v1/review/items/{item.id}/ai-override",
        json={
            "status": "fail",
            "score": 1.7,
            "reason": "营销内容过多",
            "suggestedTags": ["广告", "广告"],
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["ai"]["status"] == "fail"
    assert data["ai"]["score"] == 1.0
    assert data["ai"]["reason"] == "营销内容过多"
    assert data["ai"]["suggestedTags"] == ["广告"]
    assert data["human"]["aiOverride"] is True
    assert data["aiOverride"]["reason"] == "营销内容过多"
    assert data["aiOverride"]["at"] is not None
    # 模型快照不动，覆盖只改结论
    assert data["ai"]["model"] == "glint-gpt-4-ai"
    assert data["ai"]["promptSnapshot"] == "你是内容采集审核员"

    default = client.post(
        f"/api/v1/review/items/{item.id}/ai-override",
        json={"status": "pass", "score": None},
        headers=auth_headers,
    ).json()["data"]
    assert default["ai"]["score"] is None
    assert default["ai"]["reason"] == "人工覆盖为 pass"

    assert client.post(
        f"/api/v1/review/items/{item.id}/ai-override",
        json={"status": "timeout"},
        headers=auth_headers,
    ).status_code == 400


@pytest.mark.parametrize("platform,url,is_video", [
    ("douyin", "https://www.douyin.com/video/7300000000000000001", True),
    ("bili", "https://www.bilibili.com/video/BV1xx411c7mD", True),
    ("bili", "https://www.bilibili.com/read/cv123", False),
    ("weibo", "https://weibo.com/123/Abcdef", False),
    ("douyin", "https://evil-douyin.com/video/1", False),
])
def test_ingest_marks_video_links(client, auth_headers, db, platform, url, is_video):
    # @doc BUG-012：B 站、抖音视频页入库即带视频记录，素材接口返回 isVideo，直链不落库
    item = _add(db, platform=platform, url=url, ai_status="pass", ai_model_snap=SNAP)
    assert client.post("/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers).status_code == 200
    db.expire_all()
    material = db.scalar(select(Material).where(Material.review_item_id == item.id))
    assert (material.video is not None) is is_video
    data = client.get(f"/api/v1/materials/{material.id}", headers=auth_headers).json()["data"]
    assert data.get("isVideo", False) is is_video
    assert data.get("videoUrl") is None


def test_ingest_creates_material_with_source_fields(client, auth_headers, db):
    item = _add(
        db,
        ai_status="pass",
        ai_score=0.88,
        ai_suggested_tags=["装备"],
        ai_model_snap=SNAP,
        human_status="ok",
        human_tags=["露营"],
        human_note="人工备注",
        batch_id=12,
        preset_id=7,
        stats_likes=1200,
        stats_comments=30,
        stats_shares=5,
    )

    response = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["message"] == "已入库 1 条"
    assert response.json()["data"] == {"ingested": 1, "skipped": []}

    db.expire_all()
    material = db.scalar(select(Material).where(Material.review_item_id == item.id))
    assert material is not None
    assert material.platform == "douyin"
    assert material.content_type == "article"
    assert material.title == item.title
    assert material.author == "阿屋"
    assert material.url == item.url
    assert material.tags == ["露营"]
    assert material.note == "人工备注"
    assert material.batch == "12"
    assert material.stats_likes == 1200
    assert material.stats_comments == 30
    assert material.stats_shares == 5
    assert material.starred is False
    assert material.review_item_id == item.id
    assert material.source_batch_id == 12
    assert material.source_preset_id == 7
    assert material.ai_model == "glint-gpt-4-ai"
    assert float(material.ai_score) == 0.88
    assert material.ingest_actor_id is not None
    assert material.ingest_at is not None
    assert db.get(ReviewItem, item.id).final_status == "library"

    # 已入库的条目重复入库时跳过，且不能再改
    again = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers
    )
    assert again.status_code == 200
    assert again.json()["data"] == {"ingested": 0, "skipped": [{"id": item.id, "reason": "已入库"}]}
    assert client.patch(
        f"/api/v1/review/items/{item.id}/human", json={"status": "drop"}, headers=auth_headers
    ).status_code == 400
    assert client.post(
        f"/api/v1/review/items/{item.id}/ai-rerun", headers=auth_headers
    ).status_code == 400


def test_ingest_falls_back_tags_and_rejects_missing(client, auth_headers, db):
    ai_tags = _add(db, ai_status="pass", human_status="ok", ai_suggested_tags=["装备"])
    bare = _add(db, ai_status="pass", human_status="ok")

    response = client.post(
        "/api/v1/review/items/ingest",
        json={"ids": [ai_tags.id, bare.id]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["ingested"] == 2

    db.expire_all()
    assert db.scalar(select(Material).where(Material.review_item_id == ai_tags.id)).tags == ["装备"]
    assert db.scalar(select(Material).where(Material.review_item_id == bare.id)).tags == ["未分类"]

    rejected = client.post(
        "/api/v1/review/items/ingest",
        json={"ids": [ai_tags.id, 99999]},
        headers=auth_headers,
    )
    assert rejected.status_code == 400
    assert rejected.json()["data"] == [{"id": 99999, "reason": "审核项不存在"}]
    assert client.post(
        "/api/v1/review/items/ingest", json={"ids": []}, headers=auth_headers
    ).status_code == 400


@pytest.mark.parametrize("human_status", ["pending", "drop"])
@pytest.mark.parametrize("ai_status", ["pending", "pass", "fail", "timeout"])
def test_ingest_marks_human_pass_without_prior_approval(client, auth_headers, db, human_status, ai_status):
    item = _add(
        db,
        ai_status=ai_status,
        human_status=human_status,
        human_tags=["露营"],
        human_note="人工备注",
        final_status="dropped" if human_status == "drop" else "queued",
    )
    response = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["data"] == {"ingested": 1, "skipped": []}

    db.expire_all()
    fresh = db.get(ReviewItem, item.id)
    assert fresh.ai_status == ai_status
    assert fresh.human_status == "ok"
    assert fresh.human_tags == ["露营"]
    assert fresh.human_note == "人工备注"
    assert fresh.human_actor_id is not None
    assert fresh.human_run_at is not None
    assert fresh.human_ai_override == (0 if ai_status == "pass" else 1)
    assert fresh.final_status == "library"


@pytest.mark.parametrize("cover_url", [None, "https://example.com/full-cover.jpg?size=original&token=test"])
def test_review_approval_ingest_preserves_cover_and_ai(client, auth_headers, db, cover_url):
    item = _add(
        db, cover_url=cover_url, ai_status="fail", ai_score=0.12,
        ai_reason="初筛不通过", ai_suggested_tags=["AI标签"], ai_model_snap=SNAP,
        ai_model_id=3, batch_id=12, preset_id=7, stats_likes=120,
    )
    before = client.get(f"/api/v1/review/items/{item.id}", headers=auth_headers).json()["data"]
    listed = _list(client, auth_headers).json()["data"]["items"][0]
    assert listed["coverUrl"] == before["coverUrl"] == cover_url
    approved = client.patch(
        f"/api/v1/review/items/{item.id}/human", headers=auth_headers,
        json={"status": "ok", "tags": [" 人工标签 ", "人工标签"], "note": " 人工备注 "},
    )
    assert approved.status_code == 200
    assert approved.json()["data"]["ai"] == before["ai"]
    assert approved.json()["data"]["human"]["aiOverride"] is True
    response = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["data"] == {"ingested": 1, "skipped": []}

    db.expire_all()
    material = db.scalar(select(Material).where(Material.review_item_id == item.id))
    assert material.cover_url == cover_url
    assert material.ai_model_id == 3
    assert material.ingest_actor_id == approved.json()["data"]["human"]["actorId"]
    detail = client.get(f"/api/v1/materials/{material.id}", headers=auth_headers).json()["data"]
    materials = client.get("/api/v1/materials", headers=auth_headers, params={"batch": "12"}).json()["data"]
    assert materials["items"] == [detail]
    assert detail["coverUrl"] == cover_url
    assert detail["cover"] == item.id % 6
    assert detail["tags"] == ["人工标签"]
    assert detail["note"] == "人工备注"
    assert detail["content"] == before["content"]
    assert detail["url"] == before["url"]
    assert detail["collectedAt"] == before["createdAt"]
    assert detail["stats"] == {"likes": 120, "comments": 0, "shares": 0, "collects": 0}
    assert detail["source"] == {
        "reviewItemId": item.id, "batchId": 12, "presetId": 7,
        "aiModel": SNAP["model"], "aiScore": 0.12,
        "ingestedAt": material.ingest_at.isoformat() + "+00:00",
    }
    after = client.get(f"/api/v1/review/items/{item.id}", headers=auth_headers).json()["data"]
    assert after["ai"] == before["ai"]
    approved_human = approved.json()["data"]["human"]
    assert {key: value for key, value in after["human"].items() if key != "ranAt"} == {
        key: value for key, value in approved_human.items() if key != "ranAt"
    }
    assert after["human"]["status"] == "ok"
    assert after["human"]["ranAt"] is not None
    assert after["finalStatus"] == "library"


@pytest.mark.parametrize("invalid_first", [False, True])
def test_ingest_mixed_invalid_batch_writes_nothing(client, auth_headers, db, invalid_first):
    valid = _add(db, ai_status="pass", human_status="ok", final_status="in_review")
    ids = [valid.id, 99999]
    if invalid_first:
        ids.reverse()
    before_count = db.scalar(select(func.count()).select_from(Material))
    response = client.post("/api/v1/review/items/ingest", json={"ids": ids}, headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["code"] != 0
    assert response.json()["data"] == [{"id": 99999, "reason": "审核项不存在"}]
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Material)) == before_count
    assert db.get(ReviewItem, valid.id).final_status == "in_review"
    assert db.get(ReviewItem, valid.id).human_status == "ok"


def test_ingest_duplicate_ids_and_mixed_retry_are_idempotent(client, auth_headers, db):
    first = _add(db, human_status="ok")
    second = _add(db, human_status="ok")
    third = _add(db, human_status="ok")
    ids = [second.id, first.id, second.id, first.id]
    response = client.post("/api/v1/review/items/ingest", json={"ids": ids}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"ingested": 2, "skipped": []}
    originals = db.scalars(select(Material).where(Material.review_item_id.in_(ids))).all()
    assert len(originals) == 2
    snapshot = [{column.name: getattr(row, column.name) for column in Material.__table__.columns} for row in originals]
    response = client.post(
        "/api/v1/review/items/ingest", json={"ids": [second.id, third.id, first.id, second.id]}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["data"] == {
        "ingested": 1,
        "skipped": [{"id": second.id, "reason": "已入库"}, {"id": first.id, "reason": "已入库"}],
    }
    db.expire_all()
    assert [{column.name: getattr(row, column.name) for column in Material.__table__.columns} for row in originals] == snapshot
    assert len(db.scalars(select(Material).where(Material.review_item_id.in_([first.id, second.id, third.id]))).all()) == 3


def test_ingest_existing_material_is_skipped_without_overwrite(client, auth_headers, db):
    item = _add(db, human_status="ok", cover_url="https://example.com/new.jpg")
    material = Material(
        platform="douyin", content_type="article", title="原素材", review_item_id=item.id,
        cover_url="https://example.com/original.jpg", tags=["原标签"], note="原备注",
    )
    db.add(material)
    db.commit()
    response = client.post("/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"ingested": 0, "skipped": [{"id": item.id, "reason": "已入库"}]}
    db.refresh(material)
    assert material.cover_url == "https://example.com/original.jpg"
    assert material.tags == ["原标签"]
    assert material.note == "原备注"
    assert len(db.scalars(select(Material).where(Material.review_item_id == item.id)).all()) == 1


def test_ingest_rollback_after_flush_and_retry(client, auth_headers, db):
    items = [_add(db, human_status="ok", final_status="in_review") for _ in range(2)]
    ids = [item.id for item in items]
    observed = []

    def fail_after_flush(session, context):
        count = session.scalar(select(func.count()).select_from(Material).where(Material.review_item_id.in_(ids)))
        if count:
            observed.append(count)
            assert session.scalars(select(ReviewItem.final_status).where(ReviewItem.id.in_(ids))).all() == ["library", "library"]
            raise RuntimeError("synthetic ingest failure after flush")

    event.listen(Session, "after_flush_postexec", fail_after_flush)
    try:
        with pytest.raises(RuntimeError, match="synthetic ingest failure after flush"):
            client.post("/api/v1/review/items/ingest", json={"ids": ids}, headers=auth_headers)
    finally:
        event.remove(Session, "after_flush_postexec", fail_after_flush)
    assert observed == [2]
    with SessionLocal() as verification:
        assert verification.scalar(select(func.count()).select_from(Material).where(Material.review_item_id.in_(ids))) == 0
        assert verification.scalars(select(ReviewItem.final_status).where(ReviewItem.id.in_(ids))).all() == ["in_review", "in_review"]
    retry = client.post("/api/v1/review/items/ingest", json={"ids": ids}, headers=auth_headers)
    assert retry.status_code == 200
    assert retry.json()["data"] == {"ingested": 2, "skipped": []}


@pytest.mark.parametrize("operation", ["human", "batch-human", "ai-rerun", "ai-override"])
def test_ingested_item_cannot_be_changed(client, auth_headers, db, monkeypatch, operation):
    item = _add(db, human_status="ok", ai_status="pass", ai_model_snap=SNAP)
    client.post("/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers)
    before = client.get(f"/api/v1/review/items/{item.id}", headers=auth_headers).json()["data"]

    def forbidden(*args, **kwargs):
        raise AssertionError("已入库项不得调用模型")

    monkeypatch.setattr("app.routers.review.load_model_config", forbidden)
    monkeypatch.setattr("app.routers.review.screen", forbidden)
    if operation == "batch-human":
        response = client.post(
            "/api/v1/review/items/batch-human", json={"ids": [item.id, item.id], "status": "drop"}, headers=auth_headers
        )
        assert response.status_code == 200
        assert response.json()["data"] == {"updated": 0, "skipped": [{"id": item.id, "reason": "已入库，不能再修改"}]}
    else:
        method = "PATCH" if operation == "human" else "POST"
        body = {"status": "drop"} if operation == "human" else {"status": "fail"}
        response = client.request(method, f"/api/v1/review/items/{item.id}/{operation}", json=body, headers=auth_headers)
        assert response.status_code == 400
    after = client.get(f"/api/v1/review/items/{item.id}", headers=auth_headers).json()["data"]
    assert after == before


@pytest.mark.parametrize("operation", ["ingest", "batch-human", "delete", "human", "ai-rerun", "ai-override"])
def test_write_routes_lock_unique_ids_in_order_with_mysql_for_update(client, auth_headers, db, monkeypatch, operation):
    items = [_add(db, human_status="ok") for _ in range(2)]
    ids = [items[1].id, items[0].id, items[1].id]
    statements = []

    def record_lock(state):
        if state.is_select:
            compiled = state.statement.compile(dialect=mysql.dialect())
            if "FOR UPDATE" in str(compiled):
                assert "WHERE review_items.id = %s FOR UPDATE" in str(compiled)
                assert state.execution_options.get("populate_existing") is True
                statements.append(compiled.params["id_1"])

    monkeypatch.setattr("app.routers.review.load_model_config", lambda session: (None, "离线测试"))
    event.listen(Session, "do_orm_execute", record_lock)
    try:
        if operation in ("ingest", "batch-human", "delete"):
            response = client.post(
                f"/api/v1/review/items/{operation}", json={"ids": ids, "status": "ok"}, headers=auth_headers
            )
            expected = sorted(set(ids))
        else:
            response = client.request(
                "PATCH" if operation == "human" else "POST",
                f"/api/v1/review/items/{items[1].id}/{operation}",
                json={"status": "ok" if operation == "human" else "pass"}, headers=auth_headers,
            )
            expected = [items[1].id]
    finally:
        event.remove(Session, "do_orm_execute", record_lock)
    assert response.status_code == 200
    assert statements == expected
    if operation == "batch-human":
        assert response.json()["data"] == {"updated": 2, "skipped": []}
    if operation == "delete":
        assert response.json()["data"] == {"deleted": 2, "skipped": []}


def test_locked_item_refreshes_identity_map_before_validation(db):
    item = _add(db, human_status="ok", final_status="in_review")
    db.execute(
        update(ReviewItem).where(ReviewItem.id == item.id).values(human_status="drop", final_status="dropped"),
        execution_options={"synchronize_session": False},
    )
    db.commit()
    assert item.human_status == "ok"
    locked = _get_item(db, item.id, for_update=True)
    assert locked is item
    assert locked.human_status == "drop"
    assert locked.final_status == "dropped"


@pytest.mark.parametrize("authorized", [False, True])
def test_ingest_authorization_failure_has_no_writes(client, viewer_headers, db, authorized):
    item = _add(db, human_status="ok", final_status="in_review")
    response = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=viewer_headers if authorized else {}
    )
    assert response.status_code == (403 if authorized else 401)
    db.refresh(item)
    assert item.final_status == "in_review"
    assert db.scalar(select(Material.id).where(Material.review_item_id == item.id)) is None


def test_delete_items_hard_deletes_and_protects_library(client, auth_headers, db):
    batch = CollectBatch(
        name="删除用例批次",
        platform="douyin",
        content_type="article",
        tool_name="关键词搜索",
        endpoint="/api/search",
        owner="测试",
        total=5,
        collected=5,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    gone_url = "https://www.douyin.com/video/delete-case"
    gone = _add(db, ai_status="pass", batch_id=batch.id, url=gone_url)
    gone_fail = _add(db, ai_status="fail", batch_id=batch.id)
    library = _add(db, human_status="ok", final_status="library", batch_id=batch.id)
    backed = _add(db, human_status="ok", final_status="in_review", batch_id=batch.id)
    material = Material(
        platform="douyin", content_type="article", title="手工素材", review_item_id=backed.id
    )
    db.add(material)
    db.commit()
    batch_id = batch.id
    gone_id, gone_fail_id = gone.id, gone_fail.id
    library_id, backed_id = library.id, backed.id
    material_id = material.id

    response = client.post(
        "/api/v1/review/items/delete",
        json={"ids": [gone_fail_id, gone_id, library_id, backed_id, gone_id, 999999]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"] == {
        "deleted": 2,
        "skipped": [
            {"id": library_id, "reason": "已入库，不能删除"},
            {"id": backed_id, "reason": "已入库，不能删除"},
            {"id": 999999, "reason": "审核项不存在"},
        ],
    }

    db.expire_all()
    assert db.get(ReviewItem, gone_id) is None
    assert db.get(ReviewItem, gone_fail_id) is None
    assert db.get(ReviewItem, library_id) is not None
    assert db.get(ReviewItem, backed_id) is not None
    assert db.get(Material, material_id) is not None
    assert db.get(CollectBatch, batch_id).collected == 5
    assert _list(client, auth_headers).json()["data"]["total"] == 0

    again = _add(db, ai_status="pass", url=gone_url)
    assert again.id != gone_id


def test_delete_items_validates_input_and_is_idempotent(client, auth_headers, viewer_headers, db):
    item = _add(db, ai_status="pass")
    item_id = item.id
    empty = client.post("/api/v1/review/items/delete", json={"ids": []}, headers=auth_headers)
    assert empty.status_code == 400
    assert empty.json()["message"] == "请选择要删除的审核项"
    assert (
        client.post(
            "/api/v1/review/items/delete", json={"ids": [item_id]}, headers=viewer_headers
        ).status_code
        == 403
    )
    assert client.post("/api/v1/review/items/delete", json={"ids": [item_id]}).status_code == 401
    db.expire_all()
    assert db.get(ReviewItem, item_id) is not None

    first = client.post(
        "/api/v1/review/items/delete", json={"ids": [item_id]}, headers=auth_headers
    )
    assert first.status_code == 200
    assert first.json()["data"] == {"deleted": 1, "skipped": []}

    second = client.post(
        "/api/v1/review/items/delete", json={"ids": [item_id]}, headers=auth_headers
    )
    assert second.status_code == 200
    assert second.json()["data"] == {
        "deleted": 0,
        "skipped": [{"id": item_id, "reason": "审核项不存在"}],
    }
    db.expire_all()
    assert db.get(ReviewItem, item_id) is None


def test_list_hides_item_after_ingest(client, auth_headers, db):
    item = _add(db, ai_status="pass")
    assert _list(client, auth_headers).json()["data"]["total"] == 1
    ingested = client.post(
        "/api/v1/review/items/ingest", json={"ids": [item.id]}, headers=auth_headers
    )
    assert ingested.json()["data"] == {"ingested": 1, "skipped": []}
    data = _list(client, auth_headers).json()["data"]
    assert data["total"] == 0
    assert data["counts"] == {"all": 0, "ai_pass": 0, "ai_fail": 0, "ai_timeout": 0}


def test_review_list_hides_items_duplicating_materials(client, auth_headers, db):
    """@doc REQ-026 R1/R2/R4：素材库同渠道同链接的审核项不显示，跨渠道与无链接素材不隐藏。"""
    same = _add(db, ai_status="pass", ai_model_snap=SNAP)
    other_channel = _add(
        db, platform="xhs", ai_status="fail", ai_model_snap=SNAP, url=same.url
    )
    plain = _add(db, ai_status="timeout")
    db.add(
        Material(
            platform="douyin",
            content_type="article",
            cover=0,
            title="库内同链接",
            tags=[],
            url=same.url,
        )
    )
    db.add(
        Material(
            platform="bili",
            content_type="article",
            cover=0,
            title="其他渠道同链接",
            tags=[],
            url=other_channel.url,
        )
    )
    db.add(
        Material(
            platform="douyin",
            content_type="article",
            cover=0,
            title="无链接素材",
            tags=[],
            url=None,
        )
    )
    db.commit()

    data = _list(client, auth_headers).json()["data"]
    visible = [item["id"] for item in data["items"]]
    assert same.id not in visible
    assert other_channel.id in visible
    assert plain.id in visible
    assert data["total"] == 2
    assert data["counts"] == {"all": 2, "ai_pass": 0, "ai_fail": 1, "ai_timeout": 1}
    assert sum(group["total"] for group in data["modelDistribution"]) == 2

    # 去重后的集合才参与状态筛选：重复项在任何状态下都不出现
    assert _list(client, auth_headers, status="ai_pass").json()["data"]["total"] == 0

    # 列表只隐藏不删数据
    db.expire_all()
    assert db.get(ReviewItem, same.id) is not None
