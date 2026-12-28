from sqlalchemy import JSON, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Role(Base):
    __tablename__ = "roles"

    # 主键即角色标识（admin / operator / editor / viewer），对应 /roles/{role}
    role: Mapped[str] = mapped_column(String(32), primary_key=True)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    # desc 是 MySQL / SQLite 保留字，列名用 description，出参字段仍为 desc
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    perms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
