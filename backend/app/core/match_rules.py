"""匹配规则：本地包含匹配，不参与上游入参。

@doc REQ-032 R2/R3/R4/R6：规则内任一词条命中标题或正文即命中该规则，命中任一规则即保留；
忽略大小写与空白，不用正则；规则为空不过滤。
"""

from __future__ import annotations

import re
from typing import Any

RULES_KEY = "rules"
MAX_RULES = 20
MAX_TERMS = 30
MAX_TERM_LEN = 30
MAX_NAME_LEN = 30

_SPACE_RE = re.compile(r"\s+")


def _text(value: Any, label: str, limit: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label}必须是字符串")
    text = value.strip()
    if len(text) > limit:
        raise ValueError(f"{label}不能超过 {limit} 字")
    return text


def normalize_rules(value: Any) -> list[dict[str, Any]]:
    """@doc REQ-032 R6：校验并规范化；空词条丢弃，没有有效词条的规则整条丢弃。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("匹配规则格式错误")
    if len(value) > MAX_RULES:
        raise ValueError(f"匹配规则最多 {MAX_RULES} 条")
    result: list[dict[str, Any]] = []
    for index, rule in enumerate(value, start=1):
        if not isinstance(rule, dict):
            raise ValueError(f"第 {index} 条匹配规则格式错误")
        raw_name = rule.get("name")
        name = _text("" if raw_name is None else raw_name, f"第 {index} 条规则名称", MAX_NAME_LEN)
        raw_terms = rule.get("terms")
        if raw_terms is None:
            raw_terms = []
        if not isinstance(raw_terms, list):
            raise ValueError(f"第 {index} 条规则的词条格式错误")
        if len(raw_terms) > MAX_TERMS:
            raise ValueError(f"第 {index} 条规则最多 {MAX_TERMS} 个词条")
        terms: list[str] = []
        for term in raw_terms:
            text = _text(term, f"第 {index} 条规则的词条", MAX_TERM_LEN)
            if text:
                terms.append(text)
        if not terms:
            continue
        result.append({"name": name, "terms": terms})
    return result


def fold_text(value: Any) -> str:
    """@doc REQ-032 R4 / REQ-033 R10：去空白并 casefold，供匹配规则与关键词模糊查询共用。"""
    return _SPACE_RE.sub("", str(value or "")).casefold()


def rules_hit(rules: Any, title: Any, content: Any) -> bool:
    """@doc REQ-032 R2/R3/R4：规则为空不过滤；任一规则的任一词条命中标题或正文即保留。"""
    if not isinstance(rules, list) or not rules:
        return True
    title_text = fold_text(title)
    content_text = fold_text(content)
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        for term in rule.get("terms") or []:
            needle = fold_text(term)
            if needle and (needle in title_text or needle in content_text):
                return True
    return False
