"""登录鉴权（api.md 第 4 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import get_current_user, get_role_perms
from app.core.responses import fail, ok
from app.core.security import create_token, verify_password
from app.models.user import User

router = APIRouter(tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def _user_payload(db: Session, user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "perms": get_role_perms(db, user.role),
    }


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(body.password, user.password_hash):
        fail("邮箱或口令不正确", status=401)
    if user.status != "active":
        fail("账号已停用", status=403)
    user.last_login = utcnow()
    db.commit()
    return ok({"token": create_token({"sub": str(user.id)}), **_user_payload(db, user)})


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user)) -> dict:
    # JWT 无状态，登出由前端丢弃 token 完成，这里只做凭证校验
    return ok(True)


@router.get("/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return ok(_user_payload(db, user))
