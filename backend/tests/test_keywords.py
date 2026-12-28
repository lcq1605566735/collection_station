KEYWORD_FIELDS = {"id", "keyword", "categoryId", "categoryPath", "createdAt"}
CATEGORY_FIELDS = {
    "id",
    "name",
    "parentId",
    "depth",
    "path",
    "childCount",
    "keywordCount",
    "createdAt",
}


def _add_category(client, headers, name, parent_id=None):
    payload = {"name": name}
    if parent_id is not None:
        payload["parentId"] = parent_id
    return client.post("/api/v1/keyword-categories", json=payload, headers=headers)


def _add_keyword(client, headers, keyword, category_id):
    return client.post(
        "/api/v1/keywords",
        json={"keyword": keyword, "categoryId": category_id},
        headers=headers,
    )


def _category_id(response):
    assert response.status_code == 200
    return response.json()["data"]["id"]


def test_keywords_require_token_and_perm(client, viewer_headers):
    assert client.get("/api/v1/keywords").status_code == 401
    assert client.get("/api/v1/keywords/suggest").status_code == 401
    assert client.get("/api/v1/keyword-categories").status_code == 401
    # 访客没有 collect.view / collect.run
    assert client.get("/api/v1/keywords", headers=viewer_headers).status_code == 403
    assert client.get("/api/v1/keywords/suggest", headers=viewer_headers).status_code == 403
    assert client.get("/api/v1/keyword-categories", headers=viewer_headers).status_code == 403
    assert _add_keyword(client, viewer_headers, "露营", 1).status_code == 403
    assert _add_category(client, viewer_headers, "户外").status_code == 403


def test_category_tree_is_ordered_by_level_with_stats(client, auth_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "户外"))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    hike = _category_id(_add_category(client, auth_headers, "徒步"))
    assert _add_keyword(client, auth_headers, "露营装备", camp).status_code == 200

    response = client.get("/api/v1/keyword-categories", headers=auth_headers)
    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert [item["id"] for item in items] == [outdoor, camp, hike]
    assert [item["depth"] for item in items] == [0, 1, 0]
    assert [item["path"] for item in items] == ["户外", "户外 / 露营", "徒步"]
    assert [item["childCount"] for item in items] == [1, 0, 0]
    assert [item["keywordCount"] for item in items] == [0, 1, 0]
    assert set(items[0]) == CATEGORY_FIELDS


def test_category_validation_and_cycle(client, auth_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "  户外  "))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    assert client.get("/api/v1/keyword-categories", headers=auth_headers).json()["data"]["items"][0]["name"] == "户外"

    assert _add_category(client, auth_headers, "   ").status_code == 400
    assert _add_category(client, auth_headers, "字" * 31).status_code == 400
    assert _add_category(client, auth_headers, "露营", 999).status_code == 404
    # 同级重名 400，不同父分类下同名成功
    assert _add_category(client, auth_headers, "露营", outdoor).status_code == 400
    assert _add_category(client, auth_headers, "户外").status_code == 400
    _category_id(_add_category(client, auth_headers, "露营"))

    # 成环：挂到自己或自己的下级下面
    assert client.put(
        f"/api/v1/keyword-categories/{outdoor}", json={"parentId": outdoor}, headers=auth_headers
    ).status_code == 400
    assert client.put(
        f"/api/v1/keyword-categories/{outdoor}", json={"parentId": camp}, headers=auth_headers
    ).status_code == 400

    # 改名与移动到顶级都生效，路径随之变化
    moved = client.put(
        f"/api/v1/keyword-categories/{camp}", json={"name": "露营地", "parentId": None}, headers=auth_headers
    )
    assert moved.status_code == 200
    assert moved.json()["data"]["path"] == "露营地"
    assert moved.json()["data"]["depth"] == 0
    assert client.put(
        f"/api/v1/keyword-categories/{camp}", json={"parentId": outdoor}, headers=auth_headers
    ).json()["data"]["path"] == "户外 / 露营地"
    assert client.put(
        f"/api/v1/keyword-categories/999", json={"name": "无"}, headers=auth_headers
    ).status_code == 404


def test_category_delete_guards(client, auth_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "户外"))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    keyword = _add_keyword(client, auth_headers, "露营装备", camp)
    assert keyword.status_code == 200

    response = client.delete(f"/api/v1/keyword-categories/{outdoor}", headers=auth_headers)
    assert response.status_code == 400
    assert "下级分类" in response.json()["message"]
    response = client.delete(f"/api/v1/keyword-categories/{camp}", headers=auth_headers)
    assert response.status_code == 400
    assert "关键词" in response.json()["message"]
    assert client.delete("/api/v1/keyword-categories/999", headers=auth_headers).status_code == 404

    assert client.delete(f"/api/v1/keywords/{keyword.json()['data']['id']}", headers=auth_headers).status_code == 200
    response = client.delete(f"/api/v1/keyword-categories/{camp}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"] == {"id": camp, "deleted": True}
    assert client.delete(f"/api/v1/keyword-categories/{camp}", headers=auth_headers).status_code == 404


