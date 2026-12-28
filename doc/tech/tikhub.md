# TikHub 端点调研（7 渠道）

最后更新：2026-12-16

用途：为渠道工具与采集适配提供 TikHub 端点事实依据；初始调研不含采集开发，REQ-014 补充小红书与公众号的实测响应和已实现解析约定。

REQ-015 已移除西瓜视频：本页不再提供其端点、参数或待接入说明。历史请求与验收证据保留在 REQ-012、REQ-014，不代表当前支持范围。当前调研覆盖 7 渠道，其中 6 渠道有关键词搜索目录，今日头条无内容搜索端点。

## 渠道端点汇总

| 渠道 | TikHub 分组 | 基础路径前缀 | 搜索端点 | 详情端点 | 评论端点 | 备注 |
|------|-------------|--------------|----------|----------|----------|------|
| 抖音 | Douyin-Search-API、Douyin-Web-API、Douyin-App-V3-API | `/api/v1/douyin/search/`、`/api/v1/douyin/web/`、`/api/v1/douyin/app/v3/` | POST `/api/v1/douyin/search/fetch_video_search_v1` | GET `/api/v1/douyin/web/fetch_one_video` | GET `/api/v1/douyin/web/fetch_video_comments` | 搜索全部为 POST + JSON body；另有综合搜索 V3、用户搜索 |
| 小红书 | Xiaohongshu-App-V2-API、Xiaohongshu-Web-V3-API | `/api/v1/xiaohongshu/app_v2/`、`/api/v1/xiaohongshu/web_v3/` | GET `/api/v1/xiaohongshu/app_v2/search_notes` | GET `/api/v1/xiaohongshu/app_v2/get_image_note_detail` | GET `/api/v1/xiaohongshu/app_v2/get_note_comments` | 视频笔记详情用 `get_video_note_detail`；web_v3 详情需 `xsec_token` |
| B 站 | Bilibili-Web-API、Bilibili-App-API | `/api/v1/bilibili/web/`、`/api/v1/bilibili/app/` | GET `/api/v1/bilibili/web/fetch_general_search` | GET `/api/v1/bilibili/web/fetch_one_video` | GET `/api/v1/bilibili/web/fetch_video_comments` | web 搜索 4 个参数全部必填；app 侧为游标翻页 |
| 微博 | Weibo-Web-V2-API、Weibo-App-API | `/api/v1/weibo/web_v2/`、`/api/v1/weibo/app/` | GET `/api/v1/weibo/web_v2/fetch_advanced_search` | GET `/api/v1/weibo/web_v2/fetch_post_detail` | GET `/api/v1/weibo/web_v2/fetch_post_comments` | 另有实时搜索、视频搜索、App 综合搜索、用户内搜索 |
| 微信公众号 | WeChat-Media-Platform-V2-API（公众号）、WeChat-Search-V2-API（搜一搜） | `/api/v1/wechat_mp/v2/`、`/api/v1/wechat_search/v2/` | 公众号分组内无关键词搜索端点；搜一搜 POST `/api/v1/wechat_search/v2/fetch_search`（`business_type=article`） | POST `/api/v1/wechat_mp/v2/fetch_article_detail_h5` | POST `/api/v1/wechat_mp/v2/fetch_article_comments` | 全部 POST + JSON body，0.01 美元/次 |
| 今日头条 | Toutiao-Web-API、Toutiao-App-API | `/api/v1/toutiao/web/`、`/api/v1/toutiao/app/` | 未查到 | GET `/api/v1/toutiao/web/get_article_info` | GET `/api/v1/toutiao/app/get_comments` | 两个分组共 7 个端点，无内容搜索；星图分组另有「头条创作者搜索」 |
| 知乎 | Zhihu-Web-API | `/api/v1/zhihu/web/` | GET `/api/v1/zhihu/web/fetch_article_search_v3` | GET `/api/v1/zhihu/web/fetch_answer_detail` | GET `/api/v1/zhihu/web/fetch_comment_v5` | 搜索的 `offset`/`limit` 为 string 类型；问题、专栏、想法各有独立详情端点 |

## 事实来源与核验方式

| 来源 | 用途 | 核验结果 |
|------|------|----------|
| `https://api.tikhub.io/openapi.json` | 端点路径、分组（tag）、参数、必填、默认值、请求体 schema、响应 schema | 已抓取，路径数 1087，分组 50 个 |
| `https://docs.tikhub.io/420136398e0` | 小红书 `search_notes` 端点页（用户给定入口） | 已抓取，与 OpenAPI 描述一致 |
| `https://tikhub.io/llms.txt` | 平台清单、定价与限流概览 | 已抓取 |
| `https://tikhub.io/pricing` | 计费、阶梯折扣、RPS | 已抓取 |
| `https://tikhub.io/tutorials` | HTTP 状态码说明、鉴权示例、`cache_url` 说明 | 已抓取 |
| `https://tikhub.io/llms-full.txt`、`https://tikhub.io/zh/api-reference` | 备用 | 未使用（OpenAPI 已覆盖全部端点事实） |

约定：下文「参数」均来自 OpenAPI 的 `parameters` / `requestBody`；`*` 表示 OpenAPI 标记 `required=true`；未标记必填但语义上必需的参数会单独说明。查不到的一律写「未查到」，不用相似端点冒充。

## 通用约定（7 渠道共用）

### 基础地址与鉴权

- 完整 URL 形如 `https://api.tikhub.io/api/v1/...`（来自 docs 端点页与 tutorials 示例）。OpenAPI 的 `servers` 字段为空数组，未在 spec 内声明。
- 鉴权方案 `HTTPBearer`（OpenAPI `components.securitySchemes`）：
  - 方式一（推荐）：请求头 `Authorization: Bearer {token}`。
  - 方式二（不推荐）：Cookie `Authorization=Bearer {token}`。
