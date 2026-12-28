"""测试专用夹具数据：把原 app/seeds 的 materials、models、api_keys、tags 原样搬过来。

生产初始化只跑 users、platforms、tools；这些 mock 行只供测试使用，不进生产库。
REQ-002 后生产初始化只保留一个超级管理员，权限类用例需要的其余成员也放在这里。
"""

import os
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.core.security import api_key_prefix, encrypt_secret, hash_api_key, hash_password
from app.models.api_key import ApiKey
from app.models.material import Material
from app.models.model import Model
from app.models.tag import Tag
from app.models.user import User

ACTIVE_KEY = "glint_live_8f2a7c91"
REVOKED_KEY = "glint_live_deadbeef"
DEFAULT_PASSWORD = os.environ["SEED_ADMIN_PASSWORD"]  # 由 conftest 顶部运行时随机生成

# name, email, role, 距今多久登录过 —— 非超管成员只进测试库
USERS = [
    ("陈屿", "chen.yu@glint.studio", "operator", timedelta(hours=2)),
    ("苏晚", "su.wan@glint.studio", "editor", timedelta(days=1)),
    ("顾青", "gu.qing@glint.studio", "viewer", timedelta(hours=3)),
]

# platform, type, cover, title, author, tags, content, url, note, batch,
# likes, comments, shares, collectedAt, starred
MATERIALS = [
    (
        "xhs",
        "article",
        0,
        "把春天装进玻璃瓶｜植物标本手作全过程",
        "苔藓与光",
        ["手作", "春日企划", "视觉灵感"],
        "第一层铺干燥剂，第二层按叶脉走向摆放，最后封上软木塞。整个过程安静得像在给季节做一次存档，光透过玻璃瓶的时候，连影子都是绿色的。",
        "https://www.xiaohongshu.com/explore/spring-herbarium",
        "封面留白节奏很好，可以借来做春季专题的头图版式；标题里的「装进」很有画面感。",
        "b1",
        12800,
        342,
        1204,
        "2026-12-09 09:58",
        True,
    ),
    (
        "douyin",
        "comment",
        4,
        "刷到这条的时候正好在地铁上，突然就想辞职去看海。",
        "夜航船_",
        ["情绪文案", "用户洞察"],
        "评论原文：刷到这条的时候正好在地铁上，突然就想辞职去看海。结果下一站到站还是老老实实去上班了，成年人的浪漫大概只有三分钟。",
        "https://www.douyin.com/video/7319xxxxx",
        "高赞评论的情绪浓度很高，「三分钟浪漫」这个说法可以直接做一组海报文案。",
        "b4",
        46200,
        1180,
        8900,
        "2026-12-09 09:41",
        False,
    ),
    (
        "bili",
        "article",
        1,
        "一支视频讲透赛博朋克的视觉语法",
        "胶片放映厅",
        ["视觉灵感", "影像分析", "长文"],
        "霓虹不是为了好看，而是为了制造「信息过载」的压迫感。高饱和的广告牌、永远在下雨的街道、以及被资本包裹的身体，构成了赛博朋克最核心的三件套。",
        "https://www.bilibili.com/video/BV1xx411c7xx",
        "第三分钟转场用了三种景别的硬切，值得逐帧拆解。",
        "b5",
        96200,
        4200,
        23100,
        "2026-12-09 08:12",
        True,
    ),
    (
        "weibo",
        "article",
        2,
        "国产设计品牌的十年：从代工到自研",
        "设计手记",
        ["品牌观察", "长文", "选题参考"],
        "十年前我们讨论的是「像不像」，现在讨论的是「值不值」。这句话背后，是供应链、审美与消费者三方同时发生的位移。",
        "https://weibo.com/ttarticle/p/show?id=2309xxxx",
        "文章结构清晰：现象—拆解—案例—判断，适合拿来套写品牌观察类选题。",
        "b2",
        3400,
        268,
        1120,
        "2026-12-08 22:36",
        False,
    ),
    (
        "zhihu",
        "comment",
        3,
        "不是广告变难看了，是广告不再需要好看了。",
        "路过的策划",
        ["观点", "用户洞察"],
        "评论原文：不是广告变难看了，是广告不再需要好看了。当投放可以精准到人，创意就只是填充物。这句话有点悲观，但我暂时找不到反驳的理由。",
        "https://www.zhihu.com/question/xxxx/answer/xxxx",
        "一句就能撑起一篇评论选题的观点句。",
        "b2",
        28600,
        964,
        3400,
        "2026-12-08 21:05",
        True,
    ),
    (
        "wx",
        "article",
        6,
        "一个人的编辑部：独立杂志的生存样本",
        "纸面 Zine",
        ["独立出版", "长文", "访谈"],
        "没有办公室，没有固定截稿日，选题会就是和自己开一次会。她说，独立杂志最难的不是做出来，而是每次都想清楚为什么要做。",
        "https://mp.weixin.qq.com/s/xxxx",
        "访谈的提问方式很克制，几乎不抢受访者的话，可以学这个节奏。",
        "b3",
        2100,
        86,
        640,
        "2026-12-08 16:48",
        False,
    ),
    (
        "xhs",
        "comment",
        0,
        "求链接！这个配色也太温柔了吧，是奶油杏吗？",
        "小满不加糖",
        ["用户语言", "配色"],
        "评论原文：求链接！这个配色也太温柔了吧，是奶油杏吗？还是燕麦色？我家里正好有一面白墙想刷。",
        "https://www.xiaohongshu.com/explore/spring-herbarium",
        "用户自己会造词，比如「奶油杏」。评论区是配色词库的富矿。",
        "b1",
        1240,
        34,
        88,
        "2026-12-09 09:52",
        False,
    ),
    (
        "bili",
        "comment",
        1,
        "UP 的镜头语言真的绝，第三分钟那个转场我反复看了五遍。",
        "半格胶片",
        ["影像分析", "用户语言"],
        "评论原文：UP 的镜头语言真的绝，第三分钟那个转场我反复看了五遍。从特写直接拉到全景，情绪是断的，但正因为断了才有点恍惚。",
        "https://www.bilibili.com/video/BV1xx411c7xx",
        "用户能准确描述「情绪断掉」的观感，这类评论可用于内容复盘。",
        "b5",
        5800,
        96,
        420,
        "2026-12-09 08:20",
        False,
    ),
    (
        "douyin",
        "article",
        2,
        "月薪三千也能有的生活质感",
        "阿屋的日常",
        ["生活方式", "选题参考"],
        "不是买更多，而是把已经有的东西放对位置。一盏灯、一块桌布、一个固定的吃饭时间，质感是秩序感的外化。",
        "https://www.douyin.com/video/7308xxxxx",
        "「质感是秩序感的外化」这句可以做封面文案。",
        "b4",
        88200,
        3120,
        15600,
        "2026-12-08 20:14",
        False,
    ),
    (
        "zhihu",
        "article",
        3,
        "极简主义是不是一种新的消费陷阱？",
        "物与秩序",
        ["观点", "选题参考", "长文"],
        "当你需要购买一整套「极简风格」的家居来证明自己极简时，极简就已经变成了另一种消费主义。真正的克制，往往是不需要被展示的。",
        "https://www.zhihu.com/question/xxxx/answer/yyyy",
        "反常识切入，适合做一期「消费观察」的引子。",
        "b2",
        21400,
        1860,
        4200,
        "2026-12-08 18:33",
        False,
    ),
]

