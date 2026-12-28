"""@doc REQ-013 R7-R19：采集解析、参数拼接、AI 初筛与批次执行体的单测。"""

from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select, update

from app.core import collector
from app.core.collector import (
    CollectItem,
    PageResult,
    build_params,
    fetch_payload,
    parse_page,
    parse_weibo_time,
    strip_html,
    url_hash,
)
from app.core.config import settings
from app.core.db import SessionLocal, utcnow
from app.core.screening import (
    DEFAULT_PROMPT,
    ScreenResult,
    load_model_config,
    load_screen_prompt,
    model_snap,
    prompt_version,
    save_screen_prompt,
    screen,
)
from app.core.search_catalog import CHANNELS
from app.core.worker import run_batch
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.material import Material
from app.models.model import Model
from app.models.review import ReviewItem
from app.models.screen_setting import ScreenSetting
from app.models.tool import Tool

SHANGHAI = timezone(timedelta(hours=8))
NOW = datetime(2026, 12, 15, 4, 0, 0)


class _Response:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


def _chat(content):
    return {"choices": [{"message": {"content": content}}]}


# ---------- 采集解析 ----------


def test_url_hash_and_strip_html():
    assert url_hash("douyin", "https://a/1") == url_hash("douyin", "https://a/1")
    assert url_hash("douyin", "https://a/1") != url_hash("bili", "https://a/1")
    assert len(url_hash("douyin", "https://a/1")) == 40
    assert strip_html("<em>露营</em>装备&amp;配件") == "露营装备&配件"
    assert strip_html(None) == ""


def test_parse_weibo_time_restores_beijing_time():
    assert parse_weibo_time("30分钟前", NOW) == datetime(2026, 12, 15, 3, 30)
    assert parse_weibo_time("15秒前", NOW) == datetime(2026, 12, 15, 3, 59, 45)
    assert parse_weibo_time("刚刚", NOW) == NOW
    assert parse_weibo_time("今天 09:30", NOW) == datetime(2026, 12, 15, 1, 30)
    assert parse_weibo_time("昨天 09:30", NOW) == datetime(2026, 12, 14, 1, 30)
    assert parse_weibo_time("12月13日 19:30", NOW) == datetime(2026, 12, 13, 11, 30)
    assert parse_weibo_time("2026-12-01 08:00", NOW) == datetime(2026, 12, 1, 0, 0)
    assert parse_weibo_time("2026-12-01", NOW) == datetime(2026, 11, 30, 16, 0)
    assert parse_weibo_time("看不懂的时间", NOW) is None
    assert parse_weibo_time("", NOW) is None


def test_build_params_maps_conditions_and_paging():
    douyin = build_params(
        "douyin",
        {"keyword": "露营", "sort": "1", "publishTime": "7", "contentType": None},
        {"keyword": "露营", "cursor": 20, "search_id": "impr-1", "backtrace": "bt"},
    )
    assert douyin == {
        "sort_type": "1",
        "publish_time": "7",
        "keyword": "露营",
        "cursor": 20,
        "search_id": "impr-1",
        "backtrace": "bt",
    }

    bili = build_params(
        "bili",
        {
            "keyword": "露营",
            "publishTime": {"start": "2026-12-01", "end": "2026-12-02"},
            "pageSize": 20,
            "duration": "1",
        },
        {"keyword": "露营", "page": 2},
    )
    assert bili["pubtime_begin_s"] == int(datetime(2026, 12, 1, tzinfo=SHANGHAI).timestamp())
    assert bili["pubtime_end_s"] == int(
        datetime(2026, 12, 2, 23, 59, 59, tzinfo=SHANGHAI).timestamp()
    )
    assert bili["order"] == "totalrank"
    assert bili["page_size"] == 20
    assert bili["duration"] == 1
    assert bili["page"] == 2
    assert bili["keyword"] == "露营"

    weibo = build_params(
        "weibo",
        {"keyword": "露营", "publishTime": {"start": "2026-12-01", "end": "2026-12-02"}},
        {"keyword": "露营"},
    )
    assert weibo == {
        "timescope": "custom:2026-12-01-0:2026-12-02-23",
        "q": "露营",
        "page": 1,
    }

    zhihu = build_params(
        "zhihu", {"keyword": "露营", "pageSize": 20}, {"keyword": "露营", "offset": 20}
    )
    assert zhihu == {"limit": "20", "keyword": "露营", "offset": "20"}


def test_parse_page_douyin():
    payload = {
        "data": {
            "data": [
                {
                    "aweme_info": {
                        "aweme_id": "7300001",
                        "desc": "露营装备测评",
                        "create_time": 1765000000,
                        "author": {"nickname": "阿屋"},
                        "video": {"cover": {"url_list": ["https://img/1.jpg"]}},
                        "statistics": {
                            "digg_count": 1200,
                            "comment_count": 30,
                            "share_count": 5,
                            "play_count": 90000,
                        },
                    }
                },
                {"type": 2, "user_info": {}},
            ],
            "has_more": True,
            "cursor": 20,
            "log_pb": {"impr_id": "impr-1"},
            "backtrace": "bt",
        }
    }
    page = parse_page("douyin", payload, {"keyword": "露营"})
    assert len(page.items) == 1
    item = page.items[0]
    assert item.url == "https://www.douyin.com/video/7300001"
    assert item.title == "露营装备测评"
    assert item.author == "阿屋"
    assert item.cover_url == "https://img/1.jpg"
    assert (item.likes, item.comments, item.shares, item.views) == (1200, 30, 5, 90000)
    assert item.publish_at == datetime.fromtimestamp(1765000000, tz=timezone.utc).replace(tzinfo=None)
    assert page.has_more is True
    assert page.state == {"cursor": 20, "search_id": "impr-1", "backtrace": "bt"}


def test_parse_page_bili():
    payload = {
        "data": {
            "data": {
                "result": [
                    {
                        "bvid": "BV1xx",
                        "title": "<em>露营</em>装备",
                        "description": " 详细描述 ",
                        "pic": "//img/1.jpg",
                        "play": 100,
                        "review": 5,
                        "like": 50,
                        "pubdate": 1765000000,
                        "author": "UP 主",
                    }
                ],
                "page": 1,
                "numPages": 3,
            }
        }
    }
    page = parse_page("bili", payload, {"keyword": "露营"})
    item = page.items[0]
    assert item.url == "https://www.bilibili.com/video/BV1xx"
    assert item.title == "露营装备"
    assert item.content == "详细描述"
    assert item.cover_url == "https://img/1.jpg"
    assert (item.likes, item.comments, item.views) == (50, 5, 100)
    assert page.has_more is True
    assert page.state == {"page": 2}


def test_parse_page_weibo():
    payload = {
        "data": {
            "parsed_data": {
                "results": [
                    {
                        "weibo_id": "1",
                        "user_nick": "阿屋",
                        "publish_time": "12月13日 19:30",
                        "post_url": "//weibo.com/1",
                        "content": "<a>露营</a>装备   测评",
                        "media": {"images": ["https://img/2.jpg"]},
                        "interaction": {"repost_count": 3, "comment_count": 7, "like_count": 11},
                    }
                ]
            }
        }
    }
    page = parse_page("weibo", payload, {"keyword": "露营", "page": 1})
    item = page.items[0]
    assert item.url == "https://weibo.com/1"
    assert item.title == "露营装备 测评"
    assert item.author == "阿屋"
    assert item.cover_url == "https://img/2.jpg"
    assert (item.likes, item.comments, item.shares) == (11, 7, 3)
    assert item.publish_at == parse_weibo_time("12月13日 19:30", NOW)
    assert page.has_more is True
    assert page.state == {"page": 2}


