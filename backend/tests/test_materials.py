import pytest
from sqlalchemy import select

from app.models.material import Material, MaterialComment


MATERIAL_FIELDS = {
    "id",
    "platform",
    "type",
    "cover",
    "coverUrl",
    "images",
    "viral",
    "title",
    "author",
    "tags",
    "content",
    "url",
    "note",
    "batch",
    "stats",
    "collectedAt",
    "starred",
    "source",
}
# @doc REQ-013 R25：审核入库来源留痕；手动新增与种子素材这些字段为空
SOURCE_FIELDS = {"reviewItemId", "batchId", "presetId", "aiModel", "aiScore", "ingestedAt"}
SEEDED_TOTAL = 10
ALL_SIZE = 50


def test_material_comments(client, db, viewer_headers):
    first, second = db.scalars(select(Material.id).limit(2)).all()
    url = f"/api/v1/materials/{first}/comments"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=viewer_headers).json()["data"]["items"] == []
    for i, parent in enumerate([None, None, 1, 3], 1):
        db.add(MaterialComment(id=i, material_id=first, parent_id=parent, content=str(i)))
        db.flush()
    db.add(MaterialComment(material_id=second, content="另一篇"))
    db.commit()
    data = client.get(url, headers=viewer_headers, params={"size": 1}).json()["data"]
    assert (data["total"], data["collectedTotal"]) == (2, 4)
    assert [r["replyCount"] for r in data["items"]] == [1]
    assert client.get(url + "?page=2&size=1", headers=viewer_headers).json()["data"]["items"][0]["id"] == 2
    for parent, child in [(1, 3), (3, 4)]:
        items = client.get(url, headers=viewer_headers, params={"parentId": parent}).json()["data"]["items"]
        assert [(r["parentId"], r["id"]) for r in items] == [(parent, child)]
    for mid in [second, 999999]:
        assert client.get(f"/api/v1/materials/{mid}/comments?parentId=1", headers=viewer_headers).status_code == 404


