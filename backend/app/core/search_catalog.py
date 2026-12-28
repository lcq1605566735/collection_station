"""渠道关键词列表查询接口目录（内置）。

@doc REQ-008：工具管理只接可根据关键词查询的列表查询接口。渠道的接口地址、关键词参数名、
翻页机制与每个统一条件对应的入参名、枚举取值一律取自 doc/tech/tikhub.md，不凭记忆补充。
目录用于向导展示、入参校验，以及 REQ-012 的测试连接探测；探测时必须附带的参数登记在各渠道的 probe 里。
"""

from datetime import datetime
from typing import Any

from app.core.match_rules import RULES_KEY, normalize_rules

# 统一查询条件：向导按此顺序列出全部条件，渠道接口不支持的置灰禁用
CONDITIONS: tuple[dict[str, Any], ...] = (
    {"key": "keyword", "label": "关键词", "type": "text", "required": True, "ph": "输入检索关键词"},
    {"key": "sort", "label": "排序", "type": "select"},
    {"key": "publishTime", "label": "发布时间", "type": "select"},
    {"key": "contentType", "label": "内容垂类", "type": "select"},
    {"key": "duration", "label": "时长", "type": "select"},
    {"key": "pageSize", "label": "每页条数", "type": "number", "unit": "条"},
)

# 采集内容类型：取值沿用渠道字典 kinds 的中文名，接口与库内存英文枚举
CONTENT_TYPES: dict[str, str] = {"article": "文章", "comment": "评论"}


def _opt(label: str, value: str) -> dict[str, str]:
    return {"label": label, "value": value}


