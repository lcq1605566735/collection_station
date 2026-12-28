"""模型管理（api.md 第 8 节）。路径相对 /api/v1 书写，基址由 main.py 统一挂载。"""

from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import require_perm
from app.core.llm import probe_chat
from app.core.responses import fail, ok
from app.core.screening import (
    DEFAULT_PROMPT,
    MAX_PROMPT_CHARS,
    prompt_version,
    save_screen_prompt,
    screen_prompt_row,
)
from app.core.security import decrypt_secret, encrypt_secret
from app.models.model import BreakdownSetting, Model, load_breakdown_setting
from app.models.user import User

router = APIRouter(tags=["models"])

# @doc REQ-006：只保留初筛与复筛辅助两个角色，向量角色已移除
KIND_VALUES = ("ai-screen", "human-assist")


class ModelParamsIn(BaseModel):
    temperature: float | None = None
    maxTokens: int | None = None


class ModelUpdate(BaseModel):
    kind: str | None = None
    systemPrompt: str | None = None
    params: ModelParamsIn | None = None


class ModelEnabledIn(BaseModel):
    enabled: bool | None = None


class ModelCreate(BaseModel):
    name: str
    vendor: str | None = None
    kind: str | None = None
    baseUrl: str | None = None
    key: str | None = None
    modelName: str | None = None
    purpose: str | None = None
    systemPrompt: str | None = None
    params: ModelParamsIn | None = None


class ModelEdit(BaseModel):
    name: str | None = None
    vendor: str | None = None
    kind: str | None = None
    baseUrl: str | None = None
    key: str | None = None
    modelName: str | None = None
    purpose: str | None = None
    systemPrompt: str | None = None
    params: ModelParamsIn | None = None


class ScreenPromptIn(BaseModel):
    systemPrompt: str | None = None


def _iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=timezone.utc).isoformat() if value else None


def _mask_key(value: str | None) -> str:
    if not value or value == "—":
        return "—"
    if "•" in value:
        return value
    return f"{value[:6]}••••••{value[-4:]}" if len(value) > 10 else "••••••"


def _model_out(model: Model) -> dict:
    return {
        "id": model.id,
        "name": model.name,
        "vendor": model.vendor,
        "kind": model.kind,
        "baseUrl": model.base_url,
        "key": _mask_key(decrypt_secret(model.api_key)),
        "modelName": model.model_name,
        "status": model.status,
        "success": model.success,
        "calls": model.calls,
        "lastRun": _iso(model.last_run),
        "enabled": model.enabled,
        "purpose": model.purpose,
        "systemPrompt": model.system_prompt,
        "params": dict(model.params or {}),
    }


def _screen_prompt_out(db: Session) -> dict:
    row = screen_prompt_row(db)
    is_default = row is None or not (row.system_prompt or "").strip()
    prompt = DEFAULT_PROMPT if is_default else (row.system_prompt or "").strip()
    return {
        "systemPrompt": prompt,
        "isDefault": is_default,
        "promptVersion": prompt_version(prompt),
    }


def _get_model(db: Session, model_id: int) -> Model:
    model = db.get(Model, model_id)
    if model is None:
        fail("模型不存在", status=404)
    return model


def _check_kind(kind: str) -> None:
    if kind not in KIND_VALUES:
        fail("模型角色取值不合法", status=400)


def _apply_params(model: Model, body: ModelParamsIn) -> None:
    params = dict(model.params or {})
    if body.temperature is not None:
        params["temperature"] = body.temperature
    if body.maxTokens is not None:
        params["maxTokens"] = body.maxTokens
    model.params = params