def test_parse_page_zhihu():
    payload = {
        "data": {
            "data": [
                {
                    "type": "search_result",
                    "object": {
                        "type": "article",
                        "title": "露营装备清单",
                        "excerpt": "摘录",
                        "url": "https://api.zhihu.com/articles/123",
                        "voteup_count": 88,
                        "comment_count": 4,
                        "created_time": 1765000000,
                        "author": {"name": "知乎作者"},
                    },
                },
                {
                    "type": "knowledge_result",
                    "object": {
                        "url": "https://www.zhihu.com/topic/1",
                        "body": {
                            "title": "露营",
                            "description": "描述",
                            "authors": [{"name": "作者B"}],
                            "show_image": "https://img/3.jpg",
                            "publish_at": 1765000000,
                        },
                    },
                },
                {"type": "other", "object": None},
            ],
            "paging": {"is_end": False, "next": "https://www.zhihu.com/api/v4/search_v3?offset=20&search_hash_id=test-session"},
        }
    }
    page = parse_page("zhihu", payload, {"keyword": "露营", "offset": 0})
    assert len(page.items) == 1
    first = page.items[0]
    assert first.url == "https://www.zhihu.com/p/123"
    assert first.author == "知乎作者"
    assert (first.likes, first.upvotes, first.comments) == (88, 88, 4)
    assert page.has_more is True
    assert page.state == {"offset": 20, "search_hash_id": "test-session"}


def test_parse_page_rejects_unregistered_channel():
    with pytest.raises(ValueError, match="unknown 渠道的响应解析未登记"):
        parse_page("unknown", {"data": {}}, {})
    with pytest.raises(ValueError, match="上游响应缺少 data"):
        parse_page("douyin", {}, {})


def _xhs_payload():
    return {
        "code": 200,
        "data": {
            "code": 0,
            "success": True,
            "data": {"items": [{"model_type": "note", "note": {
                "id": "note-1", "title": "<em>家常菜</em>&amp;教程", "desc": "<b>一周菜单</b>",
                "user": {"nickname": "作者"}, "timestamp": 1795590033,
                "images_list": [{"url": "//img/cover.jpg"}], "cover_image_index": 0,
                "liked_count": "14387", "comments_count": 175, "shared_count": 2783,
                "collected_count": 9827, "xsec_token": "synthetic-token",
            }}]},
            "search_id": "search-test", "search_session_id": "session-test",
            "page": 1, "next_page": 2,
        },
    }


def _wx_payload():
    return {
        "code": 200,
        "data": {
            "business_type": 2, "continue_flag": 1, "no_more": None,
            "offset": 37, "cursor": "synthetic-cursor", "count": 37,
            "items": [{
                "docID": "13140899975869571857",
                "doc_url": "http://mp.weixin.qq.com/s?__biz=test&mid=1&idx=1#rd",
                "title": "今天，<em>人民日报</em>评论！", "desc": "<em>摘要</em>&amp;正文",
                "source": {"title": "人民日报", "tag": [{"title": "阅读 10万+", "type": 2}]},
                "thumbUrl": "//img/article.jpg", "timestamp": 1797306879, "date": 1797306879,
            }],
        },
    }


def test_parse_xhs_response_and_next_page():
    payload = _xhs_payload()
    payload["data"]["data"]["items"].extend([
        None, "invalid", {"model_type": "onebox_dsl", "note": {"id": "not-a-note"}},
        {"model_type": "note", "note": None}, {"model_type": "note", "note": {}},
    ])
    page = parse_page("xhs", payload, {})
    assert len(page.items) == 1
    item = page.items[0]
    assert (item.title, item.content, item.author) == ("家常菜&教程", "一周菜单", "作者")
    assert item.url == "https://www.xiaohongshu.com/explore/note-1"
    assert item.cover_url == "https://img/cover.jpg"
    assert (item.likes, item.comments, item.shares, item.views) == (14387, 175, 2783, 0)
    assert item.publish_at == datetime.fromtimestamp(1795590033, timezone.utc).replace(tzinfo=None)
    assert page.has_more is True
    assert page.state == {"page": 2, "search_id": "search-test", "search_session_id": "session-test"}
    params = build_params("xhs", {"keyword": "家常菜", "sort": "time_descending"}, page.state)
    assert params["page"] == 2
    assert params["search_id"] == "search-test"
    assert params["search_session_id"] == "session-test"
    assert params["sort_type"] == "time_descending"
    payload["data"]["data"]["items"][0]["note"]["xsec_token"] = "another-token"
    assert parse_page("xhs", payload, {}).items[0].url == item.url


@pytest.mark.parametrize("metadata,expected", [
    ({"next_page": 7}, True), ({"next_page": 0}, None), ({"next_page": 1}, True),
    ({"next_page": None}, None), ({"has_more": False}, False), ({"has_more": "0"}, False),
])
def test_xhs_paging_metadata(metadata, expected):
    payload = _xhs_payload()
    payload["data"].update(metadata)
    if expected is None:
        with pytest.raises(ValueError, match="next_page"):
            parse_page("xhs", payload, {"page": 1})
        return
    page = parse_page("xhs", payload, {"page": 1})
    assert page.has_more is expected
    if metadata.get("next_page") == 7:
        assert page.state["page"] == 7


def test_xhs_missing_paging_metadata_and_optional_fields():
    payload = _xhs_payload()
    data = payload["data"]
    for key in ("next_page", "page", "search_id", "search_session_id"):
        data.pop(key)
    note = data["data"]["items"][0]["note"]
    note.update(title=None, user=None, timestamp=None, liked_count=None, cover_image_index=9,
                images_list=[{"url_size_large": "//img/large.jpg"}])
    state = {"page": 3, "search_id": "keep-search", "search_session_id": "keep-session"}
    page = parse_page("xhs", payload, state)
    assert page.state == {**state, "page": 4}
    assert page.has_more is True
    assert page.items[0].title == "一周菜单"
    assert page.items[0].author == ""
    assert page.items[0].likes == 0
    assert page.items[0].publish_at is None
    assert page.items[0].cover_url == "https://img/large.jpg"
    data["data"]["has_more"] = False
    assert parse_page("xhs", payload, state).has_more is False


def test_parse_wx_article_response_and_cursor():
    payload = _wx_payload()
    payload["data"]["items"].extend([
        None, "invalid", {"doc_url": "https://example.com/s/x"},
        {"doc_url": "javascript:alert(1)"}, {"doc_url": "http://[invalid"},
        {"doc_url": "https://mp.weixin.qq.com/account"}, {"docID": "no-link"},
    ])
    page = parse_page("wx", payload, {})
    assert len(page.items) == 1
    item = page.items[0]
    assert (item.title, item.content, item.author) == ("今天，人民日报评论！", "摘要&正文", "人民日报")
    assert item.url == payload["data"]["items"][0]["doc_url"]
    assert item.cover_url == "https://img/article.jpg"
    assert (item.views, item.likes, item.comments, item.shares) == (100000, 0, 0, 0)
    assert item.publish_at == datetime.fromtimestamp(1797306879, timezone.utc).replace(tzinfo=None)
    assert page.has_more is True
    assert page.state == {"offset": 37, "cursor": "synthetic-cursor"}
    params = build_params("wx", {"keyword": "人民日报", "sort": "latest", "publishTime": "week"}, page.state)
    assert params == {
        "keyword": "人民日报", "business_type": "article", "raw": False,
        "sort": "latest", "publish_time": "week", "offset": 37, "cursor": "synthetic-cursor",
    }