CHANNELS: dict[str, dict[str, Any]] = {
    "douyin": {
        "endpoint": "POST /api/v1/douyin/search/fetch_video_search_v1",
        "keywordParam": "keyword",
        "pagination": "游标 cursor：取上一次响应的 cursor，翻页同时回传 search_id 与 backtrace",
        "conditions": {
            "keyword": {"param": "keyword"},
            "sort": {
                "param": "sort_type",
                "options": [_opt("综合", "0"), _opt("最多点赞", "1"), _opt("最新发布", "2")],
            },
            "publishTime": {
                "param": "publish_time",
                "options": [
                    _opt("不限", "0"),
                    _opt("最近一天", "1"),
                    _opt("最近一周", "7"),
                    _opt("最近半年", "180"),
                ],
            },
            "contentType": {
                "param": "content_type",
                "options": [
                    _opt("不限", "0"),
                    _opt("视频", "1"),
                    _opt("图片", "2"),
                    _opt("文章", "3"),
                ],
            },
            "duration": {
                "param": "filter_duration",
                "options": [
                    _opt("不限", "0"),
                    _opt("一分钟内", "0-1"),
                    _opt("一到五分钟", "1-5"),
                    _opt("五分钟以上", "5-10000"),
                ],
            },
        },
    },
    "xhs": {
        "endpoint": "GET /api/v1/xiaohongshu/app_v2/search_notes",
        "keywordParam": "keyword",
        "pagination": "页码 page：取响应 next_page，翻页回传 search_id 与 search_session_id",
        "probe": {
            "page": 1,
            "sort_type": "general",
            "note_type": "不限",
            "time_filter": "不限",
            "source": "explore_feed",
            "ai_mode": 0,
        },
        "conditions": {
            "keyword": {"param": "keyword"},
            "sort": {
                "param": "sort_type",
                "options": [
                    _opt("综合", "general"),
                    _opt("最新", "time_descending"),
                    _opt("最多点赞", "popularity_descending"),
                    _opt("最多评论", "comment_descending"),
                    _opt("最多收藏", "collect_descending"),
                    _opt("英文优先", "english_preferred"),
                ],
            },
            "publishTime": {
                "param": "time_filter",
                "options": [
                    _opt("不限", "不限"),
                    _opt("一天内", "一天内"),
                    _opt("一周内", "一周内"),
                    _opt("半年内", "半年内"),
                ],
            },
            "contentType": {
                "param": "note_type",
                "options": [
                    _opt("不限", "不限"),
                    _opt("视频笔记", "视频笔记"),
                    _opt("普通笔记", "普通笔记"),
                    _opt("直播笔记", "直播笔记"),
                ],
            },
        },
    },
    "bili": {
        "endpoint": "GET /api/v1/bilibili/web/fetch_general_search",
        "keywordParam": "keyword",
        "pagination": "页码 page 与每页条数 page_size 均必填",
        # @doc REQ-012 R1：web 综合搜索 4 个参数全部必填，探测时按最小页取
        "probe": {"order": "totalrank", "page": 1, "page_size": 1},
        "conditions": {
            "keyword": {"param": "keyword", "required": True},
            "sort": {
                "param": "order",
                "required": True,
                "options": [
                    _opt("综合", "totalrank"),
                    _opt("最多播放", "click"),
                    _opt("最新发布", "pubdate"),
                    _opt("最多弹幕", "dm"),
                    _opt("最多收藏", "stow"),
                ],
            },
            "publishTime": {
                "param": "pubtime_begin_s / pubtime_end_s",
                "type": "daterange",
                "note": "执行时换算为 10 位时间戳，起点必须早于终点",
            },
            "duration": {
                "param": "duration",
                "options": [
                    _opt("全部", "0"),
                    _opt("十分钟以下", "1"),
                    _opt("10 至 30 分钟", "2"),
                    _opt("30 至 60 分钟", "3"),
                    _opt("60 分钟以上", "4"),
                ],
                "note": "入参为 integer，执行时按整数传",
            },
            "pageSize": {"param": "page_size", "required": True},
        },
    },
    "weibo": {
        "endpoint": "GET /api/v1/weibo/web_v2/fetch_advanced_search",
        "keywordParam": "q",
        "pagination": "页码 page：默认 1",
        "conditions": {
            "keyword": {"param": "q"},
            "publishTime": {
                "param": "timescope",
                "type": "daterange",
                "note": "执行时拼成 custom:开始日期-0:结束日期-23",
            },
            "contentType": {
                "param": "include_type",
                "options": [
                    _opt("全部", "all"),
                    _opt("图片", "pic"),
                    _opt("视频", "video"),
                    _opt("音乐", "music"),
                    _opt("链接", "link"),
                ],
            },
        },
    },
    "wx": {
        "endpoint": "POST /api/v1/wechat_search/v2/fetch_search",
        "keywordParam": "keyword",
        "pagination": "游标 cursor：首页留空，翻页原样传回；只传 offset 会回到第一页",
        "probe": {
            "business_type": "article",
            "sort": 0,
            "publish_time": 0,
            "offset": 0,
            "cursor": None,
            "raw": False,
        },
        "conditions": {
            "keyword": {"param": "keyword", "note": "长度 1 至 100 字"},
            "sort": {
                "param": "sort",
                "options": [_opt("不限", "default"), _opt("最新", "latest"), _opt("最热", "hot")],
                "note": "入参为 integer 或 string，执行时按枚举原值传",
            },
            "publishTime": {
                "param": "publish_time",
                "options": [
                    _opt("不限", "all"),
                    _opt("最近一天", "day"),
                    _opt("最近七天", "week"),
                    _opt("最近半年", "half_year"),
                ],
            },
            "contentType": {
                "param": "business_type",
                "default": "article",
                "options": [
                    _opt("文章", "article"),
                ],
                "note": "当前仅实现文章采集，不支持非文章垂类",
            },
        },
    },
    "zhihu": {
        "endpoint": "GET /api/v1/zhihu/web/fetch_article_search_v3",
        "keywordParam": "keyword",
        "pagination": "偏移 offset：取响应 paging.next 的服务端位置，string 类型；回传 search_hash_id",
        # @doc REQ-012 R1：limit 入参为 string 类型，探测时只取 1 条
        "probe": {"limit": "1"},
        "conditions": {
            "keyword": {"param": "keyword"},
            "sort": {
                "param": "sort",
                "options": [_opt("综合", ""), _opt("最多赞同", "upvoted_count")],
                "note": "设置筛选时自动传 search_source=Filter",
            },
            "contentType": {
                "param": "vertical",
                "options": [
                    _opt("不限", ""),
                    _opt("只看回答", "answer"),
                    _opt("只看文章", "article"),
                    _opt("只看视频", "zvideo"),
                ],
            },
            "pageSize": {"param": "limit", "note": "入参为 string 类型，默认 20"},
        },
    },
}

_LABEL_TO_VALUE = {label: value for value, label in CONTENT_TYPES.items()}


def channel_ids() -> list[str]:
    return list(CHANNELS)


