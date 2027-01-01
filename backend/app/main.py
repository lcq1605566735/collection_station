from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import models as table_models  # noqa: F401  # @doc ADR-001：建表前注册全部表模型
from app.core.breakdown import recover_tasks
from app.core.db import Base, SessionLocal, engine
from app.core.responses import ApiError
from app.core.video_clips import sweep_orphans
from app.core.video_temp import sweep_all
from app.routers import (
    api_keys,
    auth,
    collect,
    dashboard,
    keywords,
    materials,
    meta,
    models as models_router,
    open_api,
    presets,
    review,
    tools,
    users,
)
from app.seed import run_seed

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        run_seed(db)
        recover_tasks(db)
        # @doc REQ-039 R7：启动清理没有任何拆解结果引用的片段目录
        sweep_orphans(db)
    # @doc REQ-037 R10：启动扫描清空视频临时根目录，进程崩溃残留不留到下次任务
    sweep_all()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="GLINT 拾光采集台", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={"code": exc.code, "message": exc.message, "data": exc.data},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": "入参校验失败", "data": jsonable_encoder(exc.errors())},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.status_code, "message": str(exc.detail), "data": None},
        )

    # @doc api.md 第 1 节：内部接口 /api/v1，对外开放接口 /open/v1
    for module in (
        auth,
        dashboard,
        meta,
        materials,
        tools,
        models_router,
        api_keys,
        users,
        collect,
        presets,
        review,
        keywords,
    ):
        app.include_router(module.router, prefix="/api/v1")
    app.include_router(open_api.router, prefix="/open/v1")

    app.mount("/assets", StaticFiles(directory=PROJECT_ROOT / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(PROJECT_ROOT / "index.html")

    return app


app = create_app()