def test_keyword_crud_and_uniqueness(client, auth_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "户外"))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    created = _add_keyword(client, auth_headers, "  露营装备  ", camp)
    assert created.status_code == 200
    data = created.json()["data"]
    assert set(data) == KEYWORD_FIELDS
    assert data["keyword"] == "露营装备"
    assert data["categoryId"] == camp
    assert data["categoryPath"] == "户外 / 露营"

    # 同一分类下重复 400，不同分类下同名成功
    assert _add_keyword(client, auth_headers, "露营装备", camp).status_code == 400
    assert _add_keyword(client, auth_headers, "露营装备", outdoor).status_code == 200
    # 入参校验
    assert _add_keyword(client, auth_headers, "   ", camp).status_code == 400
    assert _add_keyword(client, auth_headers, "字" * 51, camp).status_code == 400
    assert _add_keyword(client, auth_headers, "帐篷", None).status_code == 400
    assert _add_keyword(client, auth_headers, "帐篷", 999).status_code == 404

    updated = client.put(
        f"/api/v1/keywords/{data['id']}",
        json={"keyword": "露营帐篷", "categoryId": outdoor},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["keyword"] == "露营帐篷"
    assert updated.json()["data"]["categoryPath"] == "户外"
    # 与同分类已有关键词重复
    response = client.put(
        f"/api/v1/keywords/{data['id']}", json={"keyword": "露营装备"}, headers=auth_headers
    )
    assert response.status_code == 400
    assert "相同关键词" in response.json()["message"]
    assert client.put("/api/v1/keywords/999", json={"keyword": "无"}, headers=auth_headers).status_code == 404

    deleted = client.delete(f"/api/v1/keywords/{data['id']}", headers=auth_headers)
    assert deleted.status_code == 200
    assert deleted.json()["data"] == {"id": data["id"], "deleted": True}
    assert client.delete(f"/api/v1/keywords/{data['id']}", headers=auth_headers).status_code == 404


def test_keyword_list_filters_and_paging(client, auth_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "户外"))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    hike = _category_id(_add_category(client, auth_headers, "徒步"))
    for text, category_id in (
        ("露营装备", camp),
        ("户外露营灯", camp),
        ("Camp Light", outdoor),
        ("徒步鞋", hike),
    ):
        assert _add_keyword(client, auth_headers, text, category_id).status_code == 200

    def listing(**params):
        response = client.get("/api/v1/keywords", headers=auth_headers, params=params)
        assert response.status_code == 200
        return response.json()["data"]

    data = listing()
    assert data["total"] == 4
    assert data["page"] == 1
    assert data["size"] == 20
    # 最新建的排最前
    assert [item["keyword"] for item in data["items"]] == ["徒步鞋", "Camp Light", "户外露营灯", "露营装备"]

    assert [item["keyword"] for item in listing(q=" 露营 ")["items"]] == ["户外露营灯", "露营装备"]
    # 忽略大小写与空格
    assert [item["keyword"] for item in listing(q="camplight")["items"]] == ["Camp Light"]
    assert listing(q="不存在")["total"] == 0
    # 选父分类时包含全部下级
    parent = listing(categoryId=outdoor)
    assert parent["total"] == 3
    assert {item["categoryPath"] for item in parent["items"]} == {"户外", "户外 / 露营"}
    assert listing(categoryId=camp)["total"] == 2
    assert listing(categoryId=hike)["total"] == 1
    assert listing(categoryId=999) == {"items": [], "total": 0, "page": 1, "size": 20}

    first = listing(size=1, page=1)
    assert first["total"] == 4
    assert first["size"] == 1
    assert [item["keyword"] for item in first["items"]] == ["徒步鞋"]
    assert [item["keyword"] for item in listing(size=1, page=2)["items"]] == ["Camp Light"]
    assert listing(size=1, page=5)["items"] == []
    assert client.get("/api/v1/keywords", headers=auth_headers, params={"size": 101}).status_code == 422


def test_keyword_suggest(client, auth_headers, viewer_headers):
    outdoor = _category_id(_add_category(client, auth_headers, "户外"))
    camp = _category_id(_add_category(client, auth_headers, "露营", outdoor))
    for text, category_id in (
        ("露营装备", camp),
        ("户外露营灯", camp),
        ("Camp Light", outdoor),
        ("徒步鞋", outdoor),
    ):
        assert _add_keyword(client, auth_headers, text, category_id).status_code == 200
    for index in range(12):
        assert _add_keyword(client, auth_headers, f"测试词{index}", outdoor).status_code == 200

    def suggest(**params):
        response = client.get("/api/v1/keywords/suggest", headers=auth_headers, params=params)
        assert response.status_code == 200
        return response.json()["data"]["items"]

    assert suggest(q="") == []
    assert suggest(q="   ") == []
    assert suggest(q="没有这个词") == []
    items = suggest(q=" 露 ")
    assert [item["keyword"] for item in items] == ["户外露营灯", "露营装备"]
    assert set(items[0]) == KEYWORD_FIELDS
    assert items[0]["categoryPath"] == "户外 / 露营"
    assert [item["keyword"] for item in suggest(q="camplight")] == ["Camp Light"]

    # 默认最多 10 条，limit 可调，上限 50
    assert len(suggest(q="测试词")) == 10
    assert len(suggest(q="测试词", limit=3)) == 3
    assert len(suggest(q="测试词", limit=50)) == 12
    assert client.get(
        "/api/v1/keywords/suggest", headers=auth_headers, params={"q": "露", "limit": 51}
    ).status_code == 422
    assert client.get(
        "/api/v1/keywords/suggest", headers=viewer_headers, params={"q": "露"}
    ).status_code == 403
