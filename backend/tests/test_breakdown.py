import json
from unittest.mock import Mock

import httpx
import pytest
from sqlalchemy import select

from app.core.breakdown import generate, recover_tasks
from app.core.responses import ApiError
from app.core.security import encrypt_secret
from app.models.material import (
    BreakdownTiming, Material, MaterialBreakdown, MaterialBreakdownTask, MaterialComment, MaterialMedia, MaterialSummary,
    MaterialTemplate, MaterialVideo,
)
from app.models.model import BreakdownSetting, Model


COMMON = ("topic", "hook", "structure", "spread", "conversion", "data")
FIELDS = {key: f"内容-{key}" for key in COMMON + (
    "headline", "layout", "density", "images", "value", "search", "comments",
)}
VIDEO = {key: f"内容-{key}" for key in COMMON + (
    "first3", "density", "emotion", "editing", "audiovisual", "persona", "ending",
)}
MATERIALS = "/api/v1/materials"
COUNT = "/api/v1/breakdown/pending-count"
TEMPLATES = "/api/v1/templates"


def reply(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.fixture
def chat(db, monkeypatch):
    model = Model(name="独立模型", model_name="offline", api_key=encrypt_secret("fake"),
                  base_url="https://example.invalid/v1", enabled=False)
    db.add(model)
    db.flush()
    db.add(BreakdownSetting(model_id=model.id, prompt="自定义指令"))
    db.commit()
    mock = Mock(return_value=reply(json.dumps(FIELDS)))
    monkeypatch.setattr(httpx, "post", mock)
    return mock


@pytest.fixture
def no_video_job(monkeypatch):
    """@doc REQ-037：视频管线在 test_video_breakdown.py 覆盖，这里固定走纯文本拆解。"""
    from app.core import breakdown

    monkeypatch.setattr(breakdown, "_video_job", lambda db, material: None)


def submit(client, path, **body):
    """提交拆解任务：后台任务在 TestClient 返回前已跑完，随后 GET 取最终状态。"""
    response = client.post(path, json=body)
    assert response.status_code == 200
    return client.get(path).json()["data"]


def test_legacy_upgrade(client, db, auth_headers, chat):
    material = db.scalar(select(Material))
    old = {'titleFormula': '旧公式', 'opening': '开头'}
    db.add(MaterialBreakdown(material_id=material.id, fields=old, model_id=1, model_name='old', system_prompt='old'))
    db.commit()
    path = f'{MATERIALS}/{material.id}/breakdown'
    client.headers.update(auth_headers)
    assert client.post(path, json={}).json()['data']['task'] is None
    assert submit(client, path)['fields'] == old
    chat.return_value = reply('{}')
    data = submit(client, path, upgrade=True)
    assert data['fields'] == old
    assert data['task'] == {'status': 'failed', 'error': '拆解结果需包含对应类型的十三个非空文本字段'}
    chat.return_value = reply(json.dumps(FIELDS))
    for _ in range(2):
        data = submit(client, path, upgrade=True)
        assert data['fields'] == FIELDS and data['task'] is None
    assert chat.call_count == 2


def test_video_summary_filters_and_idempotency(client, db, auth_headers, chat, no_video_job):
    material = db.scalar(select(Material).order_by(Material.collected_at, Material.id))
    material.video = MaterialVideo(video_url=None)
    material.media = MaterialMedia(viral_note_id="abc", source_url="https://example.invalid", collects=25)
    material.stats_likes, material.stats_comments, material.stats_shares = 100, 10, 3
    db.add(MaterialComment(material_id=material.id, content="想知道后续", likes=100))
    db.commit()
    path = f"{MATERIALS}/{material.id}"
    client.headers.update(auth_headers)
    empty = {"fields": None, "clips": None, "tplId": None, "aiSummary": None, "task": None}
    assert client.get(path + "/breakdown").json()["data"] == empty
    assert client.get(COUNT).json()["data"] == {"count": 1}
    chat.return_value = reply("简洁总结。")
    for _ in range(2):
        assert client.post(path + "/summary").json()["data"] == {"aiSummary": "简洁总结。"}
    assert db.get(MaterialSummary, material.id).text == "简洁总结。"
    assert "decomposed" not in client.get(path).json()["data"]
    assert client.get(COUNT).json()["data"] == {"count": 1}
    assert "想知道后续" not in chat.call_args.kwargs["json"]["messages"][1]["content"]
    video = dict(VIDEO, segments=["提问", "铺垫", "证据不足"])
    chat.return_value = reply(json.dumps(video))
    body = {"duration": 11.2, "evidence": "0秒近景：有问题吗？"}
    result = submit(client, path + "/breakdown", **body)
    timing = result['timing']
    assert timing['startedAt'] <= timing['completedAt'] and timing['elapsedSeconds'] >= 0
    assert client.get(MATERIALS + '?decomposition=done').json()['data']['items'][0]['timing'] == timing
    assert result == {"timing": timing, "fields": video, "tplId": None, "aiSummary": "简洁总结。", "task": None, "clips": {
        "duration": 11.2, "first3": [0, 3], "segments": [[0, 5], [5, 10], [10, 11.2]],
    }}
    assert submit(client, path + "/breakdown", duration=55) == result
    assert chat.call_count == 2
    assert chat.call_args.args == ("https://example.invalid/v1/chat/completions",)
    messages = chat.call_args.kwargs["json"]["messages"]
    assert messages[0]["role"] == "system"
    prompt = messages[0]["content"]
    assert prompt.startswith("自定义指令\n")
    assert "不得虚构画面" in prompt and "事实与推断" in prompt and "未提供封面" in prompt
    assert "第二钩子" in prompt and "严格为 3 项" in prompt
    source = json.loads(messages[1]["content"].split("\n", 1)[1])
    assert source["标题"] == material.title and source["补充证据"] == body["evidence"]
    assert source["时间区间（秒）"] == result["clips"]
    assert source["互动数比例"] == {"评论/点赞": "10.00%", "分享/点赞": "3.00%", "收藏/点赞": "25.00%"}
    assert {"内容": "想知道后续", "点赞": 100} in source["本地评论样本"]
    saved = db.get(MaterialBreakdown, material.id)
    assert (saved.model_name, saved.system_prompt) == ("offline", prompt)
    assert client.get(COUNT).json()["data"] == {"count": 0}
    done = client.get(MATERIALS + "?decomposition=done&size=1").json()["data"]
    assert done["total"] == 1
    assert "task" not in done["items"][0]
    assert done["items"][0]["decomposed"] and done["items"][0]["aiSummary"] == "简洁总结。"
    assert client.get(MATERIALS + "?decomposition=pending&viral=true").json()["data"]["total"] == 0
    assert client.get(MATERIALS + "?decomposition=pending").json()["data"]["total"] == 9


def test_article_template_lifecycle(client, db, auth_headers, chat):
    material = db.scalar(select(Material))
    path = f"{MATERIALS}/{material.id}"
    client.headers.update(auth_headers)
    assert client.post(path + "/template").status_code == 400
    result = submit(client, path + "/breakdown", duration=30)
    assert result["fields"] == FIELDS and result["clips"] is None
    template = client.post(path + "/template").json()["data"]
    assert template == {
        "id": template["id"], "materialId": material.id, "name": material.title[:10] + " · 模板",
        "formula": "内容-headline → 内容-structure → 内容-conversion", "tags": material.tags, "status": "draft", "uses": 0,
    }
    assert client.get(path + "/breakdown").json()["data"]["tplId"] == template["id"]
    for action, status, uses in [("enable", "enabled", 0), ("use", "enabled", 1),
                                 ("use", "enabled", 2), ("disable", "disabled", 2)]:
        template.update(status=status, uses=uses)
        response = client.patch(f"{TEMPLATES}/{template['id']}", json={"action": action})
        assert response.json()["data"] == template
    assert client.patch(f"{TEMPLATES}/{template['id']}", json={"action": "use"}).status_code == 400
    assert client.post(path + "/template").json()["data"] == template
    assert client.get(TEMPLATES).json()["data"] == [template]
    assert chat.call_count == 1


@pytest.mark.parametrize("duration,clips", [
    (None, None),
    (2, {"duration": 2, "first3": [0, 2], "segments": [[0, 2]]}),
    (10, {"duration": 10, "first3": [0, 3], "segments": [[0, 5], [5, 10]]}),
])
def test_video_segments(client, db, auth_headers, chat, no_video_job, duration, clips):
    material = db.scalar(select(Material))
    material.video = MaterialVideo(video_url=None)
    db.commit()
    path = f"{MATERIALS}/{material.id}/breakdown"
    client.headers.update(auth_headers)
    items = ["无法判断"] * (len(clips["segments"]) if clips else 0)
    for invalid in (VIDEO, dict(VIDEO, segments="x"), dict(VIDEO, segments=items + ["多余"]),
                    dict(VIDEO, segments=[" "] * len(items)) if items else FIELDS):
        chat.return_value = reply(json.dumps(invalid))
        data = submit(client, path, duration=duration)
        assert data["fields"] is None and data["task"]["status"] == "failed"
        assert db.get(MaterialBreakdown, material.id) is None
    chat.return_value = reply(json.dumps(dict(VIDEO, segments=items)))
    result = submit(client, path, duration=duration)
    assert result["task"] is None and result["clips"] == clips and result["fields"]["segments"] == items


def test_article_evidence_limits(client, db, auth_headers, chat):
    material = db.scalar(select(Material))
    material.stats_likes = 0
    db.commit()
    path = f"{MATERIALS}/{material.id}/breakdown"
    client.headers.update(auth_headers)
    evidence = "图一" * 10000
    assert client.post(path, json={"evidence": evidence + "x"}).status_code == 422
    chat.assert_not_called()
    assert submit(client, path, evidence=evidence)["fields"] == FIELDS
    source = json.loads(chat.call_args.kwargs["json"]["messages"][1]["content"].split("\n", 1)[1])
    assert source["补充证据"] == evidence and source["互动数比例"] == {}
    assert source["收藏"] is None and "时间区间（秒）" not in source


def test_legacy_template(client, db, auth_headers):
    mid = db.scalar(select(Material.id))
    db.add(MaterialBreakdown(material_id=mid, model_id=1, model_name="旧模型", system_prompt="旧提示",
                             fields={"titleFormula": "旧公式", "opening": "旧开头"}))
    db.commit()
    template = client.post(f"{MATERIALS}/{mid}/template", headers=auth_headers).json()["data"]
    assert template["formula"] == "旧公式 → 旧开头"


@pytest.mark.parametrize("action", ["breakdown", "summary"])
def test_in_flight_duplicate(client, db, auth_headers, chat, action):
    material = db.scalar(select(Material))
    url = f"{MATERIALS}/{material.id}/{action}"

    def while_pending(*args, **kwargs):
        # 内存 SQLite 复用连接，第二次提交直接从生成入口模拟，避免关闭首个请求的事务。
        with pytest.raises(ApiError) as exc:
            generate(db, material, summary=action == "summary")
        assert exc.value.status == 409
        return reply(json.dumps(FIELDS) if action == "breakdown" else "一句总结。")

    chat.side_effect = while_pending
    assert client.post(url, headers=auth_headers, json={}).status_code == 200
    assert chat.call_count == 1


def test_failure_does_not_mark_done(client, db, auth_headers, chat):
    mid = db.scalar(select(Material.id))
    path = f"{MATERIALS}/{mid}/breakdown"
    client.headers.update(auth_headers)
    for bad in ["not-json", "{}", "[]", json.dumps(dict(FIELDS, hook=" ")),
                json.dumps(dict(FIELDS, images=[])), json.dumps(dict(FIELDS, segments=[])), json.dumps(dict(FIELDS, extra="x"))]:
        chat.return_value = reply(bad)
        data = submit(client, path)
        assert data["fields"] is None and data["task"]["status"] == "failed" and data["task"]["error"]
        assert db.get(MaterialBreakdown, mid) is None
    chat.side_effect = httpx.ReadTimeout("timeout")
    assert submit(client, path)["task"] == {"status": "failed", "error": "拆解模型连接失败，请稍后重试"}
    chat.side_effect = RuntimeError("sk-secret-key")
    task = submit(client, path)["task"]
    assert task == {"status": "failed", "error": "拆解失败，请稍后重试"}
    chat.side_effect = None
    chat.return_value = reply(json.dumps(FIELDS))
    data = submit(client, path, duration=None)
    assert data["fields"] == FIELDS and data["task"] is None
    assert db.get(MaterialBreakdownTask, mid) is None


def test_task_visible_while_running_and_listed(client, db, auth_headers, chat):
    mids = list(db.scalars(select(Material.id).order_by(Material.id).limit(3)))
    path = f"{MATERIALS}/{mids[0]}/breakdown"
    client.headers.update(auth_headers)
    seen = []

    def during(*args, **kwargs):
        # 共用内存连接，不能在模型调用期间再发请求（会话关闭会回滚占位事务），只读任务行。
        seen.append(db.execute(select(MaterialBreakdownTask.status)).scalars().all())
        return reply(json.dumps(FIELDS))

    chat.side_effect = during
    response = client.post(path, json={})
    assert response.json()["data"]["task"] == {"status": "running", "error": None}
    timing = response.json()['data']['timing']
    assert timing['startedAt'] and timing['completedAt'] is None and timing['elapsedSeconds'] >= 0
    assert seen == [["running"]]
    after = client.get(MATERIALS + "?decomposition=running").json()["data"]
    assert after["total"] == 0
    assert client.get(MATERIALS + "?decomposition=done").json()["data"]["total"] == 1
    # 失败任务仍列为拆解中并带错误，不计入待拆解，可再次提交重试
    db.add(MaterialBreakdownTask(material_id=mids[1], status="failed", error="模型失败"))
    db.add(MaterialBreakdownTask(material_id=mids[2], status="running"))
    db.commit()
    running = client.get(MATERIALS + "?decomposition=running").json()["data"]
    assert {i["id"]: i["task"] for i in running["items"]} == {
        mids[2]: {"status": "running", "error": None},
    }
    assert client.get(MATERIALS + "?decomposition=pending").json()["data"]["total"] == 7
    assert client.post(f"{MATERIALS}/{mids[2]}/breakdown", json={}).status_code == 409
    chat.side_effect = None
    data = submit(client, f"{MATERIALS}/{mids[1]}/breakdown")
    assert data["fields"] == FIELDS and data["task"] is None


def test_recover_tasks(db):
    mids = list(db.scalars(select(Material.id).order_by(Material.id).limit(2)))
    db.add_all([MaterialBreakdownTask(material_id=mids[0], status="running"),
                MaterialBreakdownTask(material_id=mids[1], status="failed", error="旧错误")])
    db.commit()
    recover_tasks(db)
    db.expire_all()
    assert db.get(MaterialBreakdownTask, mids[0]).status == "failed"
    assert db.get(MaterialBreakdownTask, mids[0]).error == "服务重启，拆解中断，请重试"
    assert db.get(MaterialBreakdownTask, mids[1]).error == "旧错误"


def test_delete_template(client, db, auth_headers, viewer_headers, chat):
    mid = db.scalar(select(Material.id))
    path = f"{MATERIALS}/{mid}"
    assert client.post(path + "/breakdown", json={}, headers=auth_headers).status_code == 200
    template = client.post(path + "/template", headers=auth_headers).json()["data"]
    url = f"{TEMPLATES}/{template['id']}"
    assert client.delete(url).status_code == 401
    assert client.delete(url, headers=viewer_headers).status_code == 403
    assert client.delete(TEMPLATES + "/999999", headers=auth_headers).status_code == 404
    response = client.delete(url, headers=auth_headers)
    assert response.status_code == 200 and response.json()["data"] is None
    assert client.get(TEMPLATES, headers=auth_headers).json()["data"] == []
    assert client.delete(url, headers=auth_headers).status_code == 404
    data = client.get(path + "/breakdown", headers=auth_headers).json()["data"]
    assert data["tplId"] is None and data["fields"] == FIELDS
    rebuilt = client.post(path + "/template", headers=auth_headers).json()["data"]
    assert rebuilt["materialId"] == mid and rebuilt["status"] == "draft"


def test_delete_breakdown(client, db, auth_headers, viewer_headers, chat, no_video_job):
    mid = db.scalar(select(Material.id))
    material = db.get(Material, mid)
    material.video = MaterialVideo(video_url=None)
    db.commit()
    path = f"{MATERIALS}/{mid}"
    url = path + "/breakdown"
    assert client.delete(url).status_code == 401
    assert client.delete(url, headers=viewer_headers).status_code == 403
    assert client.delete(f"{MATERIALS}/999999/breakdown", headers=auth_headers).status_code == 404
    assert client.delete(url, headers=auth_headers).status_code == 404
    client.headers.update(auth_headers)
    video = dict(VIDEO, segments=["提问", "铺垫", "证据不足"])
    chat.return_value = reply(json.dumps(video))
    result = submit(client, url, duration=11.2)
    assert result["fields"] == video and result["timing"]["completedAt"] and result["task"] is None
    template = client.post(path + "/template").json()["data"]
    chat.return_value = reply("一句总结。")
    assert client.post(path + "/summary").json()["data"] == {"aiSummary": "一句总结。"}
    assert client.get(MATERIALS + "?decomposition=done").json()["data"]["total"] == 1
    # 拆解中不可删除，结果原样保留；失败任务记录随结果一并删除
    db.add(MaterialBreakdownTask(material_id=mid, status="running"))
    db.commit()
    assert client.delete(url).status_code == 409
    assert db.get(MaterialBreakdown, mid) is not None
    task = db.get(MaterialBreakdownTask, mid)
    task.status, task.error = "failed", "模型失败"
    db.commit()
    response = client.delete(url)
    assert response.status_code == 200 and response.json()["data"] is None
    db.expire_all()
    assert db.get(MaterialBreakdown, mid) is None
    assert db.get(BreakdownTiming, mid) is None
    assert db.get(MaterialBreakdownTask, mid) is None
    # 素材、模板、总结与视频记录保留，素材回到待拆解
    assert db.get(Material, mid) is not None and db.get(MaterialVideo, mid) is not None
    assert db.get(MaterialTemplate, template["id"]).material_id == mid
    assert db.get(MaterialSummary, mid).text == "一句总结。"
    assert client.delete(url).status_code == 404
    assert client.get(url).json()["data"] == {
        "fields": None, "clips": None, "tplId": template["id"], "aiSummary": "一句总结。", "task": None,
    }
    assert client.get(MATERIALS + "?decomposition=done").json()["data"]["total"] == 0
    pending = client.get(MATERIALS + "?decomposition=pending&size=50").json()["data"]
    assert pending["total"] == 10 and mid in [item["id"] for item in pending["items"]]
    # 删除后可重新拆解
    chat.return_value = reply(json.dumps(video))
    again = submit(client, url, duration=11.2)
    assert again["fields"] == video and again["task"] is None
    assert client.get(MATERIALS + "?decomposition=done").json()["data"]["total"] == 1
    assert chat.call_count == 3


def test_permissions_and_unconfigured(client, db, viewer_headers, auth_headers):
    mid = db.scalar(select(Material.id))
    path = f"{MATERIALS}/{mid}"
    for url in [path + "/breakdown", COUNT, TEMPLATES]:
        assert client.get(url).status_code == 401
        assert client.get(url, headers=viewer_headers).status_code == 200
    for suffix in ["/breakdown", "/summary", "/template"]:
        assert client.post(path + suffix, headers=viewer_headers, json={}).status_code == 403
        assert client.post(path + suffix, headers=auth_headers, json={}).status_code == 400
    assert client.patch(TEMPLATES + "/1", headers=viewer_headers, json={"action": "use"}).status_code == 403
    assert client.get(MATERIALS + "/999999/breakdown", headers=auth_headers).status_code == 404
