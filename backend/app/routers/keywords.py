"""关键词库（api.md 第 10 节）：关键词与分类的增删改查、列表筛选与采集关键词联想。

@doc REQ-033 R3-R14：分类多级树、唯一校验、成环与删除引用校验；模糊查询在应用层做包含匹配。
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_perm
from app.core.match_rules import fold_text
from app.core.responses import fail, ok, page
from app.models.keyword import Keyword, KeywordCategory
from app.models.user import User

router = APIRouter(tags=["keywords"])

KEYWORD_MAX_LEN = 50
CATEGORY_MAX_LEN = 30
DEFAULT_SIZE = 20
MAX_SIZE = 100
SUGGEST_LIMIT = 10
MAX_SUGGEST = 50
PATH_SEPARATOR = " / "


class KeywordIn(BaseModel):
    keyword: str | None = None
    categoryId: int | None = None


class CategoryIn(BaseModel):
    name: str | None = None
    parentId: int | None = None


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _text(value: str | None, label: str, limit: int) -> str:
    text = (value or "").strip()
    if not text:
        fail(f"{label}不能为空", status=400)
    if len(text) > limit:
        fail(f"{label}不能超过 {limit} 字", status=400)
    return text


def _categories(db: Session) -> list[KeywordCategory]:
    return db.scalars(select(KeywordCategory).order_by(KeywordCategory.id)).all()


def _tree(
    categories: list[KeywordCategory],
) -> tuple[list[tuple[KeywordCategory, int, str]], dict[int | None, list[int]]]:
    """按层级深度优先排序，并给出每个分类的层级与完整路径；父分类缺失或成环的节点挂在顶层。"""
    by_id = {category.id: category for category in categories}
    children: dict[int | None, list[int]] = {}
    for category in categories:
        parent = category.parent_id if category.parent_id in by_id else None
        children.setdefault(parent, []).append(category.id)
    ordered: list[tuple[KeywordCategory, int, str]] = []
    seen: set[int] = set()

    def walk(node_id: int, names: list[str]) -> None:
        seen.add(node_id)
        node_names = names + [by_id[node_id].name]
        ordered.append((by_id[node_id], len(names), PATH_SEPARATOR.join(node_names)))
        for child in children.get(node_id, []):
            if child not in seen:
                walk(child, node_names)

    for root in children.get(None, []):
        walk(root, [])
    for category in categories:
        if category.id not in seen:
            seen.add(category.id)
            ordered.append((category, 0, category.name))
    return ordered, children


def _descendants(children: dict[int | None, list[int]], root_id: int) -> set[int]:
    result = {root_id}
    stack = [root_id]
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in result:
                result.add(child)
                stack.append(child)
    return result


def _category_items(
    db: Session,
) -> tuple[list[dict[str, Any]], dict[int, str], dict[int | None, list[int]]]:
    ordered, children = _tree(_categories(db))
    counts = dict(
        db.execute(select(Keyword.category_id, func.count(Keyword.id)).group_by(Keyword.category_id)).all()
    )
    items = [
        {
            "id": category.id,
            "name": category.name,
            "parentId": category.parent_id,
            "depth": depth,
            "path": path,
            "childCount": len(children.get(category.id, [])),
            "keywordCount": counts.get(category.id, 0),
            "createdAt": _iso(category.created_at),
        }
        for category, depth, path in ordered
    ]
    return items, {item["id"]: item["path"] for item in items}, children


def _keyword_out(keyword: Keyword, paths: dict[int, str]) -> dict[str, Any]:
    return {
        "id": keyword.id,
        "keyword": keyword.keyword,
        "categoryId": keyword.category_id,
        "categoryPath": paths.get(keyword.category_id, ""),
        "createdAt": _iso(keyword.created_at),
    }


def _get_keyword(db: Session, keyword_id: int) -> Keyword:
    keyword = db.get(Keyword, keyword_id)
    if keyword is None:
        fail("关键词不存在", status=404)
    return keyword


def _get_category(db: Session, category_id: int | None) -> KeywordCategory:
    if category_id is None:
        fail("请选择分类", status=400)
    category = db.get(KeywordCategory, category_id)
    if category is None:
        fail("分类不存在", status=404)
    return category


def _check_keyword_unique(db: Session, category_id: int, text: str, exclude_id: int | None) -> None:
    stmt = select(Keyword.id).where(Keyword.category_id == category_id, Keyword.keyword == text)
    if exclude_id is not None:
        stmt = stmt.where(Keyword.id != exclude_id)
    if db.scalar(stmt) is not None:
        fail("该分类下已存在相同关键词", status=400)


def _check_category_unique(db: Session, parent_id: int | None, name: str, exclude_id: int | None) -> None:
    stmt = select(KeywordCategory.id).where(KeywordCategory.name == name)
    stmt = stmt.where(
        KeywordCategory.parent_id.is_(None)
        if parent_id is None
        else KeywordCategory.parent_id == parent_id
    )
    if exclude_id is not None:
        stmt = stmt.where(KeywordCategory.id != exclude_id)
    if db.scalar(stmt) is not None:
        fail("同一父分类下已存在同名分类", status=400)


def _pick_category(items: list[dict[str, Any]], category: KeywordCategory) -> dict[str, Any]:
    for item in items:
        if item["id"] == category.id:
            return item
    return {
        "id": category.id,
        "name": category.name,
        "parentId": category.parent_id,
        "depth": 0,
        "path": category.name,
        "childCount": 0,
        "keywordCount": 0,
        "createdAt": _iso(category.created_at),
    }


def _matches(keyword: Keyword, needle: str) -> bool:
    """@doc REQ-033 R14：模糊查询在应用层做包含匹配，忽略大小写与空白。"""
    return not needle or needle in fold_text(keyword.keyword)


@router.get("/keywords/suggest")
def suggest_keywords(
    q: str = "",
    limit: int = Query(SUGGEST_LIMIT, ge=1, le=MAX_SUGGEST),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.view")),
) -> dict:
    """@doc REQ-033 R10：采集关键词联想，输入为空或无匹配时返回空列表。"""
    needle = fold_text(q.strip())
    if not needle:
        return ok({"items": []})
    _, paths, _ = _category_items(db)
    items: list[dict[str, Any]] = []
    stmt = select(Keyword).order_by(Keyword.created_at.desc(), Keyword.id.desc())
    for keyword in db.scalars(stmt).all():
        if _matches(keyword, needle):
            items.append(_keyword_out(keyword, paths))
            if len(items) >= limit:
                break
    return ok({"items": items})


@router.get("/keywords")
def list_keywords(
    q: str = "",
    category_id: int | None = Query(None, alias="categoryId", ge=1),
    page_no: int = Query(1, ge=1, alias="page"),
    size: int = Query(DEFAULT_SIZE, ge=1, le=MAX_SIZE),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.view")),
) -> dict:
    """@doc REQ-033 R4：按分类筛选时包含该分类的全部下级；分类不存在时返回空列表。"""
    _, paths, children = _category_items(db)
    stmt = select(Keyword).order_by(Keyword.created_at.desc(), Keyword.id.desc())
    if category_id is not None:
        if category_id not in paths:
            return page([], 0, page=page_no, size=size)
        stmt = stmt.where(Keyword.category_id.in_(_descendants(children, category_id)))
    needle = fold_text(q.strip())
    rows = [keyword for keyword in db.scalars(stmt).all() if _matches(keyword, needle)]
    start = (page_no - 1) * size
    items = [_keyword_out(keyword, paths) for keyword in rows[start : start + size]]
    return page(items, len(rows), page=page_no, size=size)


@router.post("/keywords")
def create_keyword(
    body: KeywordIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    text = _text(body.keyword, "关键词", KEYWORD_MAX_LEN)
    category = _get_category(db, body.categoryId)
    _check_keyword_unique(db, category.id, text, None)
    keyword = Keyword(keyword=text, category_id=category.id)
    db.add(keyword)
    db.commit()
    db.refresh(keyword)
    _, paths, _ = _category_items(db)
    return ok(_keyword_out(keyword, paths), "关键词已创建")


@router.put("/keywords/{keyword_id}")
def update_keyword(
    keyword_id: int,
    body: KeywordIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-033 R5：只覆盖传入字段，落库前重新校验唯一。"""
    keyword = _get_keyword(db, keyword_id)
    given = body.model_fields_set
    text = _text(body.keyword, "关键词", KEYWORD_MAX_LEN) if "keyword" in given else keyword.keyword
    category = _get_category(db, body.categoryId if "categoryId" in given else keyword.category_id)
    _check_keyword_unique(db, category.id, text, keyword.id)
    keyword.keyword = text
    keyword.category_id = category.id
    db.commit()
    db.refresh(keyword)
    _, paths, _ = _category_items(db)
    return ok(_keyword_out(keyword, paths), "关键词已保存")