@pytest.mark.parametrize("metadata,state", [
    ({"continue_flag": 0}, {}), ({"continue_flag": "0"}, {}),
    ({"no_more": True}, {}), ({"no_more": "1"}, {}),
    ({"cursor": None}, {}), ({"cursor": ""}, {}), ({"cursor": " "}, {}),
    ({"cursor": 123}, {}), ({}, {"cursor": "synthetic-cursor", "offset": 0}),
])
def test_wx_paging_stops(metadata, state):
    payload = _wx_payload()
    payload["data"].update(metadata)
    if "cursor" in metadata:
        with pytest.raises(ValueError, match="分页游标"):
            parse_page("wx", payload, state)
        return
    if state.get("cursor"):
        page = parse_page("wx", payload, state)
        assert page.has_more is True and page.state["cursor"] == state["cursor"]
        return
    assert parse_page("wx", payload, state).has_more is False


@pytest.mark.parametrize("label,views", [
    ("阅读 1.2万", 12000), ("阅读 2,345", 2345), ("阅读 10万+", 100000),
    ("点赞 10万+", 0), (None, 0),
])
def test_wx_optional_fields_and_read_count(label, views):
    payload = _wx_payload()
    row = payload["data"]["items"][0]
    row.update(timestamp=None, title=None, desc=None, thumbUrl=None)
    row["source"] = {"tag": [None, {"title": label}]}
    item = parse_page("wx", payload, {}).items[0]
    assert item.title == "公众号文章"
    assert item.author == item.cover_url == item.content == ""
    assert item.views == views
    assert item.publish_at == datetime.fromtimestamp(row["date"], timezone.utc).replace(tzinfo=None)


@pytest.mark.parametrize("platform,factory", [("xhs", _xhs_payload), ("wx", _wx_payload)])
def test_recovered_channels_empty_and_malformed_lists(platform, factory):
    payload = factory()
    node = payload["data"]["data"] if platform == "xhs" else payload["data"]
    node["items"] = []
    page = parse_page(platform, payload, {})
    assert page.items == [] and page.has_more is (platform == "wx")
    for value in (None, {}, "bad-list"):
        node["items"] = value
        with pytest.raises(ValueError, match="缺少.*列表"):
            parse_page(platform, payload, {})


def test_xhs_nested_business_failure():
    payload = _xhs_payload()
    payload["data"].update(code=-1, success=False)
    with pytest.raises(ValueError, match="小红书上游业务失败"):
        parse_page("xhs", payload, {})


@pytest.mark.parametrize("platform", ["xhs", "wx"])
def test_recovered_channel_defaults_do_not_mutate_catalog(platform):
    defaults = dict(CHANNELS[platform]["probe"])
    assert build_params(platform, {"keyword": "测试"}, {}) == {"keyword": "测试", **defaults}
    build_params(platform, {"keyword": "自定义", "sort": "latest"}, {"page": 8, "cursor": "next", "offset": 37})
    assert CHANNELS[platform]["probe"] == defaults
    assert build_params("bili", {"keyword": "测试"}, {})["page_size"] == 20


def test_fetch_payload_maps_errors(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return _Response(200, {"code": 200, "data": {"ok": True}})

    monkeypatch.setattr(collector.httpx, "request", fake_request)
    body, error = fetch_payload(
        "https://api.tikhub.io",
        "tk-test",
        "POST /api/v1/douyin/search/fetch_video_search_v1",
        {"keyword": "露营"},
    )
    assert error is None
    assert body == {"code": 200, "data": {"ok": True}}
    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url == "https://api.tikhub.io/api/v1/douyin/search/fetch_video_search_v1"
    assert kwargs["json"] == {"keyword": "露营"}
    assert kwargs["headers"]["Authorization"] == "Bearer tk-test"

    def get_request(method, url, **kwargs):
        assert kwargs["params"] == {"keyword": "露营"}
        return _Response(200, {"code": 200, "data": {}})

    monkeypatch.setattr(collector.httpx, "request", get_request)
    assert fetch_payload("https://api.tikhub.io", "k", "GET /api/v1/bili/web/x", {"keyword": "露营"})[1] is None

    cases = [
        (_Response(429, {}), "上游限流（429）"),
        (_Response(400, {"detail": "参数错误"}), "上游返回 400：参数错误"),
        (_Response(500, None), "上游返回 500"),
        (_Response(200, {"code": 500, "detail": "上游内部错误"}), "上游返回业务码 500：上游内部错误"),
        (_Response(200, None), "上游返回的不是 JSON"),
    ]
    for response, expected in cases:
        monkeypatch.setattr(collector.httpx, "request", lambda *a, **k: response)
        body, error = fetch_payload("https://api.tikhub.io", "k", "GET /x", {})
        assert body is None
        assert error == expected, expected

    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(collector.httpx, "request", timeout)
    assert fetch_payload("https://api.tikhub.io", "k", "GET /x", {}) == (None, "连接超时")


# ---------- AI 初筛 ----------


def test_prompt_version_is_content_hash():
    assert prompt_version("abc") == prompt_version("abc")
    assert prompt_version("abc").startswith("p-")
    assert prompt_version("abc") != prompt_version("abd")


def test_load_model_config_returns_enabled_model(db):
    cfg, error = load_model_config(db)
    assert error == ""
    assert cfg is not None
    assert cfg["name"] == "glint-gpt-4-ai"
    # @doc REQ-022：提示词取全局配置，未配置时回落内置提示词，不再用启用模型自带的提示词
    assert db.scalar(select(Model).where(Model.name == "glint-gpt-4-ai")).system_prompt != DEFAULT_PROMPT
    assert cfg["prompt"] == DEFAULT_PROMPT
    assert cfg["api_key"]
    snap = model_snap(cfg)
    assert snap["model"] == "glint-gpt-4-ai"
    assert snap["prompt_version"] == prompt_version(DEFAULT_PROMPT)
    assert snap["prompt_snapshot"] == DEFAULT_PROMPT


def test_builtin_prompt_lists_five_rejection_rules():
    # @doc REQ-022：内置提示词就是用户给的五类筛选规则，任一命中都不通过
    for keyword in ("标题抓取", "真实需求挖掘", "合规性过滤", "重复剔除", "无关剔除"):
        assert keyword in DEFAULT_PROMPT
    assert "命中下面任意一条就判为不通过" in DEFAULT_PROMPT
    assert "只有输入包含评论内容时才按评论判断" in DEFAULT_PROMPT


def test_screen_prompt_falls_back_to_builtin_and_prefers_saved_text(db):
    assert load_screen_prompt(db) == DEFAULT_PROMPT

    db.add(ScreenSetting(system_prompt="   "))
    db.commit()
    assert load_screen_prompt(db) == DEFAULT_PROMPT

    assert save_screen_prompt(db, "  自定义提示词  ") == "自定义提示词"
    assert load_screen_prompt(db) == "自定义提示词"
    assert db.scalar(select(ScreenSetting)).system_prompt == "自定义提示词"
    cfg, error = load_model_config(db)
    assert error == ""
    assert cfg["prompt"] == "自定义提示词"
    assert model_snap(cfg)["prompt_version"] == prompt_version("自定义提示词")


def test_screen_prompt_is_independent_from_enabled_model(db):
    save_screen_prompt(db, "全局提示词")
    model = db.scalar(select(Model).where(Model.name == "glint-gpt-4-ai"))
    model.system_prompt = "模型自带提示词"
    db.commit()
    cfg, error = load_model_config(db)
    assert error == ""
    assert cfg["prompt"] == "全局提示词"

    save_screen_prompt(db, "新的全局提示词")
    db.expire_all()
    assert db.scalar(select(Model).where(Model.enabled.is_(True))).name == "glint-gpt-4-ai"


def test_load_model_config_reports_reasons(db):
    for record in db.scalars(select(Model)).all():
        record.enabled = False
    db.commit()
    assert load_model_config(db) == (None, "没有启用的初筛模型")

    model = db.scalar(select(Model).where(Model.name == "glint-gpt-4-ai"))
    model.enabled = True
    model.base_url = ""
    db.commit()
    cfg, error = load_model_config(db)
    assert cfg is None and "未配置接口地址" in error

    model.base_url = "https://api.openai.com/v1"
    model.model_name = ""
    db.commit()
    cfg, error = load_model_config(db)
    assert cfg is None and "未配置模型标识" in error

    model.model_name = "gpt-4o-mini"
    model.api_key = None
    db.commit()
    cfg, error = load_model_config(db)
    assert cfg is None and "未配置密钥" in error


def _cfg(**overrides):
    cfg = {
        "id": 1,
        "name": "glint-m4",
        "vendor": "MiniMax",
        "base_url": "https://openrouter.ai/api/v1",
        "model_name": "minimax/minimax-m4",
        "api_key": "sk-test",
        "prompt": DEFAULT_PROMPT,
        "params": {"temperature": 0.3, "maxTokens": 300},
    }
    cfg.update(overrides)
    return cfg


def test_screen_parses_structured_output(monkeypatch):
    seen = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, body=json, timeout=timeout)
        return _Response(
            200,
            _chat(
                '```json\n{"pass": true, "score": 87, "reason": "主题明确", '
                '"suggestedTags": ["露营", "装备", "露营"]}\n```'
            ),
        )

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "露营装备清单", "阿屋", "正文" * 10)
    assert result.status == "pass"
    assert result.score == 0.87
    assert result.reason == "主题明确"
    assert result.tags == ["露营", "装备"]
    assert result.snap["model"] == "glint-m4"
    assert result.snap["model_version"] == "minimax/minimax-m4"
    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer sk-test"
    assert seen["headers"]["HTTP-Referer"]
    assert seen["body"]["model"] == "minimax/minimax-m4"
    assert seen["body"]["temperature"] == 0.3
    assert seen["body"]["max_tokens"] == 300
    assert seen["body"]["messages"][0]["role"] == "system"
    assert "标题：露营装备清单" in seen["body"]["messages"][1]["content"]
    assert seen["timeout"] == 60.0


