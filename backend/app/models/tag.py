from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Tag(Base):
    __tablename__ = "tags"

    # 标签字典；出参 count 不落列，由 /meta/tags 按 materials.tags 实时统计
    name: Mapped[str] = mapped_column(String(64), primary_key=True)
