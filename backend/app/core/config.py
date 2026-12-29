from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "sqlite+pysqlite:///./glint_dev.db"
    # @doc ADR-001 密钥与凭证：签名密钥不设默认值，未配置时签发与校验令牌直接报错
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 24 * 7
    TIKHUB_API_KEY: str = ""
    # @doc REQ-035：第三方小红书网关凭据，只从环境变量读取，不入库、不回显
    XHS_API_KEY: str = ""
    COLLECT_MAX_PAGES: int = Field(default=20, ge=1, le=100)
    # @doc REQ-005：模型密钥的 Fernet 密钥（32 字节 urlsafe base64），未配置时加解密直接报错
    MODEL_KEY_SECRET: str = ""
    # @doc REQ-002：初始超级管理员口令，只从环境变量读取，代码与文档不写死口令
    SEED_ADMIN_PASSWORD: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