def test_screen_marks_fail_and_timeout(monkeypatch):
    monkeypatch.setattr(
        "app.core.screening.httpx.post",
        lambda *a, **k: _Response(200, _chat('{"pass": false, "score": 0.2, "reason": "广告"}')),
    )
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "fail"
    assert result.score == 0.2
    assert result.tags == []

    cases = [
        (_Response(200, _chat("不是 JSON")), "模型输出不是 JSON"),
        (_Response(200, {"choices": []}), "模型返回结构异常"),
        (_Response(200, None), "模型返回的不是 JSON"),
        (_Response(429, {"error": {"message": "限流"}}), "模型返回 429：限流"),
    ]
    for response, expected in cases:
        monkeypatch.setattr("app.core.screening.httpx.post", lambda *a, **k: response)
        result = screen(_cfg(), "标题", "", "")
        assert result.status == "timeout", expected
        assert expected in result.reason
        assert result.snap is not None

    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr("app.core.screening.httpx.post", timeout)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "timeout"
    assert result.reason == "模型调用超时（共尝试 3 次）"


def test_screen_gives_up_after_three_attempts(monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs.get("json"))
        return _Response(200, {"choices": []})

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "timeout"
    assert result.reason == "模型返回结构异常（共尝试 3 次）"
    assert len(calls) == 3


def test_screen_stops_retrying_once_a_retry_succeeds(monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs.get("json"))
        if len(calls) == 1:
            raise httpx.TimeoutException("timeout")
        if len(calls) == 2:
            return _Response(200, _chat("不是 JSON"))
        return _Response(200, _chat('{"pass": true, "score": 0.9, "reason": "主题明确"}'))

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "pass"
    assert result.score == 0.9
    assert len(calls) == 3


def test_screen_does_not_retry_unrecoverable_failures(monkeypatch):
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs.get("json"))
        return _Response(401, {"error": {"message": "密钥无效"}})

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "timeout"
    assert result.reason == "模型返回 401：密钥无效"
    assert len(calls) == 1

    calls.clear()

    def bad_url(*args, **kwargs):
        calls.append(kwargs.get("json"))
        raise httpx.InvalidURL("bad url")

    monkeypatch.setattr("app.core.screening.httpx.post", bad_url)
    result = screen(_cfg(), "标题", "", "")
    assert result.reason == "模型接口地址无效"
    assert len(calls) == 1


def test_screen_retries_server_errors_and_scales_tokens_on_empty_output(monkeypatch):
    calls = []

    def busy(*args, **kwargs):
        calls.append(kwargs.get("json"))
        return _Response(503, {"error": {"message": "上游繁忙"}})

    monkeypatch.setattr("app.core.screening.httpx.post", busy)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "timeout"
    assert result.reason == "模型返回 503：上游繁忙（共尝试 3 次）"
    assert len(calls) == 3

    calls.clear()

    def empty_then_valid(*args, **kwargs):
        calls.append(kwargs.get("json"))
        if len(calls) == 1:
            return _Response(
                200, {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]}
            )
        return _Response(200, _chat('{"pass": false, "score": 0.2, "reason": "广告"}'))

    monkeypatch.setattr("app.core.screening.httpx.post", empty_then_valid)
    result = screen(_cfg(), "标题", "", "")
    assert result.status == "fail"
    assert result.score == 0.2
    assert [call["max_tokens"] for call in calls] == [300, 600]


def _chat_truncated(content):
    return {"choices": [{"message": {"content": content}, "finish_reason": "length"}]}


def test_screen_salvages_truncated_output(monkeypatch):
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(json)
        return _Response(
            200,
            _chat_truncated(
                '{"pass":false,"score":0.28,"reason":"内容主要是会议信息，缺少具体方法与数据。","s'
            ),
        )

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "标题", "作者", "正文")
    assert result.status == "fail"
    assert result.score == 0.28
    assert result.reason == "内容主要是会议信息，缺少具体方法与数据。"
    assert result.tags == []
    assert len(calls) == 1
    assert calls[0]["max_tokens"] == 300


def test_screen_retries_once_when_truncated_output_cannot_be_salvaged(monkeypatch):
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(json)
        if len(calls) == 1:
            return _Response(200, _chat_truncated('{"reason":"只有理由没有结论，输出在这里被截断'))
        return _Response(
            200,
            _chat('{"pass": true, "score": 0.9, "reason": "主题明确", "suggestedTags": ["医美"]}'),
        )

    monkeypatch.setattr("app.core.screening.httpx.post", fake_post)
    result = screen(_cfg(), "标题", "作者", "正文")
    assert result.status == "pass"
    assert result.score == 0.9
    assert result.tags == ["医美"]
    assert [call["max_tokens"] for call in calls] == [300, 600]


def test_screen_reports_truncation_after_retry(monkeypatch):
    monkeypatch.setattr(
        "app.core.screening.httpx.post",
        lambda *a, **k: _Response(200, _chat_truncated('{"reason":"一直截断')),
    )
    result = screen(_cfg(), "标题", "作者", "正文")
    assert result.status == "timeout"
    assert "截断" in result.reason
    assert "max_tokens=600" in result.reason


# ---------- 批次执行体 ----------