@router.delete("/keywords/{keyword_id}")
def delete_keyword(
    keyword_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    keyword = _get_keyword(db, keyword_id)
    db.delete(keyword)
    db.commit()
    return ok({"id": keyword_id, "deleted": True}, "关键词已删除")


@router.get("/keyword-categories")
def list_categories(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.view")),
) -> dict:
    """@doc REQ-033 R9：不分页，一次返回全部分类，按层级深度优先排序。"""
    items, _, _ = _category_items(db)
    return ok({"items": items})


@router.post("/keyword-categories")
def create_category(
    body: CategoryIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-033 R6：不传 parentId 或传 null 表示顶级分类。"""
    name = _text(body.name, "分类名称", CATEGORY_MAX_LEN)
    parent_id: int | None = None
    if body.parentId is not None:
        parent_id = _get_category(db, body.parentId).id
    _check_category_unique(db, parent_id, name, None)
    category = KeywordCategory(name=name, parent_id=parent_id)
    db.add(category)
    db.commit()
    db.refresh(category)
    items, _, _ = _category_items(db)
    return ok(_pick_category(items, category), "分类已创建")


@router.put("/keyword-categories/{category_id}")
def update_category(
    category_id: int,
    body: CategoryIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-033 R7：不能把分类挂到自己或自己的下级下面。"""
    category = _get_category(db, category_id)
    given = body.model_fields_set
    name = _text(body.name, "分类名称", CATEGORY_MAX_LEN) if "name" in given else category.name
    parent_id = category.parent_id
    if "parentId" in given:
        parent_id = body.parentId
        if parent_id is not None:
            _get_category(db, parent_id)
            _, _, children = _category_items(db)
            if parent_id in _descendants(children, category.id):
                fail("不能把分类挂到自己或自己的下级下面", status=400)
    _check_category_unique(db, parent_id, name, category.id)
    category.name = name
    category.parent_id = parent_id
    db.commit()
    db.refresh(category)
    items, _, _ = _category_items(db)
    return ok(_pick_category(items, category), "分类已保存")


@router.delete("/keyword-categories/{category_id}")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("collect.run")),
) -> dict:
    """@doc REQ-033 R8：有下级分类或有关键词时拒绝删除。"""
    category = _get_category(db, category_id)
    children_count = db.scalar(
        select(func.count(KeywordCategory.id)).where(KeywordCategory.parent_id == category.id)
    )
    if children_count:
        fail("该分类下还有下级分类，请先处理", status=400)
    keyword_count = db.scalar(select(func.count(Keyword.id)).where(Keyword.category_id == category.id))
    if keyword_count:
        fail("该分类下还有关键词，请先处理", status=400)
    db.delete(category)
    db.commit()
    return ok({"id": category_id, "deleted": True}, "分类已删除")
