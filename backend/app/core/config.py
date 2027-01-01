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
    # @doc REQ-037：视频爆款拆解；parse-video 每 IP 每秒只放行 1 次，客户端串行排队
    PARSE_VIDEO_BASE_URL: str = "http://127.0.0.1:8080"
    PARSE_VIDEO_TIMEOUT: int = Field(default=30, ge=5, le=120)
    # 临时根目录留空时用系统临时目录下的 glint-video，与业务数据目录和静态资源目录隔离
    VIDEO_TEMP_ROOT: str = ""
    VIDEO_MAX_BYTES: int = Field(default=200 * 1024 * 1024, ge=1024 * 1024)
    VIDEO_DOWNLOAD_TIMEOUT: int = Field(default=90, ge=10, le=600)
    VIDEO_ANALYZE_TIMEOUT: int = Field(default=60, ge=10, le=600)
    VIDEO_TEMP_TTL_MINUTES: int = Field(default=30, ge=1, le=1440)
    VIDEO_TEMP_MAX_TOTAL_BYTES: int = Field(default=2 * 1024 * 1024 * 1024, ge=1024 * 1024)
    # 抽帧密度、拼图尺寸与帧数预算（3×3 宫格，最多 3 张拼图）
    VIDEO_FRAME_INTERVAL: int = Field(default=5, ge=1, le=60)
    VIDEO_FRAME_MAX_COUNT: int = Field(default=27, ge=3, le=27)
    VIDEO_SHEET_MAX_WIDTH: int = Field(default=1536, ge=384, le=1536)
    VIDEO_CLIP_ROOT: str = ""
    VIDEO_CLIP_TIMEOUT: int = Field(default=180, ge=10, le=900)
    VIDEO_CLIP_MAX_COUNT: int = Field(default=60, ge=1, le=600)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
