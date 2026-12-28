from collections.abc import Callable

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.responses import fail
from app.core.security import decode_token, hash_api_key
from app.models.api_key import ApiKey
from app.models.role import Role
from app.models.user import User

# @doc api.md 第 2 节：7 个权限点，/meta/permissions 直接返回这份定义
PERM_DEFS: list[dict[str, str]] = [
    {"key": "library.view", "label": "查看素材库", "hint": "检索、筛选、查看素材详情"},
    {"key": "library.write", "label": "维护素材", "hint": "新增素材、编辑标签与备注"},
    {"key": "collect.view", "label": "配置采集任务", "hint": "选择渠道、设置筛选条件"},
    {"key": "collect.run", "label": "执行采集与调度", "hint": "启动批次、暂停或重跑任务"},
    {"key": "batch.view", "label": "查看采集批次", "hint": "查看批次进度与明细"},
    {"key": "tools.manage", "label": "配置采集工具", "hint": "管理 API、爬虫与代理设置"},
    {"key": "users.manage", "label": "管理用户与权限", "hint": "邀请用户、分配角色"},
]

_bearer = HTTPBearer(auto_error=False)


def get_role_perms(db: Session, role: str) -> list[str]:
    record = db.get(Role, role)
    return list(record.perms or []) if record else []


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        fail("未登录或缺少凭证", status=401)
    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError:
        fail("登录已失效，请重新登录", status=401)
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        fail("登录已失效，请重新登录", status=401)
    user = db.get(User, user_id)
    if user is None:
        fail("登录已失效，请重新登录", status=401)
    if user.status != "active":
        fail("账号已停用", status=403)
    return user


def require_perm(perm: str) -> Callable[..., User]:
    def dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if perm not in get_role_perms(db, user.role):
            fail(f"缺少权限：{perm}", status=403)
        return user

    return dependency


def require_api_key(scope: str | None = None) -> Callable[..., ApiKey]:
    """对外接口鉴权；调用计数与配额由 open_api 域自行维护，本依赖只校验。"""

    def dependency(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
        db: Session = Depends(get_db),
    ) -> ApiKey:
        if credentials is None or credentials.scheme.lower() != "bearer":
            fail("缺少 API Key", status=401)
        record = db.scalar(
            select(ApiKey).where(ApiKey.key_hash == hash_api_key(credentials.credentials))
        )
        if record is None or record.status != "active":
            fail("API Key 无效或已吊销", status=401)
        if scope and scope not in (record.scope or []):
            fail(f"API Key 未授权 scope：{scope}", status=403)
        return record

    return dependency