- Token 在 TikHub 用户中心创建；每账户最多 100 个 API Key（tutorials FAQ）。同一 Key 通用全部 16 个平台。

### 响应包络

所有端点 200 响应共用 `ResponseModel`，业务数据在 `data`：

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | integer | HTTP 状态码，默认 200 |
| `request_id` | string/null | 唯一请求标识 |
| `message` / `message_zh` | string | 英文 / 中文响应消息，默认「请求成功，本次请求将被计费」 |
| `support` | string | 默认 Discord 支持链接 |
| `time` / `time_stamp` / `time_zone` | string / integer / string | 响应时间；时区默认 `America/Los_Angeles` |
| `docs` | string/null | 该端点的 Swagger 文档链接 |
| `cache_message` / `cache_message_zh` / `cache_url` | string | 本次响应缓存说明与缓存链接，24 小时内可免费重看该次响应（仅用于排错与分享，接口本身不返回缓存数据） |
| `router` | string | 生成该响应的端点 |
| `params` | object | 本次请求使用的参数 |
| `data` | object | 响应数据，各端点内部结构不同（平台原生结构） |

### 错误码

- OpenAPI 中端点只声明 `200` 与 `422`（下载器端点另有 `302`）。`422` 为参数校验失败，结构为 `HTTPValidationError`：`detail` 数组，元素含 `loc` / `msg` / `type`。
- `https://tikhub.io/tutorials` 给出的 HTTP 状态码语义：

| 状态码 | 含义 |
|--------|------|
| 400 | 请求格式错误或参数无效；有时是服务端内部错误 |
| 401 | API Token 无效、缺失、状态异常、过期，或用户不存在 |
| 402 | 余额不足（区分「接受免费额度抵扣」与「不接受免费额度抵扣」两类端点） |
| 403 | 缺少该路由所需权限、账户被禁用、邮箱未验证、Token 权限不足 |
| 404 | 数据库中未找到端点数据 |
| 429 | 请求过快，超出速率限制 |
| 500 | 服务端内部错误 |

- TikHub 自有的业务错误码枚举（`code` 字段非 200 时的取值表）：未查到。

### 计费与限流

- 按请求计费，$0.001–$0.01/次，单价按端点而定；新账户赠送 $0.05（约 50 次），部分端点只接受付费余额。
- 日阶梯折扣自动生效（以 $0.001 基准价为例）：0–1,000 次 $0.001、1,000–5,000 $0.0009、5,000–10,000 $0.0008、10,000–20,000 $0.0007、20,000–30,000 $0.0006、30,000+ $0.0005；按区间边际计价，每日重置。
- 默认限流 10 RPS，且是「按端点（每个 API path）分别计」，不同端点可并行不互相抢占；RPS 可付费升级至 100+，单独按月计费。
- 端点描述中明确的单价：微信系端点 0.01 美元/次；星图「头条创作者搜索」0.002 美元/次。其余端点的具体单价：未查到（需在 API Marketplace 逐端点查看）。
- 微信系端点要求客户端超时设为 30 秒，超时过小会出现「已扣费但收不到响应」。
- 小红书 App V2 多个端点明确说明：传入错误或不存在的 ID 时接口仍正常响应、`data` 返回上游「服务异常」，该请求同样计费。
- 429 的重试策略、`Retry-After` 约定：未查到。

## 抖音

分组与前缀：

| 分组 | 前缀 | 说明 |
|------|------|------|
| Douyin-Search-API | `/api/v1/douyin/search/` | 搜索 |
| Douyin-Web-API | `/api/v1/douyin/web/` | Web 侧内容与评论 |
| Douyin-App-V3-API | `/api/v1/douyin/app/v3/` | App 侧内容与评论 |
| Douyin-Creator-API、Douyin-Creator-V2-API、Douyin-Index-API、Douyin-Billboard-API、Douyin-Xingtu-API、Douyin-Xingtu-V2-API、Douyin-DouPlus-API | `/api/v1/douyin/creator/`、`/api/v1/douyin/creator_v2/`、`/api/v1/douyin/index/`、`/api/v1/douyin/billboard/`、`/api/v1/douyin/xingtu/`、`/api/v1/douyin/xingtu_v2/`、`/api/v1/douyin/douplus/` | 分组已确认，端点未调研 |

搜索端点（均为 POST，JSON body）：

1. `POST /api/v1/douyin/search/fetch_video_search_v1`（视频搜索 V1）

| body 字段 | 类型 | 默认 | 说明 |
|-----------|------|------|------|
| `keyword` | string | 示例 `猫咪` | 关键词；schema 未标记 required，语义上必需 |
| `cursor` | integer | 0 | 翻页游标，取上一次响应返回的值 |
| `sort_type` | string | `0` | 0 综合、1 最多点赞、2 最新发布 |
| `publish_time` | string | `0` | 0 不限、1 最近一天、7 最近一周、180 最近半年 |
| `filter_duration` | string | `0` | 0 不限、`0-1` 一分钟内、`1-5` 一到五分钟、`5-10000` 五分钟以上 |
| `content_type` | string | `0` | 0 不限、1 视频、2 图片、3 文章 |
| `search_id` | string | 空 | 搜索 ID，用于翻页，取上一次响应 |
| `backtrace` | string | 空 | 翻页回溯标识，取上一次响应 |

2. `POST /api/v1/douyin/search/fetch_general_search_v3`（综合搜索 V3）

