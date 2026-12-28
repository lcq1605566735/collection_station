"""用户与角色权限（api.md 第 8 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import PERM_DEFS, require_perm
from app.core.responses import fail, ok
from app.core.security import hash_password
from app.models.role import Role
from app.models.user import User

router = APIRouter(tags=["users"])

ONLINE_WINDOW_MINUTES = 15
STATUS_VALUES = ("active", "disabled")


class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    role: str


class UserUpdate(BaseModel):
    name: str
    email: str
    role: str
    password: str | None = None


class RoleUpdate(BaseModel):
    role: str


class StatusUpdate(BaseModel):
    status: str


class PermsUpdate(BaseModel):
    perms: list[str]


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _user_out(user: User) -> dict:
    online = (
        user.last_login is not None
        and utcnow() - user.last_login <= timedelta(minutes=ONLINE_WINDOW_MINUTES)
    )
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "status": user.status,
        "lastLogin": _iso(user.last_login),
        "online": online,
    }


def _role_out(record: Role) -> dict:
    return {
        "role": record.role,
        "label": record.label,
        "desc": record.description,
        "perms": list(record.perms or []),
    }


def _get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        fail("用户不存在", status=404)
    return user


def _check_email(db: Session, email: str, exclude_id: int | None = None) -> str:
    value = email.strip().lower()
    if not value:
        fail("账号不能为空", status=400)
    query = select(User).where(func.lower(User.email) == value)
    if exclude_id is not None:
        query = query.where(User.id != exclude_id)
    if db.scalar(query) is not None:
        fail("邮箱已存在", status=409)
    return value


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("users.manage")),
) -> dict:
    users = db.scalars(select(User).order_by(User.id)).all()
    return ok([_user_out(user) for user in users])


@router.post("/users")
def create_user(
    body: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("users.manage")),
) -> dict:
    # @doc REQ-002：账号即登录邮箱，密码由管理员设置，新用户可直接登录
    if body.role == "admin":
        fail("不能创建超级管理员账号", status=400)
    if db.get(Role, body.role) is None:
        fail("角色不存在", status=400)
    name = body.name.strip()
    if not name:
        fail("姓名不能为空", status=400)
    if not body.password:
        fail("密码不能为空", status=400)
    email = _check_email(db, body.email)
    user = User(
        name=name,
        email=email,
        password_hash=hash_password(body.password),
        role=body.role,
        status="active",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("users.manage")),
) -> dict:
    # @doc REQ-002：密码留空表示不改；超级管理员的角色不可改
    user = _get_user(db, user_id)
    name = body.name.strip()
    if not name:
        fail("姓名不能为空", status=400)
    if user.role == "admin":
        if body.role != "admin":
            fail("超级管理员的角色不可修改", status=403)
    else:
        if body.role == "admin":
            fail("不能把用户设为超级管理员", status=400)
        if db.get(Role, body.role) is None:
            fail("角色不存在", status=400)
    email = _check_email(db, body.email, exclude_id=user.id)
    if body.password:
        user.password_hash = hash_password(body.password)
    user.name = name
    user.email = email
    user.role = body.role
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(require_perm("users.manage")),
) -> dict:
    # @doc REQ-002：禁删当前登录账号，且至少保留一个超级管理员
    user = _get_user(db, user_id)
    if user.id == current.id:
        fail("不能删除当前登录账号", status=403)
    if user.role == "admin":
        remaining = db.scalar(
            select(func.count(User.id)).where(User.role == "admin", User.id != user.id)
        )
        if not remaining:
            fail("至少保留一个超级管理员", status=403)
    db.delete(user)
    db.commit()
    return ok({"id": user_id})


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    body: RoleUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(require_perm("users.manage")),
) -> dict:
    user = _get_user(db, user_id)
    if user.id == current.id:
        fail("不能修改自己的角色", status=403)
    if db.get(Role, body.role) is None:
        fail("角色不存在", status=400)
    user.role = body.role
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    body: StatusUpdate,
    db: Session = Depends(get_db),
    current: User = Depends(require_perm("users.manage")),
) -> dict:
    if body.status not in STATUS_VALUES:
        fail("状态取值不合法", status=400)
    user = _get_user(db, user_id)
    if user.id == current.id:
        fail("不能停用当前登录账号", status=403)
    user.status = body.status
    db.commit()
    db.refresh(user)
    return ok(_user_out(user))


@router.get("/roles")
def list_roles(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("users.manage")),
) -> dict:
    roles = db.scalars(select(Role).order_by(Role.sort_order, Role.role)).all()
    return ok([_role_out(record) for record in roles])


@router.put("/roles/{role}/perms")
def update_role_perms(
    role: str,
    body: PermsUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("users.manage")),
) -> dict:
    record = db.get(Role, role)
    if record is None:
        fail("角色不存在", status=404)
    if role == "admin":
        fail("admin 角色权限只读", status=403)
    known = {item["key"] for item in PERM_DEFS}
    unknown = [perm for perm in body.perms if perm not in known]
    if unknown:
        fail(f"未知权限点：{'、'.join(unknown)}", status=400)
    record.perms = list(dict.fromkeys(body.perms))
    db.commit()
    db.refresh(record)
    return ok(_role_out(record))