# name, vendor, kind, baseUrl, key, modelName, status, success, calls,
# 距今多久运行过（None 表示原型 lastRun 为「—」）, purpose, systemPrompt, params
MODELS = [
    (
        "glint-gpt-4-ai",
        "OpenAI",
        "ai-screen",
        "https://api.openai.com/v1/chat/completions",
        "sk-proj••••••••••a1f3",
        "gpt-4o-mini",
        "ok",
        99,
        "12.8k",
        timedelta(minutes=2),
        "AI 初筛：判断是否与任务相关、信息密度是否达标",
        "你是内容初筛助手。根据任务关键词判断内容是否相关、信息密度如何、"
        "是否存在敏感风险。输出 JSON：{pass, score, reason, suggestedTags}。",
        {"temperature": 0.3, "maxTokens": 320},
    ),
    (
        "glint-claude-review",
        "Anthropic",
        "human-assist",
        "https://api.anthropic.com/v1/messages",
        "sk-ant••••••••••f7b8",
        "claude-3-5-sonnet",
        "ok",
        98,
        "6.2k",
        timedelta(minutes=12),
        "人工复筛辅助：自动生成标签建议与备注草稿",
        "你是内容编辑助手。根据一条素材的标题、正文、互动数据，"
        "建议 3-5 个标签，以及一句 40 字以内的编辑备注。",
        {"temperature": 0.7, "maxTokens": 200},
    ),
    (
        "glint-qwen-local",
        "阿里 · 本地部署",
        "ai-screen",
        "http://127.0.0.1:11434/api/chat",
        "—",
        "qwen2.5:7b",
        "offline",
        0,
        "—",
        None,
        "本地兜底模型，内网环境可用",
        "你是内容初筛助手……",
        {"temperature": 0.3},
    ),
]