| body 字段 | 类型 | 默认 | 说明 |
|-----------|------|------|------|
| `keyword` | string | 示例 `猫咪` | 搜索关键词 |
| `offset` | integer | 0 | 翻页游标，取上一次响应 `data.pagination.offset`，首次 0 |
| `page` | integer | 1 | 页码 1–200，每次加 1，超出返回参数错误 |
| `search_id` | string | 空串 | 取上一次响应 `data.pagination.search_id` |
| `backtrace` | string | 空串 | 取上一次响应 `data.pagination.backtrace` |

返回要点：返回视频、用户、相关搜索词等混合卡片，响应结构为 `config` + `items` + `pagination`；每页固定 10 条，不支持指定数量；`data.pagination.has_more` 为 0 表示最后一页。V3 不支持排序与筛选条件。

3. `POST /api/v1/douyin/search/fetch_user_search`（用户搜索）

| body 字段 | 类型 | 默认 | 说明 |
|-----------|------|------|------|
| `keyword` | string | 示例 `猫咪` | 关键词 |
| `cursor` | integer | 0 | 翻页游标 |
| `douyin_user_fans` | string | 空 | 粉丝数过滤：空不限、`0_1k`、`1k_5k`、`5k_10k`、`10k_100k`、`100k_1M`、`1M_` |
| `douyin_user_type` | string | 空 | 用户类型：空不限、300 创作者、900 小店、700 音乐人、800 明星 |
| `search_id` | string | 空 | 搜索 ID，翻页用 |

2026-12-16 真实复测（REQ-020）：`fetch_video_search_v1` 关键词「医美」首页 `cursor=0` 解析 6 条、次页按响应 `cursor=8` 并回传 `search_id`/`backtrace` 解析 7 条，两页重叠 2 条；上游 `play_count` 为 0，播放量按未知/0 展示，不推测真实播放量。自然耗尽未实测。

详情与评论端点：

| 用途 | 端点 | 参数 |
|------|------|------|
| 视频详情（Web） | `GET /api/v1/douyin/web/fetch_one_video` | `aweme_id`*；`need_anchor_info`（bool，默认 False） |
| 视频详情（App V3） | `GET /api/v1/douyin/app/v3/fetch_one_video` | `aweme_id`* |
| 一级评论（Web） | `GET /api/v1/douyin/web/fetch_video_comments` | `aweme_id`*；`cursor`（默认 0）；`count`（默认 20） |
| 评论回复（Web） | `GET /api/v1/douyin/web/fetch_video_comment_replies` | `item_id`*；`comment_id`*；`cursor`（默认 0）；`count`（默认 20） |
| 一级评论（App V3） | `GET /api/v1/douyin/app/v3/fetch_video_comments` | `aweme_id`*；`cursor`；`count` |
| 评论回复（App V3） | `GET /api/v1/douyin/app/v3/fetch_video_comment_replies` | 同 Web 版参数 |

## 小红书

分组与前缀：

| 分组 | 前缀 |
|------|------|
| Xiaohongshu-App-V2-API | `/api/v1/xiaohongshu/app_v2/` |
| Xiaohongshu-Web-V3-API | `/api/v1/xiaohongshu/web_v3/` |
| Xiaohongshu-PGY-API | `/api/v1/xiaohongshu/pgy/`（蒲公英，分组已确认，端点未调研） |

说明：端点描述里提到的「App V2 > App > Web V2 > Web」优先级中，`App` 与 `Web V2` 分组在当前 OpenAPI 的 tag 列表中不存在。

搜索端点：

`GET /api/v1/xiaohongshu/app_v2/search_notes`（即用户给定文档页 420136398e0）

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `keyword` | string | 是 | - | 搜索关键词 |
| `page` | integer | 否 | 1 | 页码，从 1 开始 |
| `sort_type` | string | 否 | `general` | `general` 综合、`time_descending` 最新、`popularity_descending` 最多点赞、`comment_descending` 最多评论、`collect_descending` 最多收藏、`english_preferred` 英文优先 |
| `note_type` | string | 否 | `不限` | `不限`、`视频笔记`、`普通笔记`、`直播笔记` |
| `time_filter` | string | 否 | `不限` | `不限`、`一天内`、`一周内`、`半年内` |
| `search_id` | string | 否 | 空 | 翻页时传首次搜索返回的值 |
| `search_session_id` | string | 否 | 空 | 翻页时传首次搜索返回的值 |
| `source` | string | 否 | `explore_feed` | 来源 |
| `ai_mode` | integer | 否 | 0 | AI 模式，0 关 / 1 开 |

分页方式：首次可只传 `keyword` + `page`；本项目探测与采集首页显式补齐 `page=1`、`sort_type=general`、`note_type=不限`、`time_filter=不限`、`source=explore_feed`、`ai_mode=0`，不固定业务关键词。翻页时回传响应 `search_id` 与 `search_session_id`。

2026-12-15 实测与适配（REQ-014）：用户提供系统 Temp 下 `tikhub-retest-1215/xhs-response.json`，包络 200、内层 code=0/success=true，原端点恢复；离线解析得到 20 条。

| 项 | 实际路径与处理 |
|----|----------------|
| 笔记 | `data.data.items[]` 中 `model_type=note` 的 `note`；其他卡片跳过 |
| 字段 | `id`→稳定 explore 链接，`title/desc`→去 HTML 标题与摘要，`user.nickname`→作者，`images_list[cover_image_index]`→封面（url 缺失回退 url_size_large），`timestamp`→UTC 发布时间 |
| 统计 | `liked_count/comments_count/shared_count`；收藏不映射为阅读量，未知指标为 0 |
| 分页 | 外层 `data.next_page/page/search_id/search_session_id`，不是笔记列表所在内层；样本 next_page=2，无 has_more |
| 结束与回退 | REQ-020：显式 has_more 优先，true 时空列表也继续；缺标记才按原始列表非空推断。缺 next_page 用当前页+1；非法/回退页码报错，重复页码交 worker 停滞判定；首次搜索 ID 与 session 优先沿用 |