def _list(client, headers, **params):
    response = client.get("/api/v1/materials", headers=headers, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    return body["data"]


def _items(client, headers, **params):
    return _list(client, headers, size=ALL_SIZE, **params)["items"]


def test_list_requires_token(client):
    assert client.get("/api/v1/materials").status_code == 401


def test_list_returns_seeded_materials_paged(client, auth_headers):
    data = _list(client, auth_headers)
    assert data["total"] == SEEDED_TOTAL
    assert data["page"] == 1
    assert data["size"] == 9
    assert len(data["items"]) == 9
    for item in data["items"]:
        assert set(item) == MATERIAL_FIELDS
        assert set(item["stats"]) == {"likes", "comments", "shares", "collects"}
        assert set(item["source"]) == SOURCE_FIELDS
        assert item["type"] in ("article", "comment")
        assert item["collectedAt"].endswith("+00:00")

    second = _list(client, auth_headers, page=2)
    assert second["total"] == SEEDED_TOTAL
    assert second["page"] == 2
    assert len(second["items"]) == SEEDED_TOTAL - 9
    first_ids = {item["id"] for item in data["items"]}
    assert not first_ids & {item["id"] for item in second["items"]}


def test_list_filters_by_platform_type_tag_batch(client, auth_headers):
    xhs = _items(client, auth_headers, platform="xhs")
    assert len(xhs) == 2
    assert {item["platform"] for item in xhs} == {"xhs"}

    comments = _items(client, auth_headers, type="comment")
    assert len(comments) == 4
    assert {item["type"] for item in comments} == {"comment"}

    tagged = _items(client, auth_headers, tag="视觉灵感")
    assert len(tagged) == 2
    assert all("视觉灵感" in item["tags"] for item in tagged)

    batch = _items(client, auth_headers, batch="b1")
    assert len(batch) == 2
    assert {item["batch"] for item in batch} == {"b1"}

    combined = _items(client, auth_headers, platform="xhs", type="comment")
    assert len(combined) == 1
    assert combined[0]["title"].startswith("求链接")

    assert _items(client, auth_headers, platform="baidu") == []
    assert _items(client, auth_headers, tag="不存在的标签") == []


def test_list_keyword_hits_title_author_content_note_tags(client, auth_headers):
    assert [item["title"] for item in _items(client, auth_headers, q="赛博朋克")] == [
        "一支视频讲透赛博朋克的视觉语法"
    ]
    # 标签命中
    assert len(_items(client, auth_headers, q="用户语言")) == 2
    # 备注命中
    assert [item["author"] for item in _items(client, auth_headers, q="头图版式")] == [
        "苔藓与光"
    ]
    # 作者命中且忽略大小写
    assert len(_items(client, auth_headers, q="zine")) == 1
    # 关键词与筛选叠加后仍按匹配结果分页
    data = _list(client, auth_headers, q="用户", size=1)
    assert data["total"] == len(_items(client, auth_headers, q="用户"))
    assert len(data["items"]) == 1


def test_list_sorts(client, auth_headers):
    newest = _items(client, auth_headers, sort="new")
    assert [item["collectedAt"] for item in newest] == sorted(
        (item["collectedAt"] for item in newest), reverse=True
    )

    hot = _items(client, auth_headers, sort="hot")
    likes = [item["stats"]["likes"] for item in hot]
    assert likes == sorted(likes, reverse=True)
    assert hot[0]["stats"]["likes"] == 96200

    old = _items(client, auth_headers, sort="old")
    assert [item["collectedAt"] for item in old] == sorted(
        item["collectedAt"] for item in old
    )
    assert old[0]["title"].startswith("一个人的编辑部")

    by_title = _items(client, auth_headers, sort="title")
    titles = [item["title"] for item in by_title]
    assert titles == sorted(titles)


def test_list_rejects_invalid_type_and_sort(client, auth_headers):
    assert client.get(
        "/api/v1/materials", headers=auth_headers, params={"type": "video"}
    ).status_code == 400
    assert client.get(
        "/api/v1/materials", headers=auth_headers, params={"sort": "random"}
    ).status_code == 400
    assert client.get(
        "/api/v1/materials", headers=auth_headers, params={"page": 0}
    ).status_code == 422


def test_detail_returns_single_material(client, auth_headers):
    listed = _items(client, auth_headers)[0]
    response = client.get(f"/api/v1/materials/{listed['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == listed

    missing = client.get("/api/v1/materials/99999", headers=auth_headers)
    assert missing.status_code == 404
    assert missing.json()["code"] != 0


def test_create_material(client, auth_headers):
    response = client.post(
        "/api/v1/materials",
        json={
            "platform": "douyin",
            "type": "article",
            "title": "  手动补录的一条素材  ",
            "author": "测试作者",
            "content": "正文摘录",
            "url": "https://example.com/new",
            "note": "备注",
            "tags": ["种草", " "],
            "batch": "b9",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == MATERIAL_FIELDS
    assert data["title"] == "手动补录的一条素材"
    assert data["platform"] == "douyin"
    assert data["type"] == "article"
    assert data["tags"] == ["种草"]
    assert data["batch"] == "b9"
    assert data["stats"] == {"likes": 0, "comments": 0, "shares": 0, "collects": 0}
    assert not data["viral"] and data["images"] == []
    assert data["starred"] is False
    assert data["source"] == {key: None for key in SOURCE_FIELDS}
    assert data["coverUrl"] is None

    assert _list(client, auth_headers)["total"] == SEEDED_TOTAL + 1
    detail = client.get(f"/api/v1/materials/{data['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["data"] == data


def test_create_material_falls_back_to_prototype_defaults(client, auth_headers):
    response = client.post(
        "/api/v1/materials",
        json={"platform": "xhs", "type": "comment", "title": "只有标题"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["author"] == "未标注作者"
    assert data["tags"] == ["未分类"]
    assert data["content"] == "（暂无正文摘录）"
    assert data["url"] == "https://example.com/item"
    assert data["note"] == "（暂无备注）"
    assert data["batch"] is None


def test_create_material_rejects_bad_input(client, auth_headers):
    base = {"platform": "xhs", "type": "article", "title": "标题"}
    for payload in (
        {**base, "title": "   "},
        {**base, "type": "video"},
        {**base, "platform": "unknown"},
    ):
        response = client.post("/api/v1/materials", json=payload, headers=auth_headers)
        assert response.status_code == 400
        assert response.json()["code"] != 0
    assert client.post("/api/v1/materials", json={"title": "缺字段"}, headers=auth_headers).status_code == 422
    assert _list(client, auth_headers)["total"] == SEEDED_TOTAL


def test_create_material_requires_write_perm(client, viewer_headers):
    response = client.post(
        "/api/v1/materials",
        json={"platform": "xhs", "type": "article", "title": "无权限"},
        headers=viewer_headers,
    )
    assert response.status_code == 403
    assert response.json()["code"] != 0


def test_star_toggle(client, auth_headers):
    target = next(
        item for item in _items(client, auth_headers) if item["starred"] is False
    )
    url = f"/api/v1/materials/{target['id']}/star"

    on = client.patch(url, json={"starred": True}, headers=auth_headers)
    assert on.status_code == 200
    assert on.json()["data"]["starred"] is True

    off = client.patch(url, json={"starred": False}, headers=auth_headers)
    assert off.status_code == 200
    assert off.json()["data"]["starred"] is False

    flipped = client.patch(url, headers=auth_headers)
    assert flipped.status_code == 200
    assert flipped.json()["data"]["starred"] is True

    detail = client.get(url.replace("/star", ""), headers=auth_headers)
    assert detail.json()["data"]["starred"] is True

    missing = client.patch(
        "/api/v1/materials/99999/star", json={"starred": True}, headers=auth_headers
    )
    assert missing.status_code == 404


def test_star_requires_login(client, auth_headers):
    target = _items(client, auth_headers)[0]
    response = client.patch(f"/api/v1/materials/{target['id']}/star", json={"starred": True})
    assert response.status_code == 401


def test_viewer_can_read_and_star(client, viewer_headers):
    assert _list(client, viewer_headers)["total"] == SEEDED_TOTAL
    target = _items(client, viewer_headers)[0]
    response = client.patch(
        f"/api/v1/materials/{target['id']}/star",
        json={"starred": not target["starred"]},
        headers=viewer_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["starred"] is not target["starred"]


@pytest.mark.parametrize("cover_url", [None, "", "http://example.com/cover.jpg", "https://example.com/cover.jpg?a=1&b=2"])
def test_cover_url_matches_storage_in_list_detail_and_star(client, auth_headers, db, cover_url):
    material = db.scalar(select(Material).order_by(Material.id))
    material.cover_url = cover_url
    db.commit()

    listed = next(item for item in _items(client, auth_headers) if item["id"] == material.id)
    detail = client.get(f"/api/v1/materials/{material.id}", headers=auth_headers)
    starred = client.patch(f"/api/v1/materials/{material.id}/star", headers=auth_headers)

    assert detail.status_code == starred.status_code == 200
    assert detail.json()["data"] == listed
    for data in (listed, detail.json()["data"], starred.json()["data"]):
        assert set(data) == MATERIAL_FIELDS
        assert data["coverUrl"] == cover_url
        assert data["cover"] == material.cover
    db.refresh(material)
    assert material.cover_url == cover_url