@router.get("/models")
def list_models(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    return ok([_model_out(model) for model in db.scalars(select(Model).order_by(Model.id)).all()])


@router.post("/models")
def create_model(
    body: ModelCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    name = body.name.strip()
    if not name:
        fail("模型名称不能为空", status=400)
    kind = body.kind or "ai-screen"
    _check_kind(kind)
    # @doc REQ-004 / REQ-005：密钥加密后落库到 models.api_key，出参只回掩码；新增模型默认停用
    model = Model(
        name=name,
        vendor=body.vendor,
        kind=kind,
        base_url=body.baseUrl,
        api_key=encrypt_secret(body.key or None),
        model_name=body.modelName,
        purpose=body.purpose,
        system_prompt=body.systemPrompt,
        params={},
        enabled=False,
    )
    if body.params is not None:
        _apply_params(model, body.params)
    db.add(model)
    db.commit()
    db.refresh(model)
    return ok(_model_out(model))


@router.get("/models/screen-prompt")
def get_screen_prompt(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    return ok(_screen_prompt_out(db))


@router.put("/models/screen-prompt")
def update_screen_prompt(
    body: ScreenPromptIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    # @doc REQ-022：提示词与模型解耦，这里只写全局配置，不改任何模型的启用状态
    text = body.systemPrompt or ""
    if len(text) > MAX_PROMPT_CHARS:
        fail(f"系统提示词不能超过 {MAX_PROMPT_CHARS} 字", status=400)
    save_screen_prompt(db, text)
    return ok(
        _screen_prompt_out(db),
        "已恢复默认提示词" if not text.strip() else "系统提示词已保存",
    )


class BreakdownSettingIn(ScreenPromptIn):
    modelId: int | None = None


@router.get("/models/breakdown-setting")
def get_breakdown_setting(
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    return ok(_breakdown_setting_out(db))


def _breakdown_setting_out(db: Session) -> dict:
    row = db.get(BreakdownSetting, 1)
    model, prompt = load_breakdown_setting(db)
    return {
        "modelId": model.id if model else None,
        "systemPrompt": prompt,
        "isDefault": row is None or not (row.prompt or "").strip(),
        "promptVersion": prompt_version(prompt),
    }


@router.put("/models/breakdown-setting")
def update_breakdown_setting(
    body: BreakdownSettingIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    text = body.systemPrompt or ""
    if len(text) > MAX_PROMPT_CHARS:
        fail(f"系统提示词不能超过 {MAX_PROMPT_CHARS} 字", status=400)
    if body.modelId is not None:
        _get_model(db, body.modelId)
    row = db.get(BreakdownSetting, 1, with_for_update=True)
    if row is None:
        row = BreakdownSetting(id=1)
        db.add(row)
    if "modelId" in body.model_fields_set:
        row.model_id = body.modelId
    if "systemPrompt" in body.model_fields_set:
        row.prompt = text.strip() or None
    db.commit()
    return ok(_breakdown_setting_out(db))


@router.put("/models/{model_id}")
def edit_model(
    model_id: int,
    body: ModelEdit,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    model = _get_model(db, model_id)
    if body.name is not None:
        name = body.name.strip()
        if not name:
            fail("模型名称不能为空", status=400)
        model.name = name
    if body.kind is not None:
        _check_kind(body.kind)
        model.kind = body.kind
    if body.vendor is not None:
        model.vendor = body.vendor
    if body.baseUrl is not None:
        model.base_url = body.baseUrl
    if body.modelName is not None:
        model.model_name = body.modelName
    if body.purpose is not None:
        model.purpose = body.purpose
    if body.systemPrompt is not None:
        model.system_prompt = body.systemPrompt
    # @doc REQ-004 / REQ-005：密钥留空表示不修改，填写则整体替换并加密落库；出参恒为掩码
    if body.key:
        model.api_key = encrypt_secret(body.key)
    if body.params is not None:
        _apply_params(model, body.params)
    db.commit()
    db.refresh(model)
    return ok(_model_out(model))


@router.patch("/models/{model_id}")
def update_model(
    model_id: int,
    body: ModelUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    model = _get_model(db, model_id)
    if body.kind is not None:
        _check_kind(body.kind)
        model.kind = body.kind
    if body.systemPrompt is not None:
        model.system_prompt = body.systemPrompt
    if body.params is not None:
        _apply_params(model, body.params)
    db.commit()
    db.refresh(model)
    return ok(_model_out(model))


@router.put("/models/{model_id}/enabled")
def set_model_enabled(
    model_id: int,
    body: ModelEnabledIn | None = Body(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    model = _get_model(db, model_id)
    if body is None or body.enabled is None or body.enabled:
        # @doc REQ-022：初筛模型单选，不影响爆款拆解的模型分配。
        db.execute(update(Model).where(Model.id != model.id).values(enabled=False))
        model.enabled = True
    else:
        # @doc REQ-001：不能停用最后一个启用模型，否则采集审核阶段没有 AI 初筛可用
        others_enabled = db.scalar(
            select(Model.id).where(Model.id != model.id, Model.enabled.is_(True))
        )
        if model.enabled and others_enabled is None:
            fail("AI 初筛必须保留一个模型，请直接切换到其他模型", status=409)
        model.enabled = False
    db.commit()
    return ok([_model_out(item) for item in db.scalars(select(Model).order_by(Model.id)).all()])


@router.delete("/models/{model_id}")
def delete_model(
    model_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    model = _get_model(db, model_id)
    # @doc REQ-010 R4：至少保留一个模型
    if db.scalar(select(func.count()).select_from(Model)) <= 1:
        fail("至少保留一个模型", status=409)
    # @doc REQ-010 R3：启用中的模型不能删除，否则采集审核阶段没有 AI 初筛可用
    if model.enabled:
        fail("AI 初筛正在使用该模型，请先切换初筛模型", status=409)
    if db.scalar(select(BreakdownSetting.id).where(BreakdownSetting.model_id == model_id)):
        fail("爆款拆解正在使用该模型，请先切换或取消拆解模型", status=409)
    db.delete(model)
    db.commit()
    return ok(True)


@router.post("/models/{model_id}/test")
def test_model(
    model_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_perm("tools.manage")),
) -> dict:
    model = _get_model(db, model_id)
    base_url = (model.base_url or "").strip()
    api_key = (decrypt_secret(model.api_key) or "").strip()
    model_name = (model.model_name or "").strip()
    # @doc REQ-009 R3：缺配置不发请求
    if not base_url or not api_key or api_key == "—" or not model_name:
        model.status = "offline"
        model.success = 0
        db.commit()
        db.refresh(model)
        return ok(_model_out(model), "未配置接口地址、密钥或上游模型名")
    result = probe_chat(base_url, api_key, model_name)
    model.status = result.status
    model.success = 100 if result.ok else 0
    if result.ok:
        model.last_run = utcnow()
    db.commit()
    db.refresh(model)
    return ok(_model_out(model), result.message)