链接不带随搜索变化的 `xsec_token`，以保持 URL 去重稳定；不额外请求笔记详情。

2026-12-16 真实复测（REQ-020）：同一端点两次真实请求均 HTTP 400，一次按默认演示参数（`page=1`、`sort_type=general`、`note_type=不限`、`time_filter=不限`、`source=explore_feed`、`ai_mode=0`），一次只传 `keyword`；request_id `a9ae43fa-016f-4dea-a3f0-4566c53908c0` 与 `01619a59-4e04-4be0-a275-8f7ba8132a44`，上游响应称本次不计费。判定为上游侧不可用，不是参数缺失；系统显式失败、不伪装成正常耗尽、不重试、不换端点，本轮未做小红书端到端。恢复时间未知，不能据 2026-12-15 的成功样本推断当前可用。

`GET /api/v1/xiaohongshu/app_v2/search_users`（搜索用户）：`keyword`*、`page`（默认 1）、`search_id`、`source`（默认 `explore_feed`）；每页 20 条；翻页传首次返回的 `search_id`。

详情端点：

| 端点 | 参数 | 说明 |
|------|------|------|
| `GET /api/v1/xiaohongshu/app_v2/get_image_note_detail` | `note_id` 或 `share_text`（二选一，OpenAPI 均未标 required） | 图文与视频笔记通用；受官方限制，视频笔记不返回播放链接，只返回封面图 |
| `GET /api/v1/xiaohongshu/app_v2/get_video_note_detail` | `note_id` 或 `share_text` | 仅能取视频笔记；传图文笔记 ID 取不到内容 |
| `GET /api/v1/xiaohongshu/web_v3/fetch_note_detail` | `note_id`*、`xsec_token`* | 图文/视频通用；`xsec_token` 需从分享链接获取 |

`share_text` 支持 `xiaohongshu.com` 长链、`xhslink.com`、`xhslink.cn` 分享链接。

评论端点：

| 端点 | 参数 |
|------|------|
| `GET /api/v1/xiaohongshu/app_v2/get_note_comments` | `note_id` 或 `share_text`；`cursor`（首次留空）；`index`（integer，默认 0）；`pageArea`（`UNFOLDED` 默认 / `FOLDED`）；`sort_strategy`（`default` / `latest_v2` 默认 / `like_count`） |
| `GET /api/v1/xiaohongshu/app_v2/get_note_sub_comments` | `note_id` 或 `share_text`；`comment_id`*（父评论 ID）；`cursor`（首次留空，翻页取 `$.data.data.cursor`）；`index`（默认 1，翻页同样取自 `$.data.data.cursor`） |

其他：`GET /api/v1/xiaohongshu/app_v2/get_user_posted_notes`（`user_id` 或 `share_text`，`cursor` 游标分页）。

计费提示（端点描述原文）：传入错误或不存在的笔记 ID / 用户 ID / 评论 ID 时，接口正常响应、`data` 返回上游「服务异常」信息，该请求同样计费。

## B 站（bilibili）

分组与前缀：`Bilibili-Web-API`（`/api/v1/bilibili/web/`）、`Bilibili-App-API`（`/api/v1/bilibili/app/`）。

搜索端点：

| 端点 | 参数 | 分页 |
|------|------|------|
| `GET /api/v1/bilibili/web/fetch_general_search`（综合搜索） | `keyword`*、`order`*、`page`*、`page_size`*（四项在 OpenAPI 中均 required）；`duration`（integer，默认 0）；`pubtime_begin_s`（默认 0，10 位时间戳，需小于结束时间）；`pubtime_end_s`（默认 0） | 页码 `page` + `page_size` |
| `GET /api/v1/bilibili/app/fetch_search_all`（App 综合搜索） | `keyword`*；`cursor`（首页留空）；`page_size`（默认 20）；`order`（integer，默认 0 综合） | 游标：把上一页 `data.pagination.next` 原样传回；不支持按页码跳转 |
| `GET /api/v1/bilibili/app/fetch_search_by_type`（分类搜索） | `keyword`*；`search_type`（默认 `video`，可选 `video`/`bangumi`/`pgc`/`live`/`article`/`user`）；`cursor`；`page_size`（默认 20）；`order`（0 综合、1 最新、2 播放量、3 弹幕数） | 游标，同上 |

`order` 取值（web 综合搜索）：`totalrank` 综合、`click` 最多播放、`pubdate` 最新发布、`dm` 最多弹幕、`stow` 最多收藏。
`duration` 取值：0 全部、1 十分钟以下、2 10–30 分钟、3 30–60 分钟、4 60 分钟以上。

REQ-020：先检查内层业务码和 result 列表结构；优先按 numPages 判断下一页，不以解析后有效条数决定耗尽。响应 page 必须与请求一致，否则解析错误。真实基线两页各20条，发布时间分别17/19条；4条 ketang 的 pubdate=0 保持未知，不推测日期。

2026-12-16 真实复测（REQ-020）：`order=totalrank`、`page_size=20` 下首页与次页各 20 条、两页重叠 2 条，`publish_at` 分别 17/20 与 19/20，缺失的仍是 ketang 课程项（上游无 pubdate）；离线按响应补算 `data.data.page` 为 1 与 2、`numPages` 为 50、`pagesize` 为 20，与请求页码一致。自然耗尽未实测，翻页仍以 numPages 与页预算为准。

详情端点：

