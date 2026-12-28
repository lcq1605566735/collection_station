"""用户与角色初始化（幂等）。

初始超级管理员口令取自环境变量 SEED_ADMIN_PASSWORD，代码与文档不写死口令；
库内只存 pbkdf2 哈希（app.core.security.hash_password），不落明文。
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import utcnow
from app.core.security import hash_password
from app.models.role import Role
from app.models.user import User

# role, label, description, perms, sort_order —— 取值同 assets/data.js 的 DB.roles
ROLES = [
    (
        "admin",
        "超级管理员",
        "全部权限，可管理用户与工具",
        [
            "library.view",
            "library.write",
            "collect.view",
            "collect.run",
            "batch.view",
            "tools.manage",
            "users.manage",
        ],
        1,
    ),
    (
        "operator",
        "采集运营",
        "负责采集任务与工具配置",
        ["library.view", "collect.view", "collect.run", "batch.view", "tools.manage"],
        2,
    ),
    (
        "editor",
        "内容编辑",
        "整理与标注素材",
        ["library.view", "library.write", "batch.view"],
        3,
    ),
    ("viewer", "只读访客", "仅浏览素材与批次", ["library.view", "batch.view"], 4),
]

# name, email, role, 距今多久登录过
# @doc REQ-002：生产库只保留一个超级管理员，其余成员由「添加用户」创建
USERS = [
    ("林墨", "lin.mo@glint.studio", "admin", timedelta(minutes=1)),
]


def run(db: Session) -> None:
    for role, label, description, perms, sort_order in ROLES:
        if db.get(Role, role) is None:
            db.add(
                Role(
                    role=role,
                    label=label,
                    description=description,
                    perms=list(perms),
                    sort_order=sort_order,
                )
            )
    db.flush()

    now = utcnow()
    for name, email, role, ago in USERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            password = (settings.SEED_ADMIN_PASSWORD or "").strip()
            if not password:
                raise RuntimeError(
                    "缺少初始口令：首次初始化超级管理员请在 backend/.env 配置 SEED_ADMIN_PASSWORD"
                )
            db.add(
                User(
                    name=name,
                    email=email,
                    password_hash=hash_password(password),
                    role=role,
                    status="active",
                    last_login=now - ago,
                )
            )
    db.flush()