# name, 明文 key, owner, status, rate_limit, scope, requests, errors, quota_total, quota_used, created_at, last_used
KEYS = [
    (
        "产品团队 · 周野的 BI 报表",
        ACTIVE_KEY,
        "周野",
        "active",
        60,
        ["materials.read", "materials.count"],
        3412,
        7,
        18000,
        6240,
        datetime(2026, 11, 18),
        datetime(2026, 12, 9, 10, 32),
    ),
    (
        "废弃 · 旧 BI 仪表盘",
        REVOKED_KEY,
        "林墨",
        "revoked",
        30,
        ["materials.read"],
        21480,
        412,
        0,
        21480,
        datetime(2026, 9, 10),
        datetime(2026, 10, 28, 17, 14),
    ),
]

TAGS = [
    "医美",
    "真实体验",
    "种草",
    "护肤",
    "成分党",
    "避雷",
    "测评",
    "穿搭",
    "探店",
    "旅行",
    "效率",
    "AI 工具",
    "职场",
    "学习",
    "健身",
    "家居",
    "美食",
    "摄影",
]


def _run_materials(db: Session) -> None:
    if db.scalar(select(func.count(Material.id))) > 0:
        return
    for (
        platform,
        content_type,
        cover,
        title,
        author,
        tags,
        content,
        url,
        note,
        batch,
        likes,
        comments,
        shares,
        collected_at,
        starred,
    ) in MATERIALS:
        db.add(
            Material(
                platform=platform,
                content_type=content_type,
                cover=cover,
                title=title,
                author=author,
                tags=list(tags),
                content=content,
                url=url,
                note=note,
                batch=batch,
                stats_likes=likes,
                stats_comments=comments,
                stats_shares=shares,
                collected_at=datetime.strptime(collected_at, "%Y-%m-%d %H:%M"),
                starred=starred,
            )
        )
    db.flush()


def _run_models(db: Session) -> None:
    now = utcnow()
    for index, (
        name,
        vendor,
        kind,
        base_url,
        api_key,
        model_name,
        status,
        success,
        calls,
        ago,
        purpose,
        system_prompt,
        params,
    ) in enumerate(MODELS):
        if db.scalar(select(Model).where(Model.name == name)) is not None:
            continue
        db.add(
            Model(
                name=name,
                vendor=vendor,
                kind=kind,
                base_url=base_url,
                # @doc REQ-005：与线上一致，夹具密钥也加密落库
                api_key=encrypt_secret(api_key),
                model_name=model_name,
                status=status,
                success=success,
                calls=calls,
                last_run=None if ago is None else now - ago,
                # @doc REQ-001：只有第一个模型启用，它就是采集审核阶段 AI 初筛所用模型
                enabled=index == 0,
                purpose=purpose,
                system_prompt=system_prompt,
                params=dict(params),
            )
        )
    db.flush()


def _run_api_keys(db: Session) -> None:
    for (
        name,
        plain_key,
        owner,
        status,
        rate_limit,
        scope,
        requests,
        errors,
        quota_total,
        quota_used,
        created_at,
        last_used,
    ) in KEYS:
        key_hash = hash_api_key(plain_key)
        if db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash)) is None:
            db.add(
                ApiKey(
                    name=name,
                    key_prefix=api_key_prefix(plain_key),
                    key_hash=key_hash,
                    owner=owner,
                    status=status,
                    rate_limit=rate_limit,
                    scope=list(scope),
                    requests=requests,
                    errors=errors,
                    quota_total=quota_total,
                    quota_used=quota_used,
                    created_at=created_at,
                    last_used=last_used,
                )
            )
    db.flush()


def _run_tags(db: Session) -> None:
    for name in TAGS:
        if db.get(Tag, name) is None:
            db.add(Tag(name=name))
    db.flush()


def _run_users(db: Session) -> None:
    now = utcnow()
    for name, email, role, ago in USERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(
                User(
                    name=name,
                    email=email,
                    password_hash=hash_password(DEFAULT_PASSWORD),
                    role=role,
                    status="active",
                    last_login=now - ago,
                )
            )
    db.flush()


def seed_demo_data(db: Session) -> None:
    """幂等写入测试夹具数据，并统一提交。"""
    _run_users(db)
    _run_materials(db)
    _run_models(db)
    _run_api_keys(db)
    _run_tags(db)
    db.commit()