| 端点 | 参数 |
|------|------|
| `GET /api/v1/bilibili/web/fetch_one_video` | `bv_id`*（示例 `BV1M1421t7hT`） |
| `GET /api/v1/bilibili/app/fetch_one_video` | `av_id` / `bv_id`（二选一） |

评论端点：

| 端点 | 参数 | 返回要点 |
|------|------|----------|
| `GET /api/v1/bilibili/web/fetch_video_comments` | `bv_id`*；`pn`（integer，默认 1，从 1 开始） | `data.data.page` 为分页信息，`data.data.replies` 为当前页评论；无评论的有效页可能返回空数组或 null |
| `GET /api/v1/bilibili/web/fetch_comment_reply` | `bv_id`*；`rpid`*（回复 ID）；`pn`（默认 1） | 指定评论的回复 |
| `GET /api/v1/bilibili/app/fetch_video_comments` | `av_id` 或 `bv_id`（二选一）；`mode`（默认 3 热门 / 2 时间）；`next_offset`（integer，默认 1） | 评论列表 |

## 微博

分组与前缀：`Weibo-Web-V2-API`（`/api/v1/weibo/web_v2/`）、`Weibo-App-API`（`/api/v1/weibo/app/`）。

搜索端点：

| 端点 | 参数 |
|------|------|
| `GET /api/v1/weibo/web_v2/fetch_advanced_search`（高级搜索） | `q`*；`search_type`（`all` 全部 / `hot` 热门 / `original` 原创 / `verified` 认证用户 / `media` 媒体 / `viewpoint` 观点）；`include_type`（`all` / `pic` / `video` / `music` / `link`）；`timescope`（格式 `custom:开始日期:结束日期`，如 `custom:2025-09-01-0:2025-09-08-23`）；`page`（默认 1） |
| `GET /api/v1/weibo/web_v2/fetch_realtime_search`（实时搜索） | `query`*；`page` |
| `GET /api/v1/weibo/web_v2/fetch_video_search`（视频搜索） | `query`*；`mode`（`hot` 默认 / `all`）；`page`（默认 1） |
| `GET /api/v1/weibo/web_v2/search_user_posts`（用户内搜索） | `uid`*；`q`（空串表示搜全部）；`page`（默认 1）；`starttime`、`endtime`（Unix 时间戳）；`hasori`/`hasret`/`hastext`/`haspic`/`hasvideo`/`hasmusic`（均默认 1 含） |
| `GET /api/v1/weibo/app/fetch_search_all`（App 综合搜索） | `query`*；`page`（默认 1）；`search_type`（默认 1 综合；61 实时、3 用户、64 视频、63 图片、62 关注、60 热门、21 全网、38 话题、98 超话、92 地点、97 商品） |

`fetch_video_search` 返回视频列表，含微博 ID、作者、内容、视频链接、互动数据；播放视频需设置 `Referer=https://weibo.com/`。

REQ-020 当前高级搜索适配：parse_success=false、缺失/畸形 results 报错。时间解析仅移除已证实的「转赞人数超过数字」尾注再按北京时间转 UTC；未知尾注/非法日期仍为 None，不猜当前时间。基线29条中的7条时间漏解析已由离线回放恢复；两页 pagination 均为空对象，继续以原始 results 非空推断翻页，由预算限制终止，未实测自然耗尽。

2026-12-16 真实复测（REQ-020）：`q=医美` 首页 19 条、次页 9 条，时间全部可解析；上游 `interaction` 的三个互动计数在两页样本中全为 0，属上游返回内容，不是解析丢失，也不代表真实互动为零。跨页重复内容仍主要靠页预算兜底，未新增内容指纹判停滞。

详情端点：

| 端点 | 参数 |
|------|------|
| `GET /api/v1/weibo/web_v2/fetch_post_detail` | `id`* |
| `GET /api/v1/weibo/app/fetch_status_detail` | `status_id`* |

评论端点：

| 端点 | 参数 | 分页 |
|------|------|------|
| `GET /api/v1/weibo/web_v2/fetch_post_comments` | `id`*；`count`（默认 20）；`max_id` | `max_id` 游标 |
| `GET /api/v1/weibo/web_v2/fetch_post_sub_comments` | `id`*（主评论 ID）；`count`；`max_id` | `max_id` 游标 |
| `GET /api/v1/weibo/app/fetch_status_comments` | `status_id`*（微博 ID 或视频 ID）；`max_id`；`sort_type`（`0` 热度默认 / `1` 时间） | 首次不传 `max_id`，后续取 `$.data.moreInfo.params.max_id` |

## 微信公众号

分组与前缀：

| 分组 | 前缀 | 说明 |
|------|------|------|
| WeChat-Media-Platform-V2-API | `/api/v1/wechat_mp/v2/` | 公众号（本渠道主体），11 个端点 |
| WeChat-Search-V2-API | `/api/v1/wechat_search/v2/` | 微信搜一搜，2 个端点 |
| WeChat-Channels-V2-API | `/api/v1/wechat/channels/v2/` | 视频号，分组已确认，端点未调研 |

该渠道端点全部为 POST + JSON body，单价 0.01 美元/次，客户端超时建议 30 秒。响应中的 `comment_id`、`mid`、`content_id`、`reply_id`、`docID`、`feedNonceId` 等为 64 位大整数，必须按字符串接收与传递（超出 JS 安全整数范围）。

搜索：公众号分组（`wechat_mp`）内没有关键词搜索端点。关键词搜索能力在搜一搜分组：

`POST /api/v1/wechat_search/v2/fetch_search`（微信综合搜索）

