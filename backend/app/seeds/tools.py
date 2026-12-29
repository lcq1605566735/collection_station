"""采集工具初始化（幂等）。

百度与谷歌不建工具，只保留渠道入口。
@doc REQ-008 R1/R2/R3：工具管理只接关键词列表查询接口，今日头条无内容搜索端点、不建工具；
每条工具绑定渠道与采集内容类型，接口地址取自内置目录，不在工具里另存。
端点事实一律取自 doc/tech/tikhub.md，不凭记忆补充。
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.search_catalog import CHANNELS
from app.models.tool import Tool

TIKHUB_BASE_URL = "https://api.tikhub.io"
TIKHUB_KEY_ENV = "TIKHUB_API_KEY"
TIKHUB_AUTH = "HTTPBearer：请求头 Authorization: Bearer {TIKHUB_API_KEY}"
# @doc tikhub.md 计费与限流：默认 10 RPS 且按端点分别计，工具页限流单位是次/分钟
TIKHUB_LIMIT = 600
# 并发是本地客户端设置，tikhub.md 无依据，取原型新增工具的默认值
TIKHUB_CONCURRENCY = 2
# @doc REQ-008 R3：关键词列表查询接口返回的都是文章类内容
DEFAULT_CONTENT_TYPE = "article"

CHANNEL_TOOLS = [
    {
        "platform": "douyin",
        "name": "抖音 TikHub API",
        "note": "搜索全部为 POST + JSON body；另有综合搜索 V3、用户搜索。",
    },
    {
        "platform": "xhs",
        "name": "小红书 TikHub API",
        "note": "视频笔记详情用 get_video_note_detail；传错或不存在的 ID 仍会计费。",
    },
    {
        "platform": "bili",
        "name": "B 站 TikHub API",
        "note": "web 综合搜索的 keyword、order、page、page_size 四项全部必填。",
    },
    {
        "platform": "weibo",
        "name": "微博 TikHub API",
        "note": "另有实时搜索、视频搜索、App 综合搜索、用户内搜索。",
    },
    {
        "platform": "wx",
        "name": "公众号 TikHub API",
        "note": (
            "公众号分组内无关键词搜索端点，内容搜索走搜一搜；"
            "内容垂类由采集向导的 contentType 条件传入，"
            "全部 POST + JSON body，0.01 美元/次，客户端超时建议 30 秒。"
        ),
    },
    {
        "platform": "zhihu",
        "name": "知乎 TikHub API",
        "note": "搜索的 offset、limit 为 string 类型；问题、专栏、想法各有独立详情端点。",
    },
]


def _tikhub_config(platform: str) -> dict:
    return {
        "baseUrl": TIKHUB_BASE_URL,
        "key": f"env:{TIKHUB_KEY_ENV}",
        "keyEnv": TIKHUB_KEY_ENV,
        "auth": TIKHUB_AUTH,
        "endpoints": {"search": CHANNELS[platform]["endpoint"]},
        "limit": TIKHUB_LIMIT,
        "concurrency": TIKHUB_CONCURRENCY,
        "proxy": False,
    }


def run(db: Session) -> None:
    for item in CHANNEL_TOOLS:
        existing = db.scalar(select(Tool).where(Tool.name == item["name"]))
        if existing is not None:
            # @doc REQ-008：存量工具补齐采集内容类型，不覆盖工具管理里改过的取值
            if existing.content_type is None:
                existing.content_type = DEFAULT_CONTENT_TYPE
            continue
        db.add(
            Tool(
                name=item["name"],
                vendor="TikHub",
                kind="api",
                platform=item["platform"],
                content_type=DEFAULT_CONTENT_TYPE,
                status="ok",
                success=0,
                calls="0",
                enabled=True,
                note=item["note"],
                config=_tikhub_config(item["platform"]),
            )
        )
    if db.scalar(select(Tool.id).where(Tool.kind == 'xhs_custom')) is None:
        db.add(Tool(name='小红书笔记采集（自定义）', vendor='自定义', kind='xhs_custom',
                    platform='xhs', content_type=DEFAULT_CONTENT_TYPE, status='warn',
                    note='第三方小红书网关搜索接口，凭据取环境变量 XHS_API_KEY', config={}))
    db.flush()
