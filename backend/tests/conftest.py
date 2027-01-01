import os
import secrets
import sys
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet

# 必须在导入应用前覆盖数据库地址：内存 SQLite，测试之间互不影响
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["TIKHUB_API_KEY"] = "tk-test-offline"
os.environ["COLLECT_MAX_PAGES"] = "20"
# @doc REQ-037：测试用独立视频临时根目录，启动扫描不会碰到运行中的服务
os.environ["VIDEO_TEMP_ROOT"] = str(Path(tempfile.gettempdir()) / "glint-video-tests")
# @doc REQ-039：测试用独立片段目录，不在仓库里生成片段文件
os.environ["VIDEO_CLIP_ROOT"] = str(Path(tempfile.gettempdir()) / "glint-clips-tests")
# @doc REQ-037：测试不连本机 parse-video（空串会被设置层忽略并回落默认地址，所以用不可解析的域名），
# 内容类型探测因此直接失败回退文本拆解
os.environ["PARSE_VIDEO_BASE_URL"] = "http://parse-video.invalid"
os.environ.setdefault("JWT_SECRET", secrets.token_urlsafe(32))  # 运行时随机，仓库内不留签名密钥
# @doc REQ-005：测试用独立 Fernet 密钥，进程内加解密一致，不依赖 backend/.env
os.environ["MODEL_KEY_SECRET"] = Fernet.generate_key().decode()
# @doc REQ-002：测试口令运行时随机生成并注入，仓库里不写死任何口令
os.environ["SEED_ADMIN_PASSWORD"] = secrets.token_urlsafe(12)

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient

from app.core.db import Base, SessionLocal, engine
from app.main import create_app
from app.seed import run_seed
from demo_data import seed_demo_data

ADMIN_EMAIL = "lin.mo@glint.studio"
VIEWER_EMAIL = "gu.qing@glint.studio"
DEFAULT_PASSWORD = os.environ["SEED_ADMIN_PASSWORD"]  # 测试口令由 conftest 顶部运行时随机生成


@pytest.fixture(autouse=True)
def _reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        run_seed(session)
        seed_demo_data(session)


@pytest.fixture(autouse=True)
def _block_external_network(monkeypatch):
    import socket
    import httpx

    connect = socket.socket.connect
    connect_ex = socket.socket.connect_ex

    def blocked(*args, **kwargs):
        raise AssertionError("测试禁止外部网络连接")

    def local_connect(sock, address):
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            return connect(sock, address)
        return blocked()

    def local_connect_ex(sock, address):
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            return connect_ex(sock, address)
        return blocked()

    monkeypatch.setattr(socket.socket, "connect", local_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", local_connect_ex)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", blocked)


@pytest.fixture(autouse=True)
def _no_background_worker(monkeypatch):
    """@doc REQ-013 R7：测试不起后台线程，批次执行体由用例直接调用 run_batch。"""
    from app.routers import collect, presets

    monkeypatch.setattr(collect, "start_batch", lambda batch_id: None)
    monkeypatch.setattr(presets, "start_batch", lambda batch_id: None)


@pytest.fixture()
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture()
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture()
def admin_token(client) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200
    return response.json()["data"]["token"]


@pytest.fixture()
def auth_headers(admin_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def viewer_token(client) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": VIEWER_EMAIL, "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200
    return response.json()["data"]["token"]


@pytest.fixture()
def viewer_headers(viewer_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {viewer_token}"}