| body 字段 | 类型 | 必填 | 默认 | 说明 |
|-----------|------|------|------|------|
| `keyword` | string | 是 | - | 关键词，去空白后 1–100 字 |
| `business_type` | string | 否 | `all` | 垂类字符串键，共 18 个。实测有结果：`all` 综合、`account` 公众号（含服务号、视频号）、`article` 文章、`video` 视频号视频、`sticker` 表情；其余垂类（直播、朋友圈、新闻、读书、听书、图片、百科、微信指数、划线、评论、贴图、小游戏、AI 搜索等）实测恒返回空结果，仍按一次正常调用计费 |
| `sort` | integer/string | 否 | `default` | `default`/0 不限（相关性）、`latest`/1 最新、`hot`/2 最热 |
| `publish_time` | integer/string | 否 | `all` | `all`/0 不限、`day`/1 最近一天、`week`/2 最近七天、`half_year`/3 最近半年 |
| `offset` | integer | 否 | 0 | 首页传 0；只传 `offset` 无效，每页都会回到第一页 |
| `cursor` | string/null | 否 | 空 | 翻页游标，首页留空，翻页把上一页响应的 `cursor` 原样传回 |
| `raw` | boolean | 否 | True | True 原始响应；False 精简解析结构 |

2026-12-15 实测与适配（REQ-014）：用户提供系统 Temp 下 `tikhub-retest-1215/wx-article-response.json`，包络 200，原端点恢复；离线解析得到 37 篇文章。目录探测与采集首页默认 `business_type=article`、`sort=0`、`publish_time=0`、`offset=0`、`cursor=null`、`raw=false`。REQ-020 起用户可覆盖排序与时间，非文章垂类在校验和参数构造中明确拒绝，响应 business_type 非文章也拒绝；上游有其他垂类不代表本项目已实现。

| 项 | 实际路径与处理 |
|----|----------------|
| 文章 | `data.items[]`，只接收 http/https 的 `mp.weixin.qq.com/s` 或 `/s/…` 链接 |
| 字段 | `doc_url`→链接，`title/desc`→去 HTML 标题与摘要，`source.title`→作者，`thumbUrl`→封面，`timestamp`（回退 date）→UTC 发布时间 |
| 阅读量 | `source.tag[].title` 的阅读展示值；「阅读 10万+」记下限 100000，非精确阅读量；其他未知互动指标为 0 |
| 分页 | `data.continue_flag=1` 且非 no_more 时，原样传回 `data.cursor` 与 `data.offset`；样本 offset=37、cursor 长 2160 字符，不按本地有效条数计算 offset |
| 停止 | REQ-020：continue_flag=0 或 no_more=true 才正常结束；显式继续时空列表不结束。空/缺失/非法 cursor 报解析错误，重复 cursor 保留 has_more 交 worker 判 cursor_stalled；缺少精简 items 列表报解析错误 |

本轮验证是完整响应离线回放与 HTTP mock 分页测试，未再次发收费请求，也未验证线上第二页；不会把缓存签名或会话游标复制到测试代码。

2026-12-16 真实复测（REQ-020）：`business_type=article` 首页 39 条、次页按响应原样回传 `cursor` 与 `offset=39` 得 20 条，两页无重叠；服务端 offset 由 39 推进到 59，与本地有效条数无关。上游互动计数在两页样本中全为 0，属上游返回内容。自然耗尽未实测。

`POST /api/v1/wechat_search/v2/fetch_search_videos`（专搜视频号视频）：`keyword`*、`duration`（`all`/`short`/`medium`/`long`，非法值报 400）、`sort`、`publish_time`、`offset`、`cursor`、`raw`；等价于综合搜索 `business_type=video` 再叠加筛选。

详情端点：

| 端点 | body | 说明 |
|------|------|------|
| `POST /api/v1/wechat_mp/v2/fetch_article_detail_h5`（推荐默认） | `url`*（文章链接，支持 `https://mp.weixin.qq.com/s/…` 或带 `__biz` 的长链）、`raw`（默认 True） | 正文稳定、字段最全；返回 `data` 为 `{url, bizUin, itemIdx, content}`；头像取 `$.data.content.round_head_img` / `hd_head_img` |
| `POST /api/v1/wechat_mp/v2/fetch_article_detail` | `url`*、`raw`（默认 True） | 响应快、字段较少，稳定性不如 h5；两个接口相互独立，不会自动切换 |
| `POST /api/v1/wechat_mp/v2/fetch_article_stats` / `fetch_article_stats_h5` | `url`*、`raw` | 互动数据：阅读量、点赞、在看、分享、收藏、评论数。两个详情接口都不返回阅读量 |

评论端点：

| 端点 | body | 分页 |
|------|------|------|
| `POST /api/v1/wechat_mp/v2/fetch_article_comments` | `url`*；`buffer`（string/null）；`comment_id`（可选提速）；`raw` | 首页 `buffer` 留空，翻页传回上一页响应的 `buffer`；`has_more=false` 即末页 |
| `POST /api/v1/wechat_mp/v2/fetch_comment_replies` | `url`*；`content_id`（目标一级评论 ID，不传则自动取第一条有回复的评论）；`offset`（默认 0）；`comment_id`；`raw` | `has_more=true` 时传上次返回的 `next_offset` |

`comment_id` 取自详情接口 `$.data.content.comment_id`，传入可跳过整篇文章 HTML 抓取解析（描述称实测评论接口 8.28s → 6.13s）。

账号与列表端点：