def content_type_options(kinds: list[str]) -> list[dict[str, str]]:
    """按渠道字典 kinds 生成可选采集内容类型。"""
    return [
        {"value": _LABEL_TO_VALUE[kind], "label": kind}
        for kind in kinds
        if kind in _LABEL_TO_VALUE and _LABEL_TO_VALUE[kind] == "article"
    ]


def condition_specs(platform: str) -> list[dict[str, Any]]:
    """返回全部统一条件，标注该渠道接口是否支持、对应入参名与可选值。"""
    channel = CHANNELS.get(platform) or {}
    supported = channel.get("conditions", {})
    result: list[dict[str, Any]] = []
    for cond in CONDITIONS:
        key = cond["key"]
        item: dict[str, Any] = {
            "key": key,
            "label": cond["label"],
            "type": cond["type"],
            "required": bool(cond.get("required")),
            "supported": key in supported,
            "param": None,
            "options": [],
        }
        for extra in ("ph", "unit"):
            if cond.get(extra):
                item[extra] = cond[extra]
        cap = supported.get(key)
        if cap:
            item["param"] = cap.get("param")
            item["type"] = cap.get("type", cond["type"])
            item["required"] = bool(cap.get("required", cond.get("required")))
            item["options"] = [dict(option) for option in cap.get("options", [])]
            for extra in ("unit", "note", "default"):
                if cap.get(extra) is not None:
                    item[extra] = cap[extra]
        result.append(item)
    return result


def _parse_date(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}日期格式应为 YYYY-MM-DD")
    text = value.strip()
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"{label}日期格式应为 YYYY-MM-DD") from None
    return text


def _parse_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{label}必须为整数")
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValueError(f"{label}必须为整数") from None
    if number < 0:
        raise ValueError(f"{label}不能为负数")
    return number


def _validate_value(spec: dict[str, Any], value: Any) -> Any:
    label = spec["label"]
    kind = spec["type"]
    if kind == "text":
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label}不能为空")
        return value.strip()
    if kind == "select":
        allowed = [option["value"] for option in spec.get("options", [])]
        if not isinstance(value, str) or value not in allowed:
            raise ValueError(f"{label}取值不在该渠道接口的枚举内")
        return value
    if kind == "number":
        number = _parse_int(value, label)
        if number < 1:
            raise ValueError(f"{label}必须为正整数")
        return number
    if kind == "daterange":
        if not isinstance(value, dict):
            raise ValueError(f"{label}需要起止日期")
        start = _parse_date(value.get("start"), f"{label}开始")
        end = _parse_date(value.get("end"), f"{label}结束")
        if start > end:
            raise ValueError(f"{label}开始日期不能晚于结束日期")
        return {"start": start, "end": end}
    if kind == "numberrange":
        if not isinstance(value, dict):
            raise ValueError(f"{label}需要最小值或最大值")
        result: dict[str, int] = {}
        for side, name in (("min", "最小值"), ("max", "最大值")):
            raw = value.get(side)
            if raw is None or raw == "":
                continue
            result[side] = _parse_int(raw, f"{label}{name}")
        if not result:
            raise ValueError(f"{label}至少填写最小值或最大值")
        if "min" in result and "max" in result and result["min"] > result["max"]:
            raise ValueError(f"{label}最小值不能大于最大值")
        return result
    raise ValueError(f"{label}类型无法识别")


def validate_conds(platform: str, conds: Any) -> dict[str, Any]:
    """校验并规范化查询条件；非法时抛 ValueError，消息直接用于接口报错。"""
    if not isinstance(conds, dict):
        raise ValueError("查询条件格式错误")
    if platform == "wx" and conds.get("contentType", "article") != "article":
        raise ValueError("公众号当前仅实现文章采集，不支持非文章垂类")
    specs = {spec["key"]: spec for spec in condition_specs(platform)}
    # @doc REQ-032 R5/R6：匹配规则只做本地过滤，不是上游入参，单独校验后原样带出
    rules = normalize_rules(conds.get(RULES_KEY))
    for key in conds:
        if key != RULES_KEY and key not in specs:
            raise ValueError(f"未知查询条件：{key}")
    result: dict[str, Any] = {}
    for key, spec in specs.items():
        if not spec["supported"]:
            if key in conds:
                raise ValueError(f"该渠道接口不支持查询条件：{spec['label']}")
            continue
        if key not in conds:
            if spec["required"]:
                raise ValueError(f"该渠道接口要求填写：{spec['label']}")
            continue
        result[key] = _validate_value(spec, conds[key])
    if rules:
        result[RULES_KEY] = rules
    return result
