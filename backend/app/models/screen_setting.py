from sqlalchemy import Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ScreenSetting(Base):
    """@doc REQ-022：AI 初筛系统提示词的全局配置，全表只有一行；与启用模型解耦。"""

    __tablename__ = "screen_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