| 端点 | body | 说明 |
|------|------|------|
| `POST /api/v1/wechat_mp/v2/fetch_account_articles` | `username`*、`page_size`（默认 20）、`offset`（base64 游标）、`item_show_type`、`raw` | 公众号历史发文单页列表。`page_size` 被微信忽略，返回条数由公众号自身决定；翻页：首页 `offset` 留空，取响应 `next_offset` 传回，`is_end` 为真即末页。`item_show_type`：留空/0 文章、5 视频、7 音频、8 贴图 |
| `POST /api/v1/wechat_mp/v2/fetch_account_profile` | `username`*、`raw` | 昵称、IP 属地、原创文章数、认证主体类型、关联视频号。签名与头像取不到，恒为 null 并列在 `$.data.unavailable[]` |

`username` 支持三种形态：`gh_…`、`gh_…@app`、自定义微信号；来源为文章详情 `$.data.content.user_name` 或搜一搜 `business_type=account` 结果的 `jumpInfo.userName`。

## 今日头条

分组与前缀：`Toutiao-Web-API`（`/api/v1/toutiao/web/`）、`Toutiao-App-API`（`/api/v1/toutiao/app/`）。两个分组共 7 个端点：

| 用途 | 端点 | 参数 |
|------|------|------|
| 文章详情（Web） | `GET /api/v1/toutiao/web/get_article_info` | `aweme_id`*（文章 ID，可从链接获取） |
| 视频详情（Web） | `GET /api/v1/toutiao/web/get_video_info` | `aweme_id`* |
| 文章详情（App） | `GET /api/v1/toutiao/app/get_article_info` | `group_id`* |
| 视频详情（App） | `GET /api/v1/toutiao/app/get_video_info` | `group_id`* |
| 评论（App） | `GET /api/v1/toutiao/app/get_comments` | `group_id`*、`offset`*（必填，默认 0，每次加 20） |
| 用户信息（App） | `GET /api/v1/toutiao/app/get_user_info` | `user_id`* |
| 用户 ID 解析（App） | `GET /api/v1/toutiao/app/get_user_id` | `user_profile_url`* |

搜索端点：未查到。OpenAPI 中 `/api/v1/toutiao/**` 下没有任何搜索端点。

相关但不同用途的端点：`GET /api/v1/douyin/xingtu_v2/search_toutiao_creator`（分组 Douyin-Xingtu-V2-API，头条创作者搜索，0.002 美元/次）。按关键词搜索今日头条图文创作者（头条图文广场），不是内容搜索。参数：`keyword`*、`page`（默认 1）、`sort_field`（默认 `score`）、`sort_type`（1 升序 / 2 降序，默认 2），以及 `task_category`、`marketing_target`、`first_industry_id`、`author_list_id`、`price_type`/`price_min`/`price_max`、`tag`、`persona_tags`、`gender`、`fans_min`/`fans_max`、`expected_play_min`/`max`、`cpm_min`/`max`、`cpe_min`/`max`、`interact_rate_min`/`max`、`play_over_rate_min`/`max`、`burst_text_rate_min`/`max`、`extra_filter`（JSON 数组字符串）。

缺口：内容关键词搜索、用户作品列表。

## 知乎

分组 `Zhihu-Web-API`，前缀 `/api/v1/zhihu/web/`。

搜索端点：

`GET /api/v1/zhihu/web/fetch_article_search_v3`（文章搜索 V3，实际覆盖回答/文章/视频垂类）

| 参数 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `keyword` | string | 是 | - | 搜索关键词 |
| `offset` | string | 否 | `0` | 偏移量 |
| `limit` | string | 否 | `20` | 每页数量 |
| `show_all_topics` | integer | 否 | 0 | 0 不显示话题、1 显示话题 |
| `search_source` | string | 否 | `Normal` | `Filter` 过滤参数生效、`Normal` 普通结果 |
| `search_hash_id` | string | 否 | 空 | 搜索哈希 ID，用于过滤重复搜索结果 |
| `vertical` | string | 否 | 空 | 空不限、`answer` 只看回答、`article` 只看文章、`zvideo` 只看视频 |
| `sort` | string | 否 | 空 | 空综合排序、`upvoted_count` 最多赞同等 |
| `time_interval` | string | 否 | 空 | 时间间隔 |
| `vertical_info` | string | 否 | 空 | 垂类信息 |

REQ-020 搜索 V3 已实现修复（依据本端点真实响应与保存的 OpenAPI，不借用回答列表端点规则）：

- paging.is_end 按布尔/0/1/字符串标记严格解析；未结束必须有有效 paging.next，仅提取 offset 与 search_hash_id，不访问 next URL，不透传 q/limit/广告参数，不允许覆盖用户条件。
- offset 采用服务端数值位置并以 string 发送，不再按本地有效条数累加；本次首页20卡过滤为18条，但下一请求必须 offset=20。会话缺失时沿用已有 search_hash_id；非法/回退位置报错，重复位置交 worker 判停滞。
- 仅接收 search_result 且 object.type 为 answer/article/zvideo 的内容，排除 knowledge_ad、推荐查询及话题等非内容卡；保留已有 show_image/images 封面路径，增加 thumbnail_info.thumbnails 回退。
- 非空排序或垂类筛选自动传 search_source=Filter，普通查询保持上游 Normal 默认；未新增未经验证端点，也未付费验证筛选效果或重复率下降。

专项证据位于系统 Temp/glint-stability-20261216：REPORT.md、findings.json、official-contracts.json 与 responses。修复后离线回放知乎18/20条（广告剔除1条，封面5/2条）、微博19/10条（时间全部可解析）；小红书两份真实400响应仍判失败，不重试、不宣称恢复。六渠道请求异常、分页与能力限制回归结果见 REQ-020；本轮真实上游/AI请求均0。

