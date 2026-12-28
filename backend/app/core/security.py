import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from cryptography.fernet import Fernet

from app.core.config import settings

PBKDF2_ITERATIONS = 200_000
API_KEY_PREFIX = "glint_live_"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
    )
    return hmac.compare_digest(digest.hex(), digest_hex)


def _jwt_secret() -> str:
    # @doc REQ-001 鉴权：未配置签名密钥不做降级，签发与校验都直接报错
    if not settings.JWT_SECRET:
        raise RuntimeError("未配置 JWT_SECRET，无法签发或校验登录令牌")
    return settings.JWT_SECRET


def create_token(payload: dict[str, Any], expires_minutes: int | None = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES)
    return jwt.encode(
        {**payload, "iat": now, "exp": expire},
        _jwt_secret(),
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, _jwt_secret(), algorithms=[settings.JWT_ALGORITHM])


def generate_api_key() -> str:
    return f"{API_KEY_PREFIX}{secrets.token_hex(8)}"


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def api_key_prefix(key: str) -> str:
    return key[: len(API_KEY_PREFIX) + 4]


def _fernet() -> Fernet:
    # @doc REQ-005：模型密钥落库加密；未配置密钥不做明文降级，直接报错
    if not settings.MODEL_KEY_SECRET:
        raise RuntimeError("未配置 MODEL_KEY_SECRET，无法加解密模型密钥")
    return Fernet(settings.MODEL_KEY_SECRET.encode())


def encrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return value
    return _fernet().decrypt(value.encode()).decode()