def _batch(db, **kwargs) -> CollectBatch:
    tool = db.scalar(select(Tool).where(Tool.platform == "douyin"))
    batch = CollectBatch(
        name="测试批次",
        platform="douyin",
        content_type="article",
        tool_id=tool.id,
        tool_name=tool.name,
        endpoint=CHANNELS["douyin"]["endpoint"],
        mode="api",
        status=kwargs.pop("status", "running"),
        total=kwargs.pop("total", 10),
        collected=0,
        conds=kwargs.pop("conds", {"keyword": "露营"}),
        owner="林墨",
        started_at=utcnow(),
        **kwargs,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return batch


def _page(*items, has_more=False, state=None):
    return PageResult(items=list(items), has_more=has_more, state=state or {"cursor": 0})


def test_run_batch_collects_filters_and_screens(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    calls = []

    def fake_fetch(base_url, api_key, endpoint, params):
        calls.append((base_url, api_key, endpoint, params))
        return {"code": 200, "data": {}}, None

    monkeypatch.setattr("app.core.worker.fetch_payload", fake_fetch)
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(
                title="高赞露营",
                url="https://www.douyin.com/video/1",
                author="阿屋",
                content="正文",
                likes=2000,
                views=90000,
                publish_at=utcnow(),
            ),
            CollectItem(title="低赞露营", url="https://www.douyin.com/video/2", likes=10),
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen",
        lambda cfg, title, author, content: ScreenResult(
            "pass", 0.9, "优质", ["露营"], {"model": cfg["name"], "prompt_version": "p-1"}
        ),
    )

    batch = _batch(db, conds={"keyword": "露营||徒步"}, filters={"likes": 1000})
    run_batch(batch.id)
    db.expire_all()

    items = db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()
    # 低赞被预设阈值过滤；第二个关键词采到同一条按去重跳过
    assert [item.title for item in items] == ["高赞露营"]
    assert items[0].url == "https://www.douyin.com/video/1"
    item = items[0]
    assert item.ai_status == "pass"
    assert float(item.ai_score) == 0.9
    assert item.ai_reason == "优质"
    assert item.ai_suggested_tags == ["露营"]
    assert item.ai_model_snap == {"model": "glint-gpt-4-ai", "prompt_version": "p-1"}
    assert item.ai_run_at is not None
    assert item.human_status == "pending"
    assert item.final_status == "queued"
    assert item.platform == "douyin"
    assert item.content_type == "article"

    record = db.get(CollectBatch, batch.id)
    assert record.status == "done"
    assert record.collected == 1
    assert record.error is None
    assert record.finished_at is not None
    assert record.duration is not None
    assert record.prompt_version == prompt_version(DEFAULT_PROMPT)
    assert record.ai_model == "glint-gpt-4-ai"

    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert job.status == "done"
    assert job.channel == "douyin"
    assert job.collected == 1
    assert job.finished_at is not None

    # 两个关键词各发一次请求，关键词参数各自独立
    assert [call[3]["keyword"] for call in calls] == ["露营", "徒步"]
    assert calls[0][1] == "tk-test"
    assert calls[0][2] == CHANNELS["douyin"]["endpoint"]
    assert calls[0][0].startswith("http")


def test_run_batch_stops_at_total(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            *[
                CollectItem(title=f"条目{index}", url=f"https://www.douyin.com/video/{index}")
                for index in range(1, 6)
            ],
            has_more=True,
            state={"cursor": 20},
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "理由", [], {})
    )

    batch = _batch(db, total=2)
    run_batch(batch.id)
    db.expire_all()
    assert db.get(CollectBatch, batch.id).collected == 2
    assert len(db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()) == 2


def test_run_batch_skips_duplicates(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="已审核过", url="https://www.douyin.com/video/1"),
            CollectItem(title="已在素材库", url="https://www.douyin.com/video/2"),
            CollectItem(title="新条目", url="https://www.douyin.com/video/3"),
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "理由", [], {})
    )

    other = _batch(db, status="done")
    db.add(
        ReviewItem(
            batch_id=other.id,
            platform="douyin",
            content_type="article",
            title="已审核过",
            url="https://www.douyin.com/video/1",
            url_hash=url_hash("douyin", "https://www.douyin.com/video/1"),
        )
    )
    db.add(
        Material(
            platform="douyin",
            content_type="article",
            cover=0,
            title="已在素材库",
            tags=[],
            url="https://www.douyin.com/video/2",
            batch="旧批次",
        )
    )
    db.commit()

    batch = _batch(db)
    run_batch(batch.id)
    db.expire_all()
    titles = [
        item.title
        for item in db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()
    ]
    assert titles == ["新条目"]
    assert db.get(CollectBatch, batch.id).collected == 1


def test_run_batch_keeps_item_when_material_is_other_channel(db, monkeypatch):
    """@doc REQ-026 R2：素材库只有其他渠道同链接时不判重，条目仍写入审核项。"""
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="跨渠道素材", url="https://www.douyin.com/video/8")
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "理由", [], {})
    )

    db.add(
        Material(
            platform="xhs",
            content_type="article",
            cover=0,
            title="跨渠道素材",
            tags=[],
            url="https://www.douyin.com/video/8",
        )
    )
    db.commit()

    batch = _batch(db)
    run_batch(batch.id)
    db.expire_all()
    titles = [
        item.title
        for item in db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()
    ]
    assert titles == ["跨渠道素材"]
    assert db.get(CollectBatch, batch.id).collected == 1


def test_run_batch_marks_failed_and_partial(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload",
        lambda *args: (None, "上游返回 400：令牌缺权限"),
    )
    monkeypatch.setattr(
        "app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "理由", [], {})
    )

    failed = _batch(db)
    run_batch(failed.id)
    db.expire_all()
    record = db.get(CollectBatch, failed.id)
    assert record.status == "failed"
    assert record.error == "上游返回 400：令牌缺权限"
    assert record.collected == 0
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == failed.id))
    assert job.status == "failed"
    assert job.error == "上游返回 400：令牌缺权限"

    # 第一页采到一条，第二页失败：采到部分标 partial_done
    responses = iter([({"code": 200, "data": {}}, None), (None, "上游限流（429）")])
    monkeypatch.setattr("app.core.worker.fetch_payload", lambda *args: next(responses))
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="采到的条目", url="https://www.douyin.com/video/9"),
            has_more=True,
            state={"cursor": 20},
        ),
    )
    partial = _batch(db)
    run_batch(partial.id)
    db.expire_all()
    record = db.get(CollectBatch, partial.id)
    assert record.status == "partial_done"
    assert record.collected == 1
    assert record.error == "上游限流（429）"


def test_run_batch_fails_without_api_key_and_unregistered_parser(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "")
    batch = _batch(db)
    run_batch(batch.id)
    db.expire_all()
    record = db.get(CollectBatch, batch.id)
    assert record.status == "failed"
    assert record.error == "未配置 TIKHUB_API_KEY"

    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: parse_page("unknown", payload, state),
    )
    unregistered = _batch(db)
    run_batch(unregistered.id)
    db.expire_all()
    record = db.get(CollectBatch, unregistered.id)
    assert record.status == "failed"
    assert record.error == "unknown 渠道的响应解析未登记"


def test_run_batch_marks_timeout_without_model(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="条目", url="https://www.douyin.com/video/7")
        ),
    )
    for record in db.scalars(select(Model)).all():
        record.enabled = False
    db.commit()

    batch = _batch(db)
    run_batch(batch.id)
    db.expire_all()
    item = db.scalar(select(ReviewItem).where(ReviewItem.batch_id == batch.id))
    assert item.ai_status == "timeout"
    assert item.ai_reason == "没有启用的初筛模型"
    assert item.ai_run_at is not None
    assert db.get(CollectBatch, batch.id).status == "done"


