"""@doc REQ-032：匹配规则校验规范化与命中判定。"""

import pytest

from app.core.match_rules import (
    MAX_NAME_LEN,
    MAX_RULES,
    MAX_TERM_LEN,
    MAX_TERMS,
    normalize_rules,
    rules_hit,
)


def test_normalize_rules_trims_and_drops_empty_terms():
    rules = normalize_rules(
        [
            {"name": "  Retens 核心词 ", "terms": ["  Retens ", "", "   ", "retens 变体"]},
            {"name": "空规则", "terms": ["  ", ""]},
            {"name": "无词条"},
        ]
    )
    assert rules == [{"name": "Retens 核心词", "terms": ["Retens", "retens 变体"]}]


def test_normalize_rules_empty_values():
    assert normalize_rules(None) == []
    assert normalize_rules([]) == []
    assert normalize_rules([{"name": "空", "terms": []}]) == []


def test_normalize_rules_rejects_bad_input():
    cases = [
        ("规则非列表", "x"),
        ("规则非对象", [1]),
        ("词条非列表", [{"name": "a", "terms": "b"}]),
        ("词条非字符串", [{"name": "a", "terms": [1]}]),
        ("名称非字符串", [{"name": 1, "terms": ["x"]}]),
        ("规则超限", [{"name": "a", "terms": ["x"]}] * (MAX_RULES + 1)),
        ("词条超限", [{"name": "a", "terms": ["x"] * (MAX_TERMS + 1)}]),
        ("词条过长", [{"name": "a", "terms": ["字" * (MAX_TERM_LEN + 1)]}]),
        ("名称过长", [{"name": "字" * (MAX_NAME_LEN + 1), "terms": ["x"]}]),
    ]
    for label, value in cases:
        with pytest.raises(ValueError):
            normalize_rules(value)


def test_normalize_rules_accepts_limits():
    rules = normalize_rules(
        [{"name": "字" * MAX_NAME_LEN, "terms": ["词" * MAX_TERM_LEN] * MAX_TERMS}] * MAX_RULES
    )
    assert len(rules) == MAX_RULES
    assert len(rules[0]["terms"]) == MAX_TERMS


def test_rules_hit_matches_title_or_content_ignoring_case_and_spaces():
    rules = [{"name": "核心", "terms": ["Retens", "香港 变美"]}]
    assert rules_hit(rules, "retens 官方账号", "")
    assert rules_hit(rules, "", "这家店做 香港\n变美 很久了")
    assert not rules_hit(rules, "露营装备", "户外")
    assert not rules_hit(rules, None, None)


def test_rules_hit_keeps_item_matching_any_rule():
    rules = [{"name": "A", "terms": ["露营"]}, {"name": "B", "terms": ["徒步"]}]
    assert rules_hit(rules, "", "周末徒步")
    assert not rules_hit(rules, "骑行", "跑步")


def test_rules_hit_without_rules_keeps_everything():
    assert rules_hit(None, "任意", "任意")
    assert rules_hit([], "任意", "任意")
