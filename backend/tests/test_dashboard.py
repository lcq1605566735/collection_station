from collections import Counter
from datetime import timedelta

from sqlalchemy import select

from app.core.db import utcnow
from app.models.material import Material
from app.models.tool import Tool

OVERVIEW_FIELDS = {
    "materialTotal",
    "todayCollected",
    "weeklyGrowth",
    "weekly",
    "platformDist",
    "runningBatches",
    "pausedBatches",
    "recentBatches",
    "successRate",
    "alerts",
}
SEEDED_TOTAL = 10


def _overview(client, headers):
    response = client.get("/api/v1/dashboard/overview", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    return body["data"]


def test_overview_requires_token(client):
    assert client.get("/api/v1/dashboard/overview").status_code == 401


def test_overview_batch_fields_are_placeholders(client, auth_headers):
    data = _overview(client, auth_headers)
    assert set(data) == OVERVIEW_FIELDS
    # @doc ADR-001：批次本轮未实现
    assert data["runningBatches"] == 0
    assert data["pausedBatches"] == 0
    assert data["recentBatches"] == []
    assert data["successRate"] is None


def test_overview_stats_come_from_materials(client, auth_headers, db):
    materials = db.scalars(select(Material)).all()
    days = Counter(material.collected_at.date() for material in materials)
    platforms = Counter(material.platform for material in materials)
    today = utcnow().date()
    week_start = today - timedelta(days=today.weekday())

    data = _overview(client, auth_headers)
    assert data["materialTotal"] == sum(days.values()) == SEEDED_TOTAL
    assert data["todayCollected"] == days.get(today, 0)
    assert data["weeklyGrowth"] == sum(
        count for day, count in days.items() if day >= week_start
    )

    assert data["weekly"] == [
        {
            "label": (today - timedelta(days=offset)).strftime("%m-%d"),
            "value": days.get(today - timedelta(days=offset), 0),
        }
        for offset in range(6, -1, -1)
    ]
    assert data["platformDist"] == [
        {"id": platform, "count": count}
        for platform, count in sorted(platforms.items(), key=lambda item: (-item[1], item[0]))
    ]
    assert sum(item["count"] for item in data["platformDist"]) == SEEDED_TOTAL


def test_overview_counts_new_material(client, auth_headers):
    before = _overview(client, auth_headers)
    created = client.post(
        "/api/v1/materials",
        json={"platform": "douyin", "type": "article", "title": "概览统计用素材"},
        headers=auth_headers,
    )
    assert created.status_code == 200

    after = _overview(client, auth_headers)
    assert after["materialTotal"] == before["materialTotal"] + 1
    assert after["todayCollected"] == before["todayCollected"] + 1
    assert after["weeklyGrowth"] == before["weeklyGrowth"] + 1
    assert after["weekly"][-1]["value"] == before["weekly"][-1]["value"] + 1
    douyin = next(item for item in after["platformDist"] if item["id"] == "douyin")
    before_douyin = next(
        item for item in before["platformDist"] if item["id"] == "douyin"
    )
    assert douyin["count"] == before_douyin["count"] + 1


def test_alerts_are_generated_from_real_state(client, auth_headers, db):
    alerts = _overview(client, auth_headers)["alerts"]
    assert any("百度" in alert and "谷歌" in alert for alert in alerts)

    abnormal = db.scalars(select(Tool).where(Tool.status != "ok")).all()
    healthy = db.scalars(select(Tool).where(Tool.status == "ok")).all()
    tool_alerts = [alert for alert in alerts if "工具" in alert]
    assert len(tool_alerts) == (1 if abnormal else 0)
    for tool in abnormal:
        assert any(tool.name in alert and tool.status in alert for alert in tool_alerts)
    for tool in healthy:
        assert not any(tool.name in alert for alert in tool_alerts)

    db.add(
        Tool(
            name="测试解析器",
            vendor="自建",
            kind="crawler",
            platform="bili",
            status="down",
            success=0,
            calls="0",
        )
    )
    db.commit()

    updated = _overview(client, auth_headers)["alerts"]
    assert any("测试解析器" in alert and "down" in alert for alert in updated)


def test_overview_requires_library_view(client, auth_headers, viewer_headers):
    stripped = client.put(
        "/api/v1/roles/viewer/perms",
        json={"perms": ["batch.view"]},
        headers=auth_headers,
    )
    assert stripped.status_code == 200
    assert _overview(client, auth_headers)["materialTotal"] == SEEDED_TOTAL

    denied = client.get("/api/v1/dashboard/overview", headers=viewer_headers)
    assert denied.status_code == 403
    assert denied.json()["code"] != 0