def test_run_batch_skips_non_running_batch(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload",
        lambda *args: (_ for _ in ()).throw(AssertionError("不应发起请求")),
    )
    batch = _batch(db, status="paused")
    run_batch(batch.id)
    db.expire_all()
    assert db.get(CollectBatch, batch.id).status == "paused"
    assert db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id)) is None


def test_run_batch_stops_when_paused_during_collection(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    batch = _batch(db)

    def fake_fetch(*args):
        with SessionLocal() as session:
            session.execute(
                update(CollectBatch).where(CollectBatch.id == batch.id).values(status="paused")
            )
            session.commit()
        return {"code": 200, "data": {}}, None

    monkeypatch.setattr("app.core.worker.fetch_payload", fake_fetch)
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="条目", url="https://www.douyin.com/video/5")
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen",
        lambda *args: (_ for _ in ()).throw(AssertionError("暂停后不应继续初筛")),
    )

    run_batch(batch.id)
    db.expire_all()
    record = db.get(CollectBatch, batch.id)
    assert record.status == "paused"
    assert record.finished_at is None
    assert db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all() == []


@pytest.mark.parametrize("platform,factory", [("xhs", _xhs_payload), ("wx", _wx_payload)])
def test_recovered_channel_batch_pages_and_deduplicates(db, monkeypatch, platform, factory):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "通过", [], {}))
    batch = _batch(db, total=10)
    tool = db.scalar(select(Tool).where(Tool.platform == platform))
    batch.platform, batch.tool_id, batch.tool_name = platform, tool.id, tool.name
    batch.endpoint = CHANNELS[platform]["endpoint"]
    db.commit()
    calls = []

    def fake_request(method, url, **kwargs):
        params = kwargs["params" if platform == "xhs" else "json"]
        calls.append(dict(params))
        assert f"{method} {url.removeprefix('https://api.tikhub.io')}" == CHANNELS[platform]["endpoint"]
        assert kwargs["headers"] == {"Authorization": "Bearer tk-test"}
        assert kwargs["timeout"] == 60.0
        payload = factory()
        index = len(calls)
        if platform == "xhs":
            assert params["page"] == index
            if index > 1:
                assert params["search_id"] == "search-test"
                assert params["search_session_id"] == "session-test"
            node = payload["data"]["data"]
            payload["data"].update(page=index, next_page=index + 1)
            if index == 1:
                node["items"] = [{"model_type": "onebox_dsl"}]
            if index == 3:
                payload["data"]["has_more"] = False
        else:
            assert params["cursor"] == (None if index == 1 else f"cursor-{index - 1}")
            assert params["offset"] == (index - 1) * 37
            assert params["business_type"] == "article" and params["raw"] is False
            payload["data"].update(cursor=f"cursor-{index}", offset=index * 37, continue_flag=int(index < 3))
            if index == 1:
                payload["data"]["items"] = [{"title": "非文章卡片"}]
        assert index <= 3
        return _Response(200, payload)

    monkeypatch.setattr(collector.httpx, "request", fake_request)
    run_batch(batch.id)
    db.expire_all()
    assert len(calls) == 3
    record = db.get(CollectBatch, batch.id)
    assert record.status == "done" and record.collected == 1 and record.error is None
    items = db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()
    assert len(items) == 1
    assert items[0].platform == platform and items[0].ai_status == "pass"
    assert items[0].final_status == "queued"
    assert items[0].stats_likes == (14387 if platform == "xhs" else 0)
    assert items[0].stats_views == (100000 if platform == "wx" else 0)


def test_empty_keyword_result_continues_to_next_keyword(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    calls = []

    def fake_fetch(base_url, api_key, endpoint, params):
        calls.append(params["keyword"])
        return {"data": {"data": [], "has_more": False}}, None

    monkeypatch.setattr("app.core.worker.fetch_payload", fake_fetch)
    batch = _batch(db, conds={"keyword": "空结果||下一个"})
    run_batch(batch.id)
    assert calls == ["空结果", "下一个"]


@pytest.mark.parametrize("more,expected", [(True, True), (1, True), ("1", True), (False, False), (0, False), ("0", False)])
def test_douyin_explicit_paging_flags_without_content(more, expected):
    page = parse_page("douyin", {"data": {"data": [{"type": 2}], "has_more": more, "cursor": "20"}}, {})
    assert page.items == []
    assert page.has_more is expected
    assert page.state["cursor"] == 20


@pytest.mark.parametrize("key,wrapped", [("data", True), ("aweme_list", False), ("aweme_list", True)])
def test_douyin_supported_video_shapes(key, wrapped):
    info = {"aweme_id": "123", "desc": "视频", "statistics": {"digg_count": 42}}
    row = {"aweme_info": info} if wrapped else info
    page = parse_page("douyin", {"data": {key: [row], "has_more": "0"}}, {})
    assert page.items[0].url == "https://www.douyin.com/video/123"
    assert page.items[0].likes == 42
    assert page.has_more is False


@pytest.mark.parametrize("data", [
    {}, {"data": {}}, {"data": None}, {"data": "invalid"},
    {"data": []}, {"data": [], "has_more": "false"},
    {"data": [], "has_more": 2}, {"data": [], "has_more": True},
    {"data": [], "has_more": True, "cursor": "bad"},
    {"data": [], "has_more": True, "cursor": -1},
    {"data": [], "has_more": True, "cursor": True},
    {"data": [None], "has_more": False},
    {"data": [{}], "has_more": False},
    {"data": [{"aweme_info": "bad"}], "has_more": False},
    {"data": [{"aweme_info": {}}], "has_more": False},
    {"aweme_list": [{"aweme_id": "<bad>"}], "has_more": False},
    {"data": [], "has_more": False, "status_code": 4},
])
def test_douyin_malformed_content_is_not_empty_success(data):
    with pytest.raises(ValueError):
        parse_page("douyin", {"data": data}, {})


def _diagnostic_batch(db, monkeypatch, fetch, **kwargs):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr("app.core.worker.fetch_payload", fetch)
    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("fail", 0.1, "测试不通过", [], {}))
    batch = _batch(db, **kwargs)
    run_batch(batch.id)
    db.expire_all()
    return db.get(CollectBatch, batch.id), db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))


def _dy_page(ids=(), more=False, cursor=0):
    return {"data": {"aweme_list": [{"aweme_id": str(i), "statistics": {"digg_count": 50}} for i in ids],
                     "has_more": more, "cursor": cursor}}, None


def test_douyin_noncontent_page_continues_and_records_counts(db, monkeypatch):
    calls = []

    def fetch(base, key, endpoint, params):
        calls.append(params)
        if len(calls) == 1:
            return {"data": {"data": [{"type": 2}], "has_more": "1", "cursor": 20,
                             "log_pb": {"impr_id": "session-1"}, "backtrace": "trace"}}, None
        return _dy_page(["101", "101", "102"], "0")

    batch, job = _diagnostic_batch(db, monkeypatch, fetch)
    assert len(calls) == 2
    assert calls[1]["cursor"] == 20 and calls[1]["search_id"] == "session-1"
    assert calls[1]["backtrace"] == "trace"
    assert batch.status == job.status == "done"
    assert batch.collected == job.collected == 2
    assert job.total == 3
    assert job.diagnostics["stopReason"] == "upstream_exhausted"
    assert job.diagnostics["targetReached"] is False
    assert job.diagnostics["counts"] == {"requestedPages": 2, "parsed": 3, "processed": 3,
                                         "filtered": 0, "deduplicated": 1, "inserted": 2}
    assert all(item.ai_status == "fail" for item in db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)))


