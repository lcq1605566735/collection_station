"""@doc REQ-013 R14-R19：真实调用唯一启用模型做 AI 初筛，输出必须是结构化 JSON。"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import SITE_TITLE, SITE_URL, chat_url
from app.core.security import decrypt_secret
from app.models.model import Model
from app.models.screen_setting import ScreenSetting

SCREEN_TIMEOUT = 60.0
SCREEN_MAX_ATTEMPTS = 3
MAX_CONTENT_CHARS = 2000
MAX_TAGS = 5
MAX_TOKEN_RETRY_CAP = 2048
MAX_PROMPT_CHARS = 16000

DEFAULT_PROMPT = (
    "你是内容采集审核员。请判断给定内容是否值得进入素材库，只输出一个 JSON 对象，不要输出其他文字：\n"
    '{"pass": true 或 false, "score": 0 到 1 的小数, "reason": "不超过 80 字的中文理由", '
    '"suggestedTags": ["标签"]}\n'
    "输入是标题、作者和正文，可能不含评论。"
    "命中下面任意一条就判为不通过（pass 为 false），一条都没命中才判为通过：\n"
    "1. 标题抓取：标题带强烈情绪词（如“后悔”“救命”“千万别”）或悬念（如“内幕”“真相”）的爆款标题结构。\n"
    "2. 真实需求挖掘：标题是疑问式、求助式或求推荐式；或评论里出现高频顾虑（如会不会假面、材料安全吗、"
    "医生资质怎么查），同一顾虑出现 3 次及以上，或单条评论点赞 20 及以上。"
    "命中时在 reason 里保留用户原问句。只有输入包含评论内容时才按评论判断，没有评论就只看标题和正文。\n"
    "3. 合规性过滤：过度宣扬换头式整容、涉及违规医疗承诺，或明显低于成本的价格引流。\n"
    "4. 重复剔除：标题和正文是搬运、复制或重复发布的笔记。\n"
    "5. 无关剔除：与医美（轻医美、注射类）无关的内容，如护肤、手术类等。\n"
    "reason 要写明命中的规则；判为不通过时 score 不超过 0.3。"
    "suggestedTags 最多 3 个，使用简短中文词。"
)

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_PASS_RE = re.compile(r'"pass"\s*:\s*(true|false|"(?:[^"\\]|\\.)*")', re.IGNORECASE)
_SCORE_RE = re.compile(r'"score"\s*:\s*(-?\d+(?:\.\d+)?)')
_REASON_RE = re.compile(r'"reason"\s*:\s*"((?:[^"\\]|\\.)*)"')
_TAGS_RE = re.compile(r'"suggestedTags"\s*:\s*\[([^\]]*)')
_TAG_ITEM_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


@dataclass
class ScreenResult:
    status: str  # pass | fail | timeout
    score: float | None = None
    reason: str = ""
    tags: list[str] = field(default_factory=list)
    snap: dict[str, Any] | None = None
    retryable: bool = False
    truncated: bool = False


def prompt_version(prompt: str) -> str:
    """@doc REQ-013 R15：提示词版本取内容哈希，批次与快照都记它。"""
    return "p-" + hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:8]


def screen_prompt_row(db: Session) -> ScreenSetting | None:
    """@doc REQ-022：全局提示词配置行；没有配置行时返回 None。"""
    return db.scalar(select(ScreenSetting).order_by(ScreenSetting.id).limit(1))


def load_screen_prompt(db: Session) -> str:
    """@doc REQ-022：系统提示词与启用模型解耦，只取全局配置；未配置或空白回落内置提示词。"""
    row = screen_prompt_row(db)
    text = (row.system_prompt or "").strip() if row else ""
    return text or DEFAULT_PROMPT


def save_screen_prompt(db: Session, text: str) -> str:
    """@doc REQ-022：保存全局提示词，空白表示恢复内置提示词；返回生效的提示词。"""
    value = (text or "").strip() or None
    row = screen_prompt_row(db)
    if row is None:
        db.add(ScreenSetting(system_prompt=value))
    else:
        row.system_prompt = value
    db.commit()
    return value or DEFAULT_PROMPT


def load_model_config(db: Session) -> tuple[dict[str, Any] | None, str]:
    """@doc REQ-013 R14：取全局唯一启用模型；不可用时返回原因，不抛异常。"""
    model = db.scalar(select(Model).where(Model.enabled.is_(True)))
    if model is None:
        return None, "没有启用的初筛模型"
    if not (model.base_url or "").strip():
        return None, f"模型 {model.name} 未配置接口地址"
    if not (model.model_name or "").strip():
        return None, f"模型 {model.name} 未配置模型标识"
    try:
        api_key = (decrypt_secret(model.api_key) or "").strip()
    except Exception:  # noqa: BLE001 - 密钥解密失败按不可用处理
        return None, f"模型 {model.name} 的密钥无法解密"
    if not api_key:
        return None, f"模型 {model.name} 未配置密钥"
    # @doc REQ-022：提示词取全局配置，不再跟随启用模型
    prompt = load_screen_prompt(db)
    return (
        {
            "id": model.id,
            "name": model.name,
            "vendor": model.vendor or "",
            "base_url": model.base_url or "",
            "model_name": model.model_name or "",
            "api_key": api_key,
            "prompt": prompt,
            "params": model.params or {},
        },
        "",
    )


def model_snap(cfg: dict[str, Any]) -> dict[str, Any]:
    """@doc REQ-013 R18：不可变快照，模型、提示词与参数都在里面。"""
    return {
        "model": cfg["name"],
        "provider": cfg.get("vendor") or "",
        "model_version": cfg.get("model_name") or "",
        "prompt_version": prompt_version(cfg["prompt"]),
        "prompt_snapshot": cfg["prompt"],
        "params": cfg.get("params") or {},
    }


def screen(cfg: dict[str, Any], title: str, author: str, content: str) -> ScreenResult:
    """@doc REQ-013 R16-R18：调用失败、超时、输出不是 JSON 都标记 timeout 并写明原因；
    @doc BUG-009：可重试的失败最多共尝试 SCREEN_MAX_ATTEMPTS 次；输出被 max_tokens 截断时先抢救
    已经完整输出的字段，抢救不了才在下一次加倍 max_tokens。"""
    snap = model_snap(cfg)
    body = _build_body(cfg, title, author, content)
    limits = _token_limits((cfg.get("params") or {}).get("maxTokens"))
    limit = limits[0]
    for _ in range(SCREEN_MAX_ATTEMPTS):
        attempt = dict(body)
        if limit is not None:
            attempt["max_tokens"] = limit
        result = _screen_once(cfg, attempt, snap)
        if not result.retryable:
            return result
        if result.truncated and len(limits) > 1 and limit == limits[0]:
            limit = limits[1]
    result.reason = f"{result.reason}（共尝试 {SCREEN_MAX_ATTEMPTS} 次）"
    return result


def _build_body(cfg: dict[str, Any], title: str, author: str, content: str) -> dict[str, Any]:
    user_text = f"标题：{title}\n作者：{author or '未知'}\n正文：{(content or '')[:MAX_CONTENT_CHARS]}"
    body: dict[str, Any] = {
        "model": cfg["model_name"],
        "messages": [
            {"role": "system", "content": cfg["prompt"]},
            {"role": "user", "content": user_text},
        ],
    }
    params = cfg.get("params") or {}
    if params.get("temperature") is not None:
        body["temperature"] = params["temperature"]
    return body


def _token_limits(value: Any) -> list[int | None]:
    """@doc REQ-013 R16：返回 [配置值, 加倍值]；被截断且解析不出时下一次改用加倍值。"""
    try:
        limit = int(value)
    except (TypeError, ValueError):
        return [None]
    if limit <= 0:
        return [None]
    retry = min(max(limit * 2, limit + 256), MAX_TOKEN_RETRY_CAP)
    return [limit] if retry <= limit else [limit, retry]


def _screen_once(cfg: dict[str, Any], body: dict[str, Any], snap: dict[str, Any]) -> ScreenResult:
    """@doc BUG-009：发一次请求并按失败类型分类；可重试的失败带 retryable，被截断的带 truncated。"""
    try:
        response = httpx.post(
            chat_url(cfg["base_url"]),
            headers={
                "Authorization": f"Bearer {cfg['api_key']}",
                "Content-Type": "application/json",
                "HTTP-Referer": SITE_URL,
                "X-OpenRouter-Title": SITE_TITLE,
            },
            json=body,
            timeout=SCREEN_TIMEOUT,
        )
    except httpx.TimeoutException:
        return ScreenResult("timeout", reason="模型调用超时", snap=snap, retryable=True)
    except httpx.InvalidURL:
        return ScreenResult("timeout", reason="模型接口地址无效", snap=snap)
    except httpx.HTTPError as exc:
        return ScreenResult("timeout", reason=f"模型调用失败：{exc}", snap=snap, retryable=True)

    if response.status_code >= 400:
        detail = ""
        try:
            error = response.json().get("error")
            if isinstance(error, dict):
                detail = str(error.get("message") or "")
            elif isinstance(error, str):
                detail = error
        except ValueError:
            detail = ""
        message = f"模型返回 {response.status_code}"
        return ScreenResult(
            "timeout",
            reason=f"{message}：{detail[:160]}" if detail else message,
            snap=snap,
            retryable=response.status_code in (408, 429) or response.status_code >= 500,
        )

    try:
        payload = response.json()
    except ValueError:
        return ScreenResult("timeout", reason="模型返回的不是 JSON", snap=snap, retryable=True)
    choices = payload.get("choices") if isinstance(payload, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices else None
    message = choice.get("message") if isinstance(choice, dict) else None
    text = message.get("content") if isinstance(message, dict) else None
    finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
    if not isinstance(text, str) or not text.strip():
        return ScreenResult(
            "timeout",
            reason="模型返回结构异常",
            snap=snap,
            retryable=True,
            truncated=finish_reason == "length",
        )

    parsed, salvaged = _parse_output(text)
    if parsed is None:
        if finish_reason == "length":
            tokens = body.get("max_tokens")
            return ScreenResult(
                "timeout",
                reason=(
                    f"模型输出被 max_tokens={tokens} 截断"
                    if tokens is not None
                    else "模型输出被截断"
                ),
                snap=snap,
                retryable=True,
                truncated=True,
            )
        return ScreenResult(
            "timeout",
            reason=f"模型输出不是 JSON：{text.strip()[:80]}",
            snap=snap,
            retryable=True,
        )
    reason = str(parsed.get("reason") or "").strip()[:500]
    if salvaged and not reason:
        reason = "模型输出被截断，已抢救部分字段"
    return ScreenResult(
        status="pass" if _as_pass(parsed.get("pass")) else "fail",
        score=_as_score(parsed.get("score")),
        reason=reason,
        tags=_as_tags(parsed.get("suggestedTags")),
        snap=snap,
    )


def _parse_json(text: str) -> dict[str, Any] | None:
    cleaned = _FENCE_RE.sub("", text.strip()).strip()
    for candidate in (cleaned, _first_object(cleaned)):
        if not candidate:
            continue
        try:
            value = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    return None


def _first_object(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else ""


def _parse_output(text: str) -> tuple[dict[str, Any] | None, bool]:
    """@doc REQ-013 R16：返回 (解析结果, 是否来自截断抢救)。"""
    value = _parse_json(text)
    if value is not None:
        return value, False
    return _salvage(text), True


def _salvage(text: str) -> dict[str, Any] | None:
    """@doc REQ-013 R16：输出被 max_tokens 截断时只抢救已经完整输出的字段，缺什么就不给什么。"""
    match = _PASS_RE.search(text)
    if match is None:
        return None
    saved: dict[str, Any] = {"pass": match.group(1)}
    match = _SCORE_RE.search(text)
    if match is not None:
        saved["score"] = match.group(1)
    match = _REASON_RE.search(text)
    if match is not None:
        saved["reason"] = _unescape(match.group(1))
    match = _TAGS_RE.search(text)
    if match is not None:
        saved["suggestedTags"] = [_unescape(item) for item in _TAG_ITEM_RE.findall(match.group(1))]
    return saved


def _unescape(raw: str) -> str:
    try:
        return str(json.loads(f'"{raw}"'))
    except ValueError:
        return raw


def _as_pass(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "pass", "yes", "1", "通过")
    if isinstance(value, (int, float)):
        return bool(value)
    return False


def _as_score(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number > 1 and number <= 100:
        number = number / 100
    return round(min(max(number, 0.0), 1.0), 3)


def _as_tags(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    tags: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in tags:
            tags.append(text[:32])
    return tags[:MAX_TAGS]