2026-12-16 真实复测（REQ-020）：筛选请求 `sort=upvoted_count`、`vertical=answer`、`search_source=Filter` 真实返回 HTTP 200、19 条，`publish_at` 19/19、`upvotes` 19/19、封面 14/19，`search_source=Filter` 线上可用。普通查询首页与次页仍出现 5 条重复，按原始对象 id 核对为上游重排而非解析重复，依赖 worker 按链接去重，跨页重复率不作为已修复结论。

其他搜索端点（同一前缀，均已确认存在，参数未逐项核对）：`fetch_video_search_v3`（`keyword`*、`limit`、`offset`、`search_hash_id`）、`fetch_user_search_v3`、`fetch_topic_search_v3`、`fetch_scholar_search_v3`、`fetch_column_search_v3`、`fetch_salt_search_v3`、`fetch_ebook_search_v3`、`fetch_preset_search`、`fetch_search_recommend`、`fetch_search_suggest`、`fetch_ai_search_stream`。

详情端点：

| 用途 | 端点 | 参数 |
|------|------|------|
| 回答详情 | `GET /api/v1/zhihu/web/fetch_answer_detail` | `answer_id`*（URL `.../answer/{id}` 中的数字） |
| 问题详情 | `GET /api/v1/zhihu/web/fetch_question_detail` | `question_id`* |
| 专栏文章详情 | `GET /api/v1/zhihu/web/fetch_column_article_detail` | `article_id`* |
| 想法详情 | `GET /api/v1/zhihu/web/fetch_pin_detail` | `pin_id`* |
| 问题回答列表 | `GET /api/v1/zhihu/web/fetch_question_answers` | `question_id`*；`cursor`；`limit`（默认 5）；`offset`（默认 0）；`order`（`default` / `updated`）；`session_id` |

`fetch_question_answers` 分页：`cursor`、`offset`、`session_id` 均从 `data.paging.next` URL 的查询参数提取，`offset` 需原样传回、不可自行加 `limit`；`data.paging.is_end` 判断末页。分页会话绑定首次成功请求的账号，机构号可用性取决于当前权限与限频状态。

评论端点：

| 用途 | 端点 | 参数 |
|------|------|------|
| 评论区 V5 | `GET /api/v1/zhihu/web/fetch_comment_v5` | `answer_id`*；`order_by`（`score` 最热默认 / `ts` 最新）；`limit`（string，默认 `20`）；`offset`（string） |
| 子评论区 V5 | `GET /api/v1/zhihu/web/fetch_sub_comment_v5` | `comment_id`*；`order_by`；`limit`（默认 `20`）；`offset` |
| 想法评论区 | `GET /api/v1/zhihu/web/fetch_pin_comments` | `pin_id`*；`order_by`（`score` 默认 / `ts` 最新）；`limit`（默认 `20`）；`offset`（翻页用返回里的游标） |

## 未覆盖能力

以下为 7 个渠道中 TikHub 缺失或本次未查到依据的能力：

| 渠道 | 缺失 / 未查到 |
|------|---------------|
| 今日头条 | 内容关键词搜索端点（分组内无任何搜索端点）；用户作品列表端点；Web 侧评论端点（评论仅 App 侧 `get_comments`） |
| 微信公众号 | 公众号分组内无关键词搜索端点（需借搜一搜 `business_type=article`）；公众号简介（签名）无任何接口可取；`fetch_account_profile` 取不到头像（需改用文章详情 h5）；搜一搜 18 个垂类中 13 个实测恒空（直播、朋友圈、新闻、读书、听书、图片、百科、微信指数、划线、评论、贴图、小游戏、AI 搜索等） |
| 抖音 | Creator、Creator V2、Index、Billboard、Xingtu、Xingtu V2、DouPlus 分组端点未调研；搜索请求体 schema 未标记 `required`（`keyword` 仅语义必填） |
| 小红书 | `App`、`Web V2` 分组在当前 OpenAPI 中不存在；PGY（蒲公英）分组端点未调研；App V2 详情接口的 `note_id`/`share_text` 均未标 required（实际二选一） |
| B 站 | 弹幕、UP 主、番剧等端点未调研；App 侧详情端点参数仅确认 `av_id`/`bv_id` 二选一 |
| 微博 | 热搜榜、用户关系等端点未调研；各端点具体单价未查到 |
| 知乎 | 除 `fetch_article_search_v3`、`fetch_video_search_v3` 外的搜索端点参数未逐项核对；无「回答/问题」专用关键词搜索端点（靠 `vertical=answer` 覆盖） |
| 通用 | TikHub 业务错误码枚举未查到；429 重试策略与 `Retry-After` 约定未查到；7 渠道各端点的具体单价未查到（仅微信系 0.01 美元、星图头条创作者搜索 0.002 美元有据）；OpenAPI `servers` 未声明基础地址 |

## 事实与推测分界

- 本文所有端点路径、分组名、参数名、必填标记、默认值、枚举取值、分页方式、返回字段路径，均来自 2026-12-10 抓取的 `https://api.tikhub.io/openapi.json` 与 `https://docs.tikhub.io/420136398e0`。
- 鉴权、包络字段、HTTP 状态码语义来自同一份 OpenAPI 与 `https://tikhub.io/tutorials`。
- 计费与限流来自 `https://tikhub.io/pricing`、`https://tikhub.io/llms.txt` 及端点描述原文。
- 标注「未查到」「未调研」「未逐项核对」的部分不得作为工具记录的事实依据；除明确标注「2026-12-15 实测与适配」的两份用户响应外，「实测」字样为 TikHub 端点描述原文的表述，非本项目实测。
- 各渠道「2026-12-16 真实复测」段落为本项目真实上游请求的样本事实（关键词「医美」，13 次请求，账本与原始响应在系统 Temp/glint-retest-20261216），只代表当次请求；不构成文档保证，也不代表后续请求或自然耗尽行为。