@pytest.mark.parametrize("cursors,expected_calls", [([0], 1), ([20, 20], 2), ([20, 40, 20], 3), ([20, 10], 2)])
def test_cursor_stalled_and_cycles_stop_before_repeated_request(db, monkeypatch, cursors, expected_calls):
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        return _dy_page(["1"], True, cursors[len(calls) - 1])

    batch, job = _diagnostic_batch(db, monkeypatch, fetch)
    assert len(calls) == expected_calls
    assert batch.status == job.status == "partial_done"
    assert job.diagnostics["stopReason"] == "cursor_stalled"
    assert job.diagnostics["counts"]["deduplicated"] == expected_calls - 1
    assert job.diagnostics["targetReached"] is False


@pytest.mark.parametrize("with_item,status", [(True, "partial_done"), (False, "failed")])
def test_page_budget_is_bounded_and_not_success(db, monkeypatch, with_item, status):
    monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", 2)
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        return _dy_page(["1"] if with_item else [], True, len(calls) * 20)

    batch, job = _diagnostic_batch(db, monkeypatch, fetch)
    assert len(calls) == 2
    assert batch.status == job.status == status
    assert job.diagnostics["stopReason"] == "page_cap"
    assert job.diagnostics["pageLimit"] == 2
    assert "预算" in batch.error


def test_default_page_budget_is_twenty(db, monkeypatch):
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        return _dy_page([], True, len(calls) * 20)

    batch, job = _diagnostic_batch(db, monkeypatch, fetch)
    assert len(calls) == job.diagnostics["pageLimit"] == 20
    assert batch.status == "failed"


@pytest.mark.parametrize("limit,reason,count", [(2, "target_reached", 2), (10, "upstream_exhausted", 3)])
def test_stop_reason_prioritizes_target_and_distinguishes_parsed_processed(db, monkeypatch, limit, reason, count):
    batch, job = _diagnostic_batch(db, monkeypatch, lambda *args: _dy_page([1, 2, 3]), total=limit)
    assert batch.status == "done"
    assert job.diagnostics["stopReason"] == reason
    assert job.diagnostics["counts"]["parsed"] == 3
    assert job.diagnostics["counts"]["processed"] == job.total == count
    assert job.diagnostics["targetReached"] is (limit == 2)


def test_xhs_engagement_refills_after_filter_and_duplicate(db, monkeypatch):
    monkeypatch.setattr(settings, 'TIKHUB_API_KEY', 'test')
    monkeypatch.setattr('app.core.worker.screen', lambda *args: ScreenResult('pass', 0.8, '通过', [], {}))
    batch = _batch(db, total=2, filters={'likes': 10, 'comments': 5, 'shares': 2})
    tool = db.scalar(select(Tool).where(Tool.platform == 'xhs', Tool.kind == 'api'))
    batch.platform, batch.tool_id, batch.endpoint = 'xhs', tool.id, CHANNELS['xhs']['endpoint']
    db.commit()

    def fetch(*args):
        page = args[-1]['page']
        payload = _xhs_payload()
        data = payload['data']
        data.update(page=page, next_page=page + 1, has_more=True)
        note = data['data']['items'][0]['note']
        rows = [(1, 9, 5, 2), (2, 10, 4, 2), (3, 10, 5, 1), (4, 10, 5, 2)] if page == 1 else [(4, 10, 5, 2), (5, 10, 5, 2)]
        data['data']['items'] = [{'model_type': 'note', 'note': dict(note, id=str(i), liked_count=l,
                                  comments_count=c, shared_count=s)} for i, l, c, s in rows]
        return payload, ''

    monkeypatch.setattr('app.core.worker.fetch_payload', fetch)
    run_batch(batch.id)
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert job.diagnostics['counts'] == dict(requestedPages=2, parsed=6, processed=6, filtered=3,
                                             deduplicated=1, inserted=2)
    assert job.diagnostics['stopReason'] == 'target_reached'


def test_filter_and_dedup_counters_across_keywords(db, monkeypatch):
    calls = []

    def fetch(*args):
        calls.append(args[-1]["keyword"])
        payload, error = _dy_page([1, 2, 1])
        payload["data"]["aweme_list"][1]["statistics"]["digg_count"] = 1
        return payload, error

    batch, job = _diagnostic_batch(db, monkeypatch, fetch, conds={"keyword": "甲||乙"}, filters={"likes": 10})
    assert calls == ["甲", "乙"]
    assert job.total == 6
    assert job.diagnostics["counts"] == {"requestedPages": 2, "parsed": 6, "processed": 6,
                                         "filtered": 2, "deduplicated": 3, "inserted": 1}
    assert [k["stopReason"] for k in job.diagnostics["keywords"]] == ["upstream_exhausted"] * 2


@pytest.mark.parametrize("reach_target", [False, True])
def test_keyword_exhaustion_does_not_hide_other_keyword_truncation(db, monkeypatch, reach_target):
    monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", 1)
    calls = []

    def fetch(*args):
        keyword = args[-1]["keyword"]
        calls.append(keyword)
        return _dy_page([1] if keyword == "截断" else [2], keyword == "截断", 20)

    batch, job = _diagnostic_batch(db, monkeypatch, fetch, conds={"keyword": "截断||耗尽||未执行"}, total=2 if reach_target else 10)
    assert job.diagnostics["stopReason"] == ("target_reached" if reach_target else "page_cap")
    assert batch.status == ("done" if reach_target else "partial_done")
    assert job.diagnostics["keywords"][0]["stopReason"] == "page_cap"
    if reach_target:
        assert calls == ["截断", "耗尽"]
        assert job.diagnostics["keywords"][2]["stopReason"] is None
        assert job.diagnostics["keywords"][2]["counts"]["requestedPages"] == 0


@pytest.mark.parametrize("response,reason", [((None, "上游限流（429）"), "upstream_error"), (({"data": {}}, None), "parse_error")])
def test_failure_reasons_and_request_counts(db, monkeypatch, response, reason):
    batch, job = _diagnostic_batch(db, monkeypatch, lambda *args: response, conds={"keyword": "失败||未执行"})
    assert batch.status == "failed"
    assert job.diagnostics["stopReason"] == reason
    assert job.diagnostics["counts"]["requestedPages"] == 1
    assert job.diagnostics["counts"]["parsed"] == 0
    assert job.diagnostics["keywords"][1]["stopReason"] is None


def test_pause_resume_keeps_counters_and_remaining_budget(db, monkeypatch):
    monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", 2)
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    batch = _batch(db)
    calls = []

    def fetch(*args):
        calls.append(args[-1]["cursor"])
        if len(calls) == 1:
            with SessionLocal() as session:
                session.execute(update(CollectBatch).where(CollectBatch.id == batch.id).values(status="paused"))
                session.commit()
        return _dy_page([1], True, 20)

    monkeypatch.setattr("app.core.worker.fetch_payload", fetch)
    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "通过", [], {}))
    run_batch(batch.id)
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert batch.status == job.status == "paused"
    assert batch.finished_at is job.finished_at is None
    assert job.diagnostics["stopReason"] == "paused"
    assert job.diagnostics["keywords"][0]["stopReason"] == "paused"
    assert job.diagnostics["counts"]["requestedPages"] == 1
    batch.status = "running"
    db.commit()
    run_batch(batch.id)
    db.expire_all()
    assert calls == [0, 0]
    assert batch.status == job.status == "partial_done"
    assert job.diagnostics["stopReason"] == "page_cap"
    assert job.diagnostics["counts"] == {"requestedPages": 2, "parsed": 2, "processed": 1,
                                         "filtered": 0, "deduplicated": 0, "inserted": 1}


def test_pause_during_screening_does_not_finalize_or_refetch(db, monkeypatch):
    batch = _batch(db)
    calls = []

    def fetch(*args):
        calls.append(args[-1])
        return _dy_page([1, 2])

    def screen_and_pause(*args):
        with SessionLocal() as session:
            session.execute(update(CollectBatch).where(CollectBatch.id == batch.id).values(status="paused"))
            session.commit()
        return ScreenResult("pass", 0.8, "通过", [], {})

    monkeypatch.setattr("app.core.worker.fetch_payload", fetch)
    monkeypatch.setattr("app.core.worker.screen", screen_and_pause)
    run_batch(batch.id)
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert batch.status == job.status == "paused"
    assert batch.finished_at is job.finished_at is None
    assert job.diagnostics["stopReason"] == "paused"
    assert job.diagnostics["keywords"][0]["stopReason"] == "upstream_exhausted"
    batch.status = "running"
    db.commit()
    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "通过", [], {}))
    run_batch(batch.id)
    db.expire_all()
    assert len(calls) == 1
    assert batch.status == job.status == "done"
    assert job.diagnostics["stopReason"] == "upstream_exhausted"


@pytest.mark.parametrize("value,valid", [(0, False), (101, False), (-1, False), (1, True), (100, True)])
def test_page_budget_setting_is_bounded(value, valid):
    from pydantic import ValidationError
    from app.core.config import Settings

    if valid:
        assert Settings(_env_file=None, COLLECT_MAX_PAGES=value).COLLECT_MAX_PAGES == value
    else:
        with pytest.raises(ValidationError):
            Settings(_env_file=None, COLLECT_MAX_PAGES=value)


def test_custom_xhs_batch_refills_until_target(db, monkeypatch):
    from app.core import xhs_custom

    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "通过", [], {}))
    tool = db.scalar(select(Tool).where(Tool.kind == "xhs_custom"))
    batch = _batch(db, total=1, filters={"likes": 10, "comments": 5, "shares": 2})
    batch.platform, batch.tool_id, batch.tool_name = "xhs", tool.id, tool.name
    batch.endpoint = "GET /api/search/notes"
    db.commit()
    pages = []

    def note(note_id, liked, shares, token=None):
        clean = f"https://www.xiaohongshu.com/explore/{note_id}"
        return CollectItem(
            title=note_id,
            url=clean,
            original_url=f"{clean}?xsec_token={token or 'tok-' + note_id}",
            likes=liked,
            comments=5,
            shares=shares,
        )

    def fake_search(base_url, conds, state, thresholds, account_id):
        pages.append(dict(state))
        page = state.get("page", 1)
        if page == 1:
            return PageResult(items=[note("a", 9, 2), note("b", 10, 1)], has_more=True,
                              state={"keyword": "露营", "page": 2, "search_id": "sid"})
        return PageResult(items=[note("b", 10, 1), note("c", 10, 2), note("c", 10, 2, "tok-c2"),
                                 note("d", 10, 2)],
                          has_more=True, state={"keyword": "露营", "page": 3, "search_id": "sid"})

    monkeypatch.setattr(xhs_custom, "search_page", fake_search)
    run_batch(batch.id)
    db.expire_all()
    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert [page.get("page", 1) for page in pages] == [1, 2]
    assert job.diagnostics["counts"] == {"requestedPages": 2, "parsed": 6, "processed": 4,
                                         "filtered": 3, "deduplicated": 0, "inserted": 1}
    assert job.diagnostics["stopReason"] == "target_reached"
    urls = db.scalars(select(ReviewItem.url).where(ReviewItem.batch_id == batch.id)).all()
    assert urls == ["https://www.xiaohongshu.com/explore/c?xsec_token=tok-c"]


def test_custom_xhs_refreshes_token_url_when_recollected(db, monkeypatch):
    from app.core import xhs_custom
    from app.core.collector import url_hash

    monkeypatch.setattr("app.core.worker.screen", lambda *args: ScreenResult("pass", 0.8, "通过", [], {}))
    tool = db.scalar(select(Tool).where(Tool.kind == "xhs_custom"))
    old_batch = _batch(db, total=1, filters={})
    batch = _batch(db, total=1, filters={})
    batch.platform, batch.tool_id, batch.tool_name = "xhs", tool.id, tool.name
    db.commit()
    clean = "https://www.xiaohongshu.com/explore/abc"
    old = f"{clean}?xsec_token=tok-old"
    db.add(ReviewItem(batch_id=old_batch.id, platform="xhs", content_type="article",
                      title="老笔记", url=old, url_hash=url_hash("xhs", clean)))
    db.add(Material(platform="xhs", content_type="article", title="老笔记", url=old))
    db.commit()

    def fake_search(base_url, conds, state, thresholds, account_id):
        item = CollectItem(title="老笔记", url=clean, original_url=f"{clean}?xsec_token=tok-new")
        return PageResult(items=[item], has_more=False, state={"keyword": "露营", "page": 2})

    monkeypatch.setattr(xhs_custom, "search_page", fake_search)
    run_batch(batch.id)
    db.expire_all()
    rows = db.scalars(select(ReviewItem).where(ReviewItem.url_hash == url_hash("xhs", clean))).all()
    assert len(rows) == 1
    assert rows[0].url == f"{clean}?xsec_token=tok-new"
    assert db.scalar(select(Material.url).where(Material.url == f"{clean}?xsec_token=tok-new")) \
        == f"{clean}?xsec_token=tok-new"


def test_run_batch_keeps_only_rule_matched_items(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    calls = []

    def fake_fetch(base_url, api_key, endpoint, params):
        calls.append(params)
        return {"code": 200, "data": {}}, None

    monkeypatch.setattr("app.core.worker.fetch_payload", fake_fetch)
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="骑行", url="https://www.douyin.com/video/1", content="户外"),
            CollectItem(title="露营装备", url="https://www.douyin.com/video/2", content="香港 变美 分享"),
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen",
        lambda cfg, title, author, content: ScreenResult(
            "pass", 0.9, "优质", [], {"model": cfg["name"], "prompt_version": "p-1"}
        ),
    )

    batch = _batch(
        db,
        total=1,
        conds={"keyword": "露营", "rules": [{"name": "核心", "terms": ["retens", "香港变美"]}]},
    )
    run_batch(batch.id)
    db.expire_all()

    items = db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch.id)).all()
    assert [item.title for item in items] == ["露营装备"]
    # @doc REQ-032 R8：规则不是上游入参，不新增请求
    assert "rules" not in calls[0]

    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    counts = job.diagnostics["counts"]
    assert counts["processed"] == 2
    assert counts["ruleMissed"] == 1
    assert counts["inserted"] == 1
    assert counts["filtered"] == 0


def test_run_batch_without_rules_has_no_rule_counter(db, monkeypatch):
    monkeypatch.setattr(settings, "TIKHUB_API_KEY", "tk-test")
    monkeypatch.setattr(
        "app.core.worker.fetch_payload", lambda *args: ({"code": 200, "data": {}}, None)
    )
    monkeypatch.setattr(
        "app.core.worker.parse_page",
        lambda platform, payload, state: _page(
            CollectItem(title="高赞露营", url="https://www.douyin.com/video/1", content="正文")
        ),
    )
    monkeypatch.setattr(
        "app.core.worker.screen",
        lambda cfg, title, author, content: ScreenResult(
            "pass", 0.9, "优质", [], {"model": cfg["name"], "prompt_version": "p-1"}
        ),
    )

    batch = _batch(db, total=1)
    run_batch(batch.id)
    db.expire_all()

    job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch.id))
    assert "ruleMissed" not in job.diagnostics["counts"]
    assert job.diagnostics["counts"]["inserted"] == 1