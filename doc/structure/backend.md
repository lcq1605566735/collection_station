# 后端模块文件清单

REQ-014：`seeds/tools.py` 注册 xhs_custom；`routers/tools.py` update_tool 加密、_tool_out 脱敏；`routers/collect.py` EngagementFilters 校验，launch_batch 拦截未接入工具；`routers/presets.py` _pick_tool 只选 API；`core/worker.py` _passes_filter 支持赞评转。`core/xhs_custom.py` 提供 search_page、check_service、count，对接本机采集服务。`core/collector.py` 的 CollectItem 新增 original_url，`core/worker.py` 的 _insert_item 按它入库、按 url 去重，命中已有记录时调 _refresh_token_url 刷新 token 链接。回归：test_xhs_custom、test_tools、test_collect、test_worker。

REQ-035：`core/xhs_custom.py` 改接第三方小红书网关（`POST /api/xhs/search/notes`、`POST /api/xhs/notes/detail`、`GET /api/xhs/home/channels`），新增 `_request`（Bearer + 错误码映射）、`_to_item`、`_detail`、`_apply_detail`，`search_page` 去掉账号 ID 参数、页上限 50、仅类型与点赞达标取详情、`check_service` 改鉴权探测；`core/config.py` 新增 `XHS_API_KEY`；`routers/tools.py` 自定义工具配置只留 `baseUrl`、`_tool_out` 只回显 `baseUrl`、测试连接不再捕获异常；`core/worker.py` 调用去掉账号 ID；`routers/collect.py` 自定义批次 endpoint 改为 `POST /api/xhs/search/notes`；`seeds/tools.py` 说明改为第三方网关。回归：test_xhs_custom、test_tools、test_worker。

REQ-036：新增 `models/tool_call_log.py`（`ToolCallLog`，表 `tool_call_logs`）与 `core/call_log.py`（`record()`、`KEEP = 2000`、`compact()`，独立会话写入、异常吞掉、写入时清理旧记录、文本截断）；`core/xhs_custom.py` 的 `_request` 增加关键字参数 `action` / `request` 并每次调用写一条日志（新增 `_note_id`、`_body_text`、`_summary`、`_record`），搜索、详情、探测三个调用点补传动作与请求摘要；`core/tikhub.py` 的 `probe_search` 与 `core/collector.py` 的 `fetch_payload` 记录调用结果、上游状态码、业务码与响应体片段，返回语义与提示文案不变；`routers/tools.py` 新增 `GET /tools/logs`（`list_tool_logs`，声明在 `POST /tools` 之前）。回归：新增 `tests/test_call_log.py`。

REQ-031 二期：`backend/app/core/breakdown.py` 组织模型拆解与片段；`backend/tests/test_breakdown.py` 离线回归。

REQ-037：新增 `core/video_parse.py`（parse-video 客户端、错误码映射、每 IP 每秒 1 次串行排队与 429 退避；严格解析 `parse()` 与内容类型探测 `probe()`）、`core/video_temp.py`（UUID 任务目录、唯一清理出口、指数退避重试、待清理队列、TTL 兜底、启动扫描、2 GB 容量上限）、`core/video_fetch.py`（平台 Referer + 浏览器 UA、`.part` 原子改名、200 MB / 90 秒上限、内网地址拒绝）、`core/video_analyze.py`（ffprobe 元数据、场景切点、音量、抽帧与 3×3 拼图）；`core/breakdown.py` 增加 `_video_job()`、`_VideoJob`、`_prompt()`、`set_stage()`/`task_stage()` 与多模态 `_chat()`（图片输入被拒时回退纯文本并标注未做画面分析），先按内容判定类型（已存直链或解析出视频直链按视频，只解析出图集或解析不了按图文），证据写入 `clips` 的 `visual`/`analysis`；`core/config.py` 增加 parse-video 地址与视频相关设置项；`routers/materials.py` 的 `_task_out()` 按需返回 `stage`；`main.py` 启动时 `sweep_all()` 清空视频临时根目录。回归：新增 `tests/test_video_breakdown.py`，`tests/test_breakdown.py` 的两个视频用例固定走纯文本拆解，测试不连本机 parse-video。

REQ-038：`routers/materials.py` 新增 `DELETE /materials/{id}/breakdown`（`delete_breakdown`，需 `library.write`），running 任务 409、无结果 404，否则删除 `MaterialBreakdown`（连带 `BreakdownTiming`）与遗留的失败 `MaterialBreakdownTask`，素材、模板、总结与视频记录保留。回归：`tests/test_breakdown.py` 新增 `test_delete_breakdown`。

REQ-039：新增 `core/video_clips.py`（片段截取 `cut`/`cut_all`、持久化目录 `root`/`create_dir`、按登记路径读取 `resolve`、清理 `remove`/`remove_files`/`sweep_orphans`）；`core/video_analyze.py` 的 `_run` 改名 `run` 供截取复用；`core/breakdown.py` 的 `_VideoJob` 增加片段目录与 `released`，`_video_job()` 在抽帧后截取片段（新增 `clips` 阶段），`_generate()` 把 `files`、`clipNote` 写入 `clips`，提交后才 `released`；`core/config.py` 增加 `VIDEO_CLIP_ROOT`、`VIDEO_CLIP_TIMEOUT`、`VIDEO_CLIP_MAX_COUNT`；`routers/materials.py` 新增 `GET /materials/{id}/breakdown/clips/{key}`（`breakdown_clip`，需 `library.view`），`delete_breakdown` 一并删除片段目录；`main.py` 启动时 `sweep_orphans()` 清理无引用的片段目录。回归：`tests/test_video_breakdown.py` 增加片段截取、读取、失败清理、删除联动、启动清理与上限用例。

REQ-031：MaterialVideo 独立关联视频，xhs_note 的 _video_url 与 safe_video_url 提取校验播放源；video_fields 仅为视频补充 isVideo/videoUrl。`backend/app/core/viral.py` 共享导入；`backend/app/core/xhs_note.py` 笔记查询下载；`backend/tests/test_viral.py`、`backend/tests/test_xhs_note.py` 隔离测试。`backend/app/models/material.py` 的 MaterialMedia 按素材 ID 关联下载图、平台收藏和唯一笔记 ID；`backend/app/routers/materials.py`、`backend/app/routers/open_api.py` 的 import_viral 共用 import_note；`backend/app/routers/api_keys.py` 登记开放端点。回归契约：`backend/tests/test_materials.py`、`backend/tests/test_review.py`、`backend/tests/test_api_keys.py`。

最后核对时间：2027-01-01

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `backend/requirements.txt` | 依赖清单 | - | 依赖 | REQ-001 |
| `backend/.env.example` | 环境变量样例 | - | 配置 | REQ-001 |
| `backend/.env` | 本地实际配置，含密钥，不提交版本库；环境变量优先级高于本文件 | - | 本地配置 环境变量 | REQ-001 |
| `backend/app/main.py` | 应用入口、路由注册、静态托管、启动建表与初始化，启动时清空视频临时根目录并清理没有拆解结果引用的片段目录 | `create_app()` | 入口 静态托管 临时目录扫描 片段清理 | REQ-001 REQ-037 REQ-039 |
| `backend/app/core/config.py` | 环境变量与默认值，含 `MODEL_KEY_SECRET`、每关键词请求预算 `COLLECT_MAX_PAGES`（默认 20，1–100）、初始管理员口令 `SEED_ADMIN_PASSWORD`（默认空，不写死口令）、签名密钥 `JWT_SECRET`（默认空，缺失时令牌签发与校验报错）、第三方小红书网关凭据 `XHS_API_KEY`（默认空，只从环境变量读取）、视频拆解设置 `PARSE_VIDEO_BASE_URL`（默认 `http://127.0.0.1:8080`）与 `PARSE_VIDEO_TIMEOUT`、`VIDEO_TEMP_ROOT`、`VIDEO_MAX_BYTES`、`VIDEO_DOWNLOAD_TIMEOUT`、`VIDEO_ANALYZE_TIMEOUT`、`VIDEO_TEMP_TTL_MINUTES`、`VIDEO_TEMP_MAX_TOTAL_BYTES`、`VIDEO_FRAME_INTERVAL`、`VIDEO_FRAME_MAX_COUNT`、`VIDEO_SHEET_MAX_WIDTH`、`VIDEO_CLIP_ROOT`、`VIDEO_CLIP_TIMEOUT`、`VIDEO_CLIP_MAX_COUNT` | `Settings` | 配置 费用预算 视频拆解 片段 | REQ-001 REQ-002 REQ-005 BUG-007 REQ-035 REQ-037 REQ-039 |
| `backend/app/core/db.py` | 引擎、会话、基类、UTC 时间 | `Base` `engine` `SessionLocal` `get_db` `utcnow` | 数据库 会话 | REQ-001 |
| `backend/app/core/security.py` | 口令哈希、JWT、API Key 生成与校验、模型密钥加解密；未配置 `JWT_SECRET` 或 `MODEL_KEY_SECRET` 时直接报错，不降级 | `hash_password` `verify_password` `create_token` `decode_token` `generate_api_key` `hash_api_key` `encrypt_secret` `decrypt_secret` | 鉴权 口令 token 密钥加密 | REQ-001 REQ-005 |
| `backend/app/core/deps.py` | 当前用户、权限校验、API Key 校验 | `get_current_user` `require_perm` `require_api_key` | 权限 鉴权 | REQ-001 |
| `backend/app/core/responses.py` | 内部与对外包络、错误码 | `ok` `page` `fail` `open_page` | 包络 错误码 | REQ-001 |
| `backend/app/core/search_catalog.py` | 六渠道目录、条件与探测参数；可选能力仅 article、微信非文章拒绝、知乎 Filter 提示；保留通用 numberrange | `CONDITIONS` `CONTENT_TYPES` `CHANNELS` `channel_ids` `content_type_options` `condition_specs` `validate_conds` | 渠道目录 查询条件 能力拒绝 | REQ-008 REQ-012 REQ-014 REQ-015 REQ-020 |
| `backend/app/core/match_rules.py` | 匹配规则校验规范化与命中判定（标题 + 正文，忽略大小写与空白，包含匹配）；只做本地过滤，不参与上游入参；公开的 `fold_text` 同时供关键词库模糊查询复用 | `RULES_KEY` `MAX_RULES` `MAX_TERMS` `MAX_TERM_LEN` `MAX_NAME_LEN` `normalize_rules` `rules_hit` `fold_text` | 匹配规则 本地过滤 词条 文本折叠 | REQ-032 REQ-033 |
| `backend/app/core/tikhub.py` | TikHub 搜索端点连通性探测：按 TikHub 约定发一次最小搜索请求并判定结果；每次调用写一条工具日志 | `ProbeResult` `split_endpoint` `probe_search` `_body_text` `PROBE_TIMEOUT` `PROBE_KEYWORD` | 工具探测 连通性 TikHub 调用日志 | REQ-012 REQ-036 |
| `backend/app/core/xhs_custom.py` | 第三方小红书网关的搜索、笔记详情与鉴权探测；每次调用写一条工具日志 | `CustomError` `count` `_request` `_note_id` `_body_text` `_summary` `_record` `_to_item` `_detail` `_apply_detail` `search_page` `check_service` | 第三方网关 搜索 详情 探测 调用日志 | REQ-035 REQ-036 |
| `backend/app/core/llm.py` | 模型连通性探测：按 OpenRouter（OpenAI 兼容）约定发一次最小 `chat/completions` 请求并判定结果 | `ProbeResult` `chat_url` `probe_chat` `PROBE_TIMEOUT` `PROBE_PROMPT` `PROBE_MAX_TOKENS` `SITE_URL` `SITE_TITLE` | 模型探测 连通性 OpenRouter | REQ-009 |
| `backend/app/core/collector.py` | 六渠道解析/分页：知乎服务端 offset/会话、广告过滤与封面、Filter；微博尾注时间；异常结构/业务码及停滞不伪装耗尽；`fetch_payload` 每次调用写一条工具日志 | `CollectItem` `PageResult` `url_hash` `build_params` `_paging_params` `fetch_payload` `_body_text` `parse_page` `_flag` `_position` `parse_weibo_time` `_parse_weibo_time` `_parse_douyin` `_parse_xhs` `_parse_wx` `_wx_views` `_parse_bili` `_parse_weibo` `_parse_zhihu` | 采集 分页 解析 能力拒绝 调用日志 | REQ-013 REQ-014 REQ-015 BUG-007 REQ-020 REQ-036 |
| `backend/app/core/screening.py` | AI 初筛：提示词与版本、模型配置加载、结构化输出解析、失败与超时；失败按类型分类，可重试的失败最多共尝试 3 次；输出被 `max_tokens` 截断时先抢救已完整字段，抢救不到才在下一次加倍 | `DEFAULT_PROMPT` `SCREEN_TIMEOUT` `SCREEN_MAX_ATTEMPTS` `MAX_CONTENT_CHARS` `MAX_TAGS` `MAX_TOKEN_RETRY_CAP` `ScreenResult` `prompt_version` `load_model_config` `model_snap` `screen` `_build_body` `_token_limits` `_screen_once` `_parse_output` `_salvage` `_unescape` | AI 初筛 提示词 结构化输出 快照 截断抢救 失败重试 | REQ-013 REQ-020 BUG-009 |
| `backend/app/core/worker.py` | 分页预算与检查点；单进程单批执行互斥/继续意图交接；暂停结单控制锁；URL 冲突保存点；异常回滚终态；加密模型与 Prompt 固定 | `start_batch` `run_batch` `batch_guard` `_claim_batch` `_drain_batch` `_run` `_batch_model` `_new_diagnostics` `_ensure_job` `_status` `_collected` `_collect` `_collection_stop_reason` `_count` `_save_diagnostics` `_cursor_key` `_pause_job` `_passes_filter` `_insert_item` `_screen_pending` `_finalize` `_finish` `_fail_batch` | 批次执行 诊断 预算 去重 初筛 暂停 结单 快照 | REQ-013 REQ-014 BUG-007 REQ-020 |
| `backend/app/models/user.py` | 用户表 | `User` | 用户 账号 | REQ-001 |
| `backend/app/models/role.py` | 角色表 | `Role` | 角色 权限点 | REQ-001 |
| `backend/app/models/platform.py` | 渠道表 | `Platform` | 渠道 平台 | REQ-001 |
| `backend/app/models/tag.py` | 标签表 | `Tag` | 标签 | REQ-001 |
| `backend/app/models/material.py` | 素材表，REQ-013 起带审核入库来源列 | `Material` | 素材 来源字段 | REQ-001 REQ-013 |
| `backend/app/models/tool.py` | 工具表，含绑定渠道与采集内容类型 | `Tool` | 工具 采集 渠道绑定 | REQ-001 REQ-008 |
| `backend/app/models/batch.py` | 采集批次表，REQ-013 起带预设来源、执行与结单字段 | `CollectBatch` | 批次 采集 | REQ-008 REQ-013 |
| `backend/app/models/preset.py` | 条件预设表 | `CollectPreset` | 条件预设 | REQ-013 |
| `backend/app/models/job.py` | 子任务表，新增可空 diagnostics JSON；2026-12-16 主代理已执行生产迁移，旧行保持 SQL NULL | `CollectJob` | 子任务 采集 诊断 | REQ-013 BUG-007 |
| `backend/app/models/review.py` | 审核项表，含 AI 快照、人工复筛、改判留痕与去重命中列 | `ReviewItem` | 审核项 初筛 复筛 | REQ-013 |
| `backend/app/models/model.py` | 模型表，`api_key` 存密文；REQ-010 起不再有 `cost` 列 | `Model` | 模型 初筛 | REQ-001 REQ-005 REQ-010 |
| `backend/app/models/api_key.py` | API Key 表 | `ApiKey` | 开放 API Key | REQ-001 |
| `backend/app/models/screen_setting.py` | AI 初筛全局系统提示词单行表 | `ScreenSetting` | 初筛提示词、与启用模型解耦 | REQ-022 |
| `backend/app/models/keyword.py` | 关键词分类树表与关键词表 | `KeywordCategory` `Keyword` | 分类树 关键词 唯一约束 | REQ-033 |
| `backend/app/models/tool_call_log.py` | 工具接口调用日志表，只保留最近 2000 条 | `ToolCallLog` | 调用日志 上游报错 保留策略 | REQ-036 |
| `backend/app/core/call_log.py` | 工具调用日志写入：独立会话、异常吞掉、写入时清理旧记录、文本截断 | `record` `compact` `KEEP` `MAX_TEXT` | 调用日志 保留策略 不影响主流程 | REQ-036 |
| `backend/app/core/video_parse.py` | parse-video 解析客户端：v1 与旧版信封兼容、错误码映射、每 IP 每秒 1 次串行排队、429 按 Retry-After 退避；严格解析与内容类型探测；按渠道与链接形态判断 B 站、抖音视频页 | `parse` `probe` `is_video_link` `_wait_turn` `_retry_after` `_data` `_fields` `_result` `ERRORS` `MIN_INTERVAL` `MAX_RETRIES` | 视频解析 内容类型探测 限流排队 错误码 | REQ-037 |
| `backend/app/core/video_temp.py` | 视频临时目录：UUID 任务目录、容量上限、唯一清理出口（先结束子进程再退避重试）、待清理队列、TTL 兜底、启动扫描 | `root` `create_dir` `track` `untrack` `cleanup` `sweep_expired` `sweep_all` `total_bytes` | 临时文件 清理 兜底 容量上限 | REQ-037 |
| `backend/app/core/video_fetch.py` | 视频直链下载：平台 Referer + 浏览器 UA、`.part` 原子改名、大小与超时上限、内网地址拒绝 | `referer_for` `download` `_check` `PLATFORM_REFERER` `USER_AGENT` | 下载 Referer 原子改名 上限 | REQ-037 |
| `backend/app/core/video_analyze.py` | 本地 ffprobe/ffmpeg 分析与抽帧拼图：元数据、场景切点、音量、抽帧时间点、3×3 拼图、data URL | `probe` `cuts` `volume` `frame_times` `frames` `data_url` `run` | 视频分析 抽帧 拼图 子进程登记 | REQ-037 REQ-039 |
| `backend/app/core/video_clips.py` | 拆解片段：按区间用 ffmpeg 截取 H.264 + AAC、480p、faststart 的 mp4，落在持久化目录 `var/clips/<32 位随机目录>`；按登记的相对路径读取；删除拆解结果、拆解失败、启动时清理 | `root` `create_dir` `filename` `ranges` `cut` `cut_all` `resolve` `remove` `remove_files` `sweep_orphans` | 片段截取 片段读取 片段清理 | REQ-039 |
| `backend/app/routers/auth.py` | 登录、登出、当前用户 | - | 登录 会话 | REQ-001 |
| `backend/app/routers/dashboard.py` | 概览统计 | `_alerts` | 概览 看板 | REQ-001 |
| `backend/app/routers/meta.py` | 渠道、标签、权限点 | - | 元数据 渠道 | REQ-001 |
| `backend/app/routers/materials.py` | 素材库，出参带审核入库来源与原始封面 coverUrl（string/null）；列表、详情、新建和收藏共用序列化；拆解任务按需返回阶段 `stage`；REQ-038 起可删除拆解结果（只删结果、用时与失败任务记录）；REQ-039 起可按登记路径读取拆解片段文件 | `DEFAULT_SIZE` `SORT_ORDERS` `_material_out` `_task_out` `delete_breakdown` `breakdown_clip` | 素材库 来源字段 封面 拆解阶段 拆解结果删除 片段读取 | REQ-001 REQ-013 REQ-018 REQ-037 REQ-038 REQ-039 |
| `backend/app/routers/tools.py` | 工具管理；拒绝评论绑定/启用/探测，历史读取与停用保留；`GET /tools/logs` 读取调用日志 | `ToolCreate` `ToolUpdate` `ToolConfigIn` `_tool_out` `_validate_binding` `list_tool_logs` | 工具管理 渠道绑定 内容类型 调用日志 | REQ-001 REQ-008 REQ-012 REQ-020 REQ-036 |
| `backend/app/routers/collect.py` | 批次创建、列表、详情；暂停/继续与 worker 共用单批控制锁，刷新旧会话防覆盖计数；诊断白名单排除内部检查点和模型密文，旧数据 null；评论工具建批与评论批次续采在落库/启动线程前返回 400；失败批次删除连带清理任务与审核项、保留已入库素材 | `BATCH_STATUSES` `BatchIn` `_channel_out` `diagnostics_out` `batch_out` `default_conds` `launch_batch` `collect_schema` `create_batch` `list_batches` `batch_detail` `pause_batch` `resume_batch` `delete_batch` | 采集向导 查询条件 批次 诊断 暂停继续 评论拒绝 批次删除 | REQ-008 REQ-013 BUG-007 REQ-020 REQ-021 |
| `backend/app/routers/presets.py` | 条件预设；新增/改为评论及历史评论执行拒绝，工具必须与 scope 一致、不跨类型回退；REQ-025 起 `filters.limit` 存每次采集条数（1–200，新建缺省 20），执行时作为批次条数上限且不写入批次 `filters` | `SCOPES` `FILTER_KEYS` `DEFAULT_LIMIT` `PresetIn` `preset_out` `_filter_out` `_limit_out` `_stored_limit` `_create_filters` `_check_channels` `_pick_tool` `list_presets` `create_preset` `update_preset` `delete_preset` `run_preset` | 条件预设 预设执行 每次采集条数 | REQ-013 REQ-020 REQ-025 |
| `backend/app/routers/review.py` | 采集审核；六类写入口统一升序锁定审核项并刷新旧对象；批量 ID 去重与单事务提交；入库不再校验人审状态，确认入库即记人工通过；批量硬删除并保护已入库项；列表只返回待审批入库项，计数收敛为四项；REQ-026 起列表显示前再比对素材库，与素材库同渠道同链接的项不返回，计数与分页同步 | `STATUS_VALUES` `HUMAN_VALUES` `FINAL_BY_HUMAN` `COUNT_KEYS` `HumanIn` `BatchHumanIn` `OverrideIn` `IngestIn` `DeleteIn` `item_out` `_matches` `_in_status` `_awaiting_approval` `_not_in_materials` `_lock_items` `_get_item` `_editable` `_apply_human` `_model_distribution` `list_items` `get_item` `update_human` `batch_human` `rerun_ai` `override_ai` `ingest` `delete_items` | 审核队列 人工复筛 AI 重跑 AI 改判 直接入库 硬删除 待审批入库 素材库去重 行锁 计数 | REQ-013 REQ-018 REQ-023 REQ-024 BUG-008 REQ-026 |
| `backend/app/routers/models.py` | 模型管理：列表、新增、修改、启用、删除（启用中与最后一个模型不可删）、真实连通性测试；AI 初筛全局系统提示词读写（与启用切换互不影响） | `ModelCreate` `ModelEdit` `ScreenPromptIn` `_mask_key` `_check_kind` `_apply_params` `_screen_prompt_out` `get_screen_prompt` `update_screen_prompt` | 模型管理、系统提示词 | REQ-001 REQ-004 REQ-005 REQ-006 REQ-009 REQ-010 REQ-022 |
| `backend/app/routers/api_keys.py` | API Key 管理与对外接口清单 | `OPEN_ENDPOINTS` `SCOPES` `_parse_rate_limit` | 开放 API Key | REQ-001 |
| `backend/app/routers/open_api.py` | 对外开放接口 | `require_open_key` `_charge` `_guard` | 对外接口 scope 限流 | REQ-001 |
| `backend/app/routers/users.py` | 用户与角色：列表、添加、修改、删除、改角色、启用停用 | `ONLINE_WINDOW_MINUTES` `_check_email` | 用户 权限 | REQ-001 REQ-002 |
| `backend/app/routers/keywords.py` | 关键词与分类的增删改查、列表分页、按分类（含下级）筛选、应用层模糊匹配、分类树深度优先排序与完整路径、同父重名与成环校验、删除引用校验、采集关键词联想 | `KeywordIn` `CategoryIn` `KEYWORD_MAX_LEN` `CATEGORY_MAX_LEN` `DEFAULT_SIZE` `MAX_SIZE` `SUGGEST_LIMIT` `MAX_SUGGEST` `_tree` `_descendants` `_category_items` `_keyword_out` `_matches` `suggest_keywords` `list_keywords` `create_keyword` `update_keyword` `delete_keyword` `list_categories` `create_category` `update_category` `delete_category` | 关键词 分类树 模糊查询 联想 成环校验 删除引用 | REQ-033 |
| `backend/app/seed.py` | 初始化入口，按顺序调用 `app/seeds/` | `run_seed` | 初始化 | REQ-001 |
| `backend/app/seeds/users.py` `backend/app/seeds/platforms.py` `backend/app/seeds/tools.py` | 各域初始化数据，每模块导出 `run(db)`，只写不提交；只初始化角色与 1 个超级管理员、9 个渠道、6 条渠道工具；不删除存量记录；超管初始口令取自 `SEED_ADMIN_PASSWORD`，缺失且需要新建管理员时报错 | `run` `PLATFORMS` `CHANNEL_TOOLS` | 初始化数据 | REQ-001 REQ-002 REQ-007 REQ-008 REQ-015 |
| `backend/tests/conftest.py` | 内存库、随机模型加密密钥、假 TikHub 密钥、禁后台线程、HTTPTransport 与非回环 socket 网络拦截；回环 socket 留给 Windows asyncio | `_block_external_network` `_no_background_worker` | 测试 夹具 离线隔离 | REQ-001 REQ-005 BUG-007 |
| `backend/tests/test_match_rules.py` | 匹配规则单元测试：上限与格式校验、空词条与空规则丢弃、忽略大小写与空白、标题/正文命中、规则为空不过滤 | `test_normalize_rules_*` `test_rules_hit_*` | 匹配规则 回归 | REQ-032 |
| `backend/tests/test_keywords.py` | 关键词库用例：权限、分类树与统计、名称与成环校验、删除引用、关键词 CRUD 与唯一、列表筛选分页、联想 | `test_*` | 关键词库 回归 | REQ-033 |
| `backend/tests/test_call_log.py` | 工具调用日志用例：网关与 TikHub 成功/失败写入、上游报错与凭据不入库、写日志失败不影响主流程、保留 2000 条、查询接口权限与筛选 | `test_*` | 调用日志 回归 | REQ-036 |
| `backend/tests/test_collector_stability.py` | 134实例：F01–F05、六渠道异常/分页、能力拒绝、历史评论工具建批与评论批次续采 400；7个可选系统Temp真实响应离线回放实例 | `test_zhihu_server_offset_session_ad_and_thumbnail` `test_stalled_cursor_reaches_existing_worker_diagnostic` `test_channel_parse_error_reaches_existing_worker_terminal_state` `test_saved_real_success_pages_offline` `test_saved_real_xhs_failures_not_success_or_retry` `test_historical_comment_tool_cannot_create_batch` `test_historical_comment_batch_cannot_resume` | 回归 解析 分页 评论拒绝 离线回放 | REQ-020 |
| `backend/tests/test_worker_stability.py` | 已预登记的 worker 专项测试，27 实例；临时 SQLite 多连接/真实线程、唯一键保存点、异常回滚、加密快照与历史边界 | `test_active_worker_quick_pause_and_concurrent_resume` `test_resume_after_worker_observed_pause_is_handed_off` `test_two_batches_collect_same_url_without_stalling` `test_real_unique_conflict_rolls_back_savepoint_only` `test_unexpected_error_rolls_back_and_records_terminal_state` `test_resume_pins_encrypted_model_prompt_credentials_and_params` `test_unusable_snapshot_fails_without_fetch_or_model_switch` | 并发 暂停 去重 异常 模型快照 | REQ-020 |
| `backend/tests/demo_data.py` | 测试专用夹具数据：非超管成员、标签、素材、模型、API Key，只进测试库，不进生产库；模型密钥加密写入，不含向量模型 | `seed_demo_data` `ACTIVE_KEY` `REVOKED_KEY` | 测试 夹具数据 | REQ-001 REQ-002 REQ-005 REQ-006 |
| `backend/tests/test_auth.py` `backend/tests/test_users.py` `backend/tests/test_tools.py` `backend/tests/test_models.py` `backend/tests/test_materials.py` `backend/tests/test_dashboard.py` `backend/tests/test_meta.py` `backend/tests/test_api_keys.py` `backend/tests/test_open_api.py` `backend/tests/test_collect.py` `backend/tests/test_presets.py` `backend/tests/test_review.py` `backend/tests/test_worker.py` | 各域用例，共 245 条；REQ-014 补两渠道解析分页；REQ-015 更新种子集合与移除渠道拒绝断言、合成目录数值区间和未知解析器回归 | `test_recovered_channel_batch_pages_and_deduplicates` `test_recovered_tool_probes_send_defaults_without_changing_config` `test_schema_supports_generic_number_range` `test_generic_number_range_validation_and_params` `test_generic_number_range_rejects_invalid_values` | 测试 | REQ-001 REQ-002 REQ-004 REQ-005 REQ-006 REQ-008 REQ-009 REQ-013 REQ-014 REQ-015 |

BUG-007 在 `backend/tests/test_worker.py`、`backend/tests/test_collect.py` 新增 51 个实例，当时全量 296 passed、2 warnings（既有弃用）、124.45 秒；上表 245 条为 REQ-015 历史基线，最新 REQ-018 结果为 337 passed。关键新测试：`test_douyin_noncontent_page_continues_and_records_counts`、`test_cursor_stalled_and_cycles_stop_before_repeated_request`、`test_page_budget_is_bounded_and_not_success`、`test_pause_resume_keeps_counters_and_remaining_budget`、`test_pause_during_screening_does_not_finalize_or_refetch`、`test_diagnostics_contract_matches_list_detail_and_pause`、`test_historical_batch_has_no_fabricated_diagnostics`、`test_diagnostics_column_mysql_ddl_is_nullable_json`。没有新增测试文件、依赖或代码注释。

入参与出参的 Pydantic 模型内联在各路由文件，未建 `backend/app/schemas/`。

REQ-017 修改 `backend/app/routers/collect.py` 的 `BatchIn.limit` 缺省为 100，保留正整数校验，不增加 200 硬限制；不修改 `launch_batch`、表模型、预设接口或历史数据。`backend/tests/test_collect.py` 新增 `test_create_batch_limit_default_and_advisory`（5 实例）、`test_create_batch_default_keeps_existing_batch`、`test_create_batch_limit_keeps_positive_integer_validation`（3 实例）；`backend/tests/test_presets.py` 新增 `test_run_preset_keeps_default_and_maximum_limit`。当时全量 306 passed、2 条既有 warnings、171.67 秒；296 条为 BUG-007 历史基线。该轮自动验证隔离于内存库且禁止外网与后台线程，未操作生产服务；最新结果见 REQ-018。

## REQ-018 后端实施与验证

- 后端代理当时实施范围：只修改 `backend/app/routers/materials.py`、`backend/app/routers/review.py`、`backend/tests/test_materials.py`、`backend/tests/test_review.py`，只回写 `doc/tech/api.md` 与本文档；不改前端、本需求、INDEX、_index、reuse，无新文件、依赖、代码注释、表结构或历史数据变更，不提交 Git。本次为主流程验收事实的 doc 同步，不重复上述实施。
- 封面契约：内部素材列表/详情/新建/收藏响应新增 `coverUrl`，原样返回既有列；缺失为 null，空串保持空串，数字 `cover` 不变；补录入参和对外 `/open/v1` 不变。图片安全校验和属性转义由展示端执行，不在后端下载或验证第三方图片。
- 入库健壮性：`_lock_items` 按去重 ID 升序逐条主键 `FOR UPDATE` 并 `populate_existing`；入库、单条/批量人审、AI 重跑及 AI 改判共用。锁定后再作人审/已入库校验，批量按首次出现顺序处理，每 ID 只计一次；保持整体校验失败零写入、来源/标签/备注/封面复制、唯一键及幂等跳过，AI 不通过但人工通过仍可入库。入库的人审前置校验已由 REQ-023 取消（只剩 id 存在性校验），本段其余锁与幂等规则不变。
- 新增 31 个实例：`test_materials.py` 4 个封面列表/详情/收藏矩阵；`test_review.py` 27 个全链路、AI 四状态、混合拒绝、重复/混合入库、已有素材保护、权限、不可修改、flush 后失败回滚/重试、锁语句及会话刷新实例。关键定位：`test_review_approval_ingest_preserves_cover_and_ai`、`test_ingest_mixed_invalid_batch_writes_nothing`、`test_ingest_rollback_after_flush_and_retry`、`test_write_routes_lock_unique_ids_in_order_with_mysql_for_update`、`test_locked_item_refreshes_identity_map_before_validation`。
- 实际验证：2026-12-16 定向 57 passed、1 既有 warning、27.68s；全量 337 passed、2 既有 warnings、191.51s，306 条为 REQ-017 历史基线。警告为 Starlette/httpx 与已有 `datetime.utcnow()` 弃用，编辑器诊断为空。
- 验证命令：设置 `PYTHONDONTWRITEBYTECODE=1`，用 `D:/python/venvs/glint/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider --tb=short`；定向命令将目录换为 `backend/tests/test_materials.py backend/tests/test_review.py`。复用现有夹具覆盖内存 SQLite、阻断外网和后台线程，无收费请求或生产服务操作。
- 并发证据边界：五类路由实际执行时捕获锁定查询，用 MySQL 方言验证主键 `FOR UPDATE`、ID 去重升序与刷新选项；在 SQLite 顺序执行验证幂等、事务回滚和旧对象刷新。没有真实 MySQL 多连接并发、锁等待或死锁证据；SQLite 不提供该行锁语义，不能冒充生产并发验证。AI 重跑持锁期间可能等待模型调用；未新增死锁重试、未修改 worker 写协议，不宣称所有写入者串行化。
- 主流程真实端到端已执行：实际后端副本与独立 SQLite 运行于 8139，外网与收费/AI 入口阻断；批次 18000、审核项 18001/18002 为合成夹具。浏览器保存 18001 人审并真实入库后，素材总数 1，coverUrl、标签/备注、来源 reviewItemId=18001/batchId=18000、互动数 180/18/9 保留；串行重复 POST 返回 ingested=0、已入库跳过，总数仍 1。不是内存合成 API，也不是生产写入或并发竞争证明。
- 主流程运行与生产只读事实：确认无 running 批次后已重启 8000（命令 bixweafmnb、当时进程 26140），无迁移、无自动采集、无生产审核/素材写入；20 条审核行入库入口与真实封面、现有素材封面只读联调完成。主流程已停止 8139、关闭浏览器空间 31，收尾保留 8000，临时 SQLite 仅留系统 Temp。本次仅据 `C:/Users/admin/AppData/Local/Temp/glint-req018-live-1216/verification-notes.md` 回写 doc，不重新操作服务或数据库。

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-16 | 后端实现、测试与限定文档回写 | 上述 4 个后端文件、`doc/tech/api.md`、`doc/structure/backend.md` | 补素材封面出参、审核写入有序锁与去重，新增 31 实例，全量 337 passed；保留生产并发未测边界 | REQ-018 |
| 2026-12-16 | 主流程验收事实回写 | 本文档与 API、需求及索引文档 | 补独立 SQLite 真实保存/入库/素材查询、串行幂等及生产只读和服务收尾事实；与代理自动测试分开，本次仅改 doc | REQ-018 |

## 协作约定

REQ-020 解析专项预登记（2026-12-16）：新增 `backend/tests/test_collector_stability.py`，覆盖系统 Temp 基线报告 F01–F05 的脱敏最小结构、六渠道异常/分页及工具/预设能力拒绝；真实响应仅在系统 Temp 离线回放，不复制到仓库。本分工只改 collector/search_catalog、必要 tools/presets 与测试；既有 test_worker.py 仅同步被新契约替代的解析断言，不改 worker 专项测试。禁真实调用、不改 worker/collect 路由/前端/INDEX/_index/reuse；历史评论工具直接建批入口的缺口由主流程协调。

解析专项收尾：全量496 passed/1既有warning/210.41s，无跳过，包含132个新增实例；证据路径通过 GLINT_STABILITY_EVIDENCE 显式注入，不复制真实响应到仓库。正常空页、显式继续空页、业务失败和停滞分别验证；微信/小红书/知乎重复位置交现有 worker 判 cursor_stalled，B站错误页码与畸形位置报 parse_error。只修改表列四个应用文件、新测试与三个旧测试的过期断言；无DDL/收费/生产操作。历史评论工具直接建批/旧评论批次执行守卫、前端选项、微博重复内容判停滞仍需主流程协调；完整证据与限制见 REQ-020。（主流程已于同日补齐评论守卫，见本文「REQ-020 主流程汇总」。）

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-16 | 解析修复与全量禁网验证 | collector/search_catalog、tools/presets、解析测试及限定文档 | 真实证据F01–F05与异常分类，新增132实例，全量496 passed；保留能力拒绝的范围外缺口 | REQ-020 |

REQ-020 worker 测试预登记（2026-12-16）：新增 `backend/tests/test_worker_stability.py`，只覆盖单批并发启动/暂停继续交接、跨批 URL 唯一键竞争、异常回滚结单、加密模型与 Prompt 固定及诊断白名单。使用现有禁外网夹具和系统 Temp 独立 SQLite 多连接；不修改共享 `test_worker.py` 的解析测试。实施限于 `worker.py` 与 `collect.py` 暂停继续接口，无新依赖/注释；INDEX、_index、reuse 由主流程汇总，本分工不改。

### REQ-020 worker 已验证结果与交接

- 实际代码变更：`worker.py`、`routers/collect.py`，新增预登记的 `test_worker_stability.py`；只同步本文及 `doc/tech/api.md`，未改 collector/search_catalog/前端/INDEX/_index/reuse/REQ019/模型/配置/已有测试。不提交 Git，不安装依赖，不新增代码注释。REQ-020 全专项仍由主流程汇总，不能把 worker 隔离验证当作六渠道真实验收。
- 单批并发：启动线程前 `_claim_batch` 登记执行者，重复启动只设置继续意图；`_drain_batch` 在旧执行体完成后消费意图并使用新会话检查最新状态，避免同批双执行或旧线程已决定退出时丢失 resume。固定 64 个分片 RLock 保护短数据库阶段；网络/AI 不持锁。暂停/继续刷新会话并与诊断写入、条目落库和结单互斥。结单重新汇总持久化关键词停止原因，修复 AI 调用中快速暂停继续后原因残留 null。
- 去重与异常：既有 URL 查重保留，插入保存点仅吸收 SQLite 对应双列唯一冲突或 MySQL 1062 且命中 `uq_review_platform_url`；非去重约束失败继续抛出。顶层异常回滚未提交项/计数，按已提交审核项数写 failed/partial_done、worker_error、完成时间，错误文案不含原始异常。已计费 AI 若结果写入失败，不自动重试；该项保留 pending 供人工处理。数据库持续不可写、进程强杀不保证留痕，未实现崩溃恢复。
- 模型固定：首次执行前加密完整配置与不可用原因，保存到 diagnostics 内部 `_modelSnapshot`；续采只解密快照，不重新读取启用模型。完整配置包括模型 ID/名称/供应商/地址/模型标识/凭据/Prompt/参数，明文只在内存。无模型的首次结果也固定。历史已执行任务缺快照、密钥改变或密文损坏时零新上游请求，明确 model_snapshot_error；已采项保留，不猜测历史模型。API 白名单不输出内部密文或凭据。
- 迁移边界：无新增表/列/DDL、无历史回填，依赖 BUG-007 已有的 diagnostics JSON 列；不重复旧迁移。保留原 MODEL_KEY_SECRET 才能续采已有快照；如需更换密钥，需主流程另行设计重加密迁移。本分工未接触生产配置/数据库/服务；部署需主流程在无活跃任务时协调重载，勿在旧线程仍运行时热替换进程锁。多进程/多实例不获保证，工具 concurrency/limit 配置仍非执行限流器，未扩大审核路由锁协议。
- 真实隔离证据：27 个专项实例通过（28.22s、1 条既有 Starlette/httpx 警告）；文件 SQLite 多连接与 Event/Barrier 确定性真实线程覆盖在途采集/AI、并发四次 resume 仅一次接受、旧线程退出窗口、暂停与结单竞争、剩余预算 1/2、不同批次同 URL；另强制漏查后触发真实 SQLite UNIQUE 异常，验证外层计数保留、后续插入仍可提交。MySQL 错误码分类为模拟，不是生产 MySQL 竞争/死锁验证。
- 异常与安全测试：采集/解析/第二条插入 flush 后/AI/提交前抛异常，验证已提交记录保留、未提交回滚、计数一致、终态且无秘密文本；模型快照覆盖采集暂停/初筛暂停、首次无模型、损坏/缺失/换密钥/无法加密与历史已有项、详情白名单。测试曾发现并修复终态原因被 resume 清空的问题；早期测试夹具缺必填字段及异常类型使用错误已修正，不计作最终通过。
- 最终全量：`D:/python/venvs/glint/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider --tb=short`，`PYTHONDONTWRITEBYTECODE=1`，**364 passed、2 既有 warnings、181.96s**；相对原 337 项新增 27 项。5 个关键并发实例另连续运行 3 轮，均 5 passed（4.52s/4.66s/4.29s）。现有 HTTPTransport/socket 禁外网夹具未改；新测试仅局部启用受控线程并等待结束，数据库写入限系统 Temp；收费调用 0，生产操作 0。
- 收尾检查：文档检查输出 `OK: docs and disk are consistent.`；三个 Python 文件 AST 语法通过，tokenize 核对 worker/新测试零注释、collect 仅保留原有一条注释；编辑器诊断为空。INDEX/_index/reuse 与 REQ-020 总体验收状态留给主流程协调，不因本分工测试通过标记全专项完成。

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-16 | worker 实现、预登记测试与隔离验证 | `worker.py`、`routers/collect.py`、`test_worker_stability.py`；本文与 API 文档 | 并发暂停继续、去重冲突、异常终态、加密模型固定；新增 27 实例，全量 364 passed，无 DDL/收费/生产操作 | REQ-020 |

## REQ-020 主流程汇总（2026-12-16）

- 主流程代码变更：`core/screening.py`（截断抢救与按需加倍重试一次，新增 `MAX_TOKEN_RETRY_CAP` 与私有函数）、`routers/collect.py`（评论工具建批、评论批次续采 400 守卫）、`tests/test_worker.py`（3 条截断用例）、`tests/test_collector_stability.py`（2 条评论守卫用例）。无新增依赖、代码注释、DDL 或历史数据变更，未提交 Git。
- 全量回归（改动之后执行）：501 passed、1 条既有 Starlette/httpx warning、289.30s，无跳过；`test_collector_stability.py` 134 实例、`test_worker.py` 104 实例。
- 真实复测 13 次与隔离 SQLite 端到端 5 渠道的证据在系统 Temp `glint-retest-20261216/` 与 `glint-e2e-20261216/`；小红书真实请求 HTTP 400 未解决，未做小红书端到端。
- 生产 8000 已在无活跃任务时重启加载最新代码，隔离服务已停止；生产仅只读浏览，未写生产业务数据。
- 未验证：生产 MySQL 多连接并发、多进程/多实例部署、崩溃恢复；六渠道自然耗尽。

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-16 | 主流程修复、真实复测与端到端汇总 | `screening.py`、`routers/collect.py`、两个测试文件及本文档 | AI 截断抢救/重试、评论入口守卫；真实 TikHub 复测 13 次 + 端到端 5 次、真实 AI 6 次；全量 501 passed | REQ-020 |

## REQ-021 失败批次删除汇总（2026-12-16）

- 代码变更：`backend/app/routers/collect.py` 新增 `DELETE /collect/batches/{batch_id}`（`delete_batch`），`backend/tests/test_collect.py` 新增 7 个实例（failed 连带删除与素材保留、running/paused/done/partial_done 四态 400 且数据不变、不存在 404、401/403）。无新增依赖、代码注释、DDL 或历史数据变更，未提交 Git。
- 规则与顺序：`require_perm("collect.run")`，进入 `batch_guard(batch_id)` 后 `db.rollback()` 再 `populate_existing` 读取；不存在 404，非 `failed` 400「只有失败的批次可以删除」。同一事务内按 `batch_id` 删除全部 `collect_jobs` → 全部 `review_items` → 批次行，返回 `ok({"id", "deletedJobs", "deletedReviewItems"}, "批次已删除")`。
- 边界：表间无数据库外键，删除必须显式按 `batch_id` 清理；`materials` 不删除，已入库素材的 `review_item_id` / `source_batch_id` 指向已删除记录（用户确认的删除范围）。暂停/继续/列表/详情与评论守卫语义不变。
- 验证：定向 `test_collect.py` 52 passed；全量 508 passed、1 条既有 Starlette/httpx warning、246.51s（501 为 REQ-020 基线）。隔离浏览器验证使用系统 Temp 独立 SQLite 与本地假上游，未调用真实 TikHub/AI、未写生产数据。
- 未验证：生产 MySQL 删除事务与并发（隔离环境为 SQLite 单进程）；生产 8000 需在无活跃批次时重载后才会提供该接口。

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-16 | 失败批次删除接口与隔离验证 | `routers/collect.py`、`tests/test_collect.py`、本文与 API 文档 | 采集批次可删除失败批次，连带删除任务与审核项、保留素材；全量 508 passed | REQ-021 |

| 项 | 约定 |
|----|------|
| 路由注册 | `app/main.py` 一次性注册全部 13 个路由文件；各域只改自己的路由文件，不改 `main.py` |
| 初始化数据 | 每个域只改 `app/seeds/<域>.py`；`app/seed.py` 只按顺序调用，不放具体数据；只初始化 `roles`、`users`、`platforms`、`tools`，`materials`、`tags`、`models`、`api_keys` 只建表不初始化数据 |
| 表模型 | 统一放 `app/models/`，不新增同类表模型文件 |
| 入参与出参 | Pydantic 模型内联在各自路由文件，不建 `app/schemas/` |
| 测试库 | `backend/tests/conftest.py` 用 `DATABASE_URL=sqlite+pysqlite:///:memory:`、进程内随机 `MODEL_KEY_SECRET` 与运行时随机 `SEED_ADMIN_PASSWORD` 覆盖；表模型不得使用 MySQL 专有类型 |
| 生产库 | MySQL 8.0，库名 `glint`，连接串来自环境变量 `DATABASE_URL` |
| 建表 | 首期用 `Base.metadata.create_all`，不引入 Alembic；列类型变更需手工 `ALTER TABLE`（REQ-005 已把 `models.api_key` 改为 `text`，REQ-008 已新增 `tools.content_type`，REQ-013 已新增 `collect_presets`、`collect_jobs`、`review_items` 并扩展 `collect_batches` 与 `materials`；REQ-033 新增 `keyword_categories`、`keywords` 两张表，由服务重启时 `create_all` 创建） |
| 静态托管 | `app/main.py` 把项目根 `index.html` 与 `assets/` 挂到 `/` 与 `/assets` |
| 注释锚点 | 关键约束处写 `# @doc REQ-001` 或 `# @doc ADR-001` |

BUG-007 分阶段执行：后端代理负责隔离测试与指定文档；主代理已于 2026-12-16 完成生产只读核对、停服备份、`ALTER TABLE collect_jobs ADD COLUMN diagnostics JSON NULL`、历史数据不变核对、端口 8000 服务重启及生产列表/详情验证，并统一同步 INDEX、_index、reuse。迁移后 4 条旧 jobs 除新增 diagnostics=NULL 外逐行不变，批次 4 全字段不变；未重跑历史批次、未提高默认 20 页预算、未调用收费上游或 LLM。新任务诊断写入和分页继续由隔离自动测试验证，未创建生产验证批次；详见 BUG-007 与 `doc/tech/database.md`。

## REQ-022 AI 初筛全局系统提示词汇总（2026-12-18）

- `app/models/screen_setting.py`：新增 `ScreenSetting`（表 `screen_settings`，`id` 自增主键、`system_prompt` 可空），已在 `app/models/__init__.py` 导出；表由启动 `create_all` 创建。
- `app/core/screening.py`：新增 `MAX_PROMPT_CHARS = 16000`、`screen_prompt_row()`、`load_screen_prompt()`、`save_screen_prompt()`；`load_model_config()` 只校验启用模型与密钥，提示词改取全局配置；`DEFAULT_PROMPT` 改写为五类规则、命中任一即不通过，评论判断仅在输入含评论内容时进行。
- `app/routers/models.py`：新增 `ScreenPromptIn`、`_screen_prompt_out()` 与 `GET/PUT /models/screen-prompt`（声明在 `/models/{model_id}` 之前，权限 `tools.manage`）；模型上的 `systemPrompt` 字段保留出入参但不再影响初筛。
- 测试：`tests/test_models.py` 新增默认提示词、与切换模型互不影响、空白恢复默认、超长 400、鉴权与权限用例；`tests/test_worker.py` 新增内置五类规则、回落与优先级、与启用模型解耦用例。
- 验证：定向 142 passed、全量 509 passed、7 skipped；隔离 SQLite 8139 端到端；生产 8000 只读核对（OpenAPI 含两个新接口、无 token 401、`screen_settings` 0 行、批次与审核项计数不变）。未调用真实 TikHub/AI，未在生产写入提示词。

## REQ-023 直接入库与 BUG-008 计数汇总（2026-12-22）

- `app/routers/review.py` 的 `ingest()`：去掉「人工复筛未通过，不能入库」分支，只保留 id 不存在时整批 400（原因「审核项不存在」）且一条都不写；确认入库时调用 `_apply_human(item, "ok", list(item.human_tags or []), item.human_note, user)` 并置 `final_status="library"`，人审记为通过并写审核人与时间，`ai_status` 不是 `pass` 时置 `human_ai_override=1`，已保存的标签与备注按原值沿用。`batch_human` 与 `update_human` 的 `ok` 取值未改，接口继续可用。
- `COUNT_KEYS` 与 `list_items()` 计数循环补 `human_drop`、`dropped`（已被 REQ-024 收敛掉，当前只保留 `all`、`ai_pass`、`ai_fail`、`ai_timeout`）。
- 测试：`tests/test_review.py` 新增 `test_ingest_marks_human_pass_without_prior_approval`（待审核、已丢弃 × AI `pass`/`fail`/`timeout` 参数化）；`test_ingest_mixed_invalid_batch_writes_nothing` 改为只测不存在 id；counts 断言补两个新键（现为四项）；删除 `test_ingest_requires_only_human_approval`。
- 验证：定向 `tests/test_review.py` 39 passed；全量 509 passed、7 skipped、1 warning、210.18s。无表结构、依赖或新增代码注释变更（沿用 `@doc` 锚点），未提交 Git；生产未写入、未调用真实 TikHub/AI。

## REQ-024 审核项硬删除与待审批列表范围（2026-12-22）

- `app/routers/review.py` 新增 `DeleteIn` 与 `delete_items()`：权限 `library.write`，空 `ids` 返回 400「请选择要删除的审核项」，ID 去重后经 `_lock_items` 按主键升序加写锁；不存在的项跳过写「审核项不存在」，`final_status="library"` 或已有 `materials.review_item_id` 指向的项跳过写「已入库，不能删除」，其余硬删除 `review_items` 行后统一提交；不改 `collect_batches.collected`。
- 列表范围：新增 `_awaiting_approval()`，`list_items()` 只保留「未入库且人审状态不是 `ok`、不是 `drop`」的项；`STATUS_VALUES` 与 `COUNT_KEYS` 收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout`，其余取值返回 400；`_in_status()` 只按 `ai_status` 筛选。`HUMAN_VALUES`、`FINAL_BY_HUMAN`、`update_human` 与 `batch_human` 保持不变，接口继续可用，前端不再调用 `batch_human`。
- 测试：`tests/test_review.py` 的列表用例重写为 7 条数据并断言 `total`、四项 `counts` 与隐藏项；权限用例补 viewer 删除 403；写锁用例加入 `delete`；新增 `test_delete_items_hard_deletes_and_protects_library`、`test_delete_items_validates_input_and_is_idempotent`、`test_list_hides_item_after_ingest`。
- 验证：定向 `tests/test_review.py` 43 passed；全量 513 passed、7 skipped、1 warning、222.20s；隔离实例 8139 浏览器验收通过。无表结构、依赖或新增代码注释变更（沿用 `@doc` 锚点），未提交 Git；生产未写入、未调用真实 TikHub/AI。

## REQ-025 预设每次采集条数汇总（2026-12-22）

- `app/routers/presets.py`：`FILTER_KEYS` 由 7 键增至 8 键（新增 `limit`），`PresetIn` 新增可选 `limit: int | None`；新增 `_limit_out()`（出参与入参共用 1–200 整数校验，非法值 400「每次采集条数必须为 1–200 的整数」）、`_stored_limit()`（非整数或越界回落 `DEFAULT_LIMIT = 20`）、`_create_filters()`（取已传 filter 键并写入条数，未传落 20）；`_filter_out()` 对 `limit` 键走 `_limit_out()`，所以历史预设出参的 `limit` 也是 20。
- 存储：条数存既有 `collect_presets.filters` JSON 的新键 `limit`，不改表结构、不迁移历史数据；`update_preset()` 在 `filter` 被整体替换且未传 `limit` 时写入已存条数（历史预设回落 20），显式传入仍按 1–200 校验。
- 执行：`run_preset()` 的 `limit` 改为 `Query(None, ge=1, le=MAX_LIMIT)` 可选；未传取预设条数，历史预设回落 20，显式传入覆盖预设值，越界仍 422；执行时先 `filters.pop("limit")` 再交给 `launch_batch`，条数只成为批次 `total`，不写入批次出参 `filters` 与 `collect_batches.filters` 列。
- 测试：`tests/test_presets.py` 新增 `test_preset_limit_is_saved_and_validated`（120 落库、PUT 改 60、0/201/-5/`null` 均 400 且消息一致、库内仍 60）、`test_run_preset_uses_preset_limit`（未传取预设 88、显式 30 覆盖）、`test_run_preset_falls_back_when_limit_missing`（历史预设 `total` 20、列表 `filter` 无 `limit`）；既有 create/update 断言补 `limit`。
- 验证：定向 `tests/test_presets.py` 13 passed；全量 516 passed、7 skipped、1 既有 warning、236.57s；隔离实例 8139（独立 SQLite）浏览器验收通过，批次 `filters` 列与出参均不含 `limit`。无表结构、依赖或新增代码注释变更，未提交 Git；未写生产数据、未调用真实 TikHub/AI；生产 8000 于 2026-12-22 按用户确认重启加载新版（`/openapi.json` 核对 `PresetIn` 含 `limit`、`run` 的 `limit` 可选），未做带令牌的生产实操验证。

## REQ-026 审核列表与素材库去重汇总（2026-12-22）

- `app/routers/review.py` 新增 `_not_in_materials(stmt)`：对 `select(ReviewItem)` 追加 `NOT (EXISTS (SELECT materials.id FROM materials WHERE materials.platform = review_items.platform AND materials.url = review_items.url))`；`list_items()` 在 `batchId` 过滤之后调用它，关键词筛选、状态筛选、分页、`counts` 与 `modelDistribution` 都在去重后的集合上计算。
- 口径：同渠道 + 同链接，沿用原判定，不引入标题或正文相似度，不做 URL 规范化；只比对素材库同渠道素材，重复内容在采集端直接丢弃、不写入审核项（`core/worker.py` 的 `_insert_item()` 现有行为，本轮只核对不改语义）；列表只隐藏不删数据，入库接口不加重复拦截。
- 测试：`tests/test_review.py` 新增 `test_review_list_hides_items_duplicating_materials`（同渠道同链接不显示、跨渠道同链接仍显示、`materials.url` 为空不隐藏、计数与 `modelDistribution` 合计同步、`status=ai_pass` 过滤后同样为 0、隐藏项仍在库）；`tests/test_worker.py` 新增 `test_run_batch_keeps_item_when_material_is_other_channel`（素材库只有其他渠道同链接时不判重）。
- 存量与验证：生产只读核对 `review_items` 75 条、待审批入库项 18 条、`materials` 6 条，待审批项中与素材库同渠道同链接 0 条，未做任何删除；定向 9 passed，全量 522 passed、7 skipped、1 既有 warning、231.10s；生产 MySQL 直接执行过滤语句待审批 18 → 18；生产 8000 于 2026-12-22 按用户确认重启（重启前批次状态 `done` 8、`failed` 2，无活跃批次；监听进程 25284 启动于 `review.py` 修改之后，`/openapi.json` 200）。无表结构、依赖或新增代码注释变更（沿用 `@doc` 锚点），未提交 Git；未做浏览器验收，未写生产数据、未调用真实 TikHub/AI。

## REQ-032 匹配规则汇总（2026-12-28）

- `app/core/match_rules.py`（新增）：`RULES_KEY = "rules"`、`MAX_RULES = 20`、`MAX_TERMS = 30`、`MAX_TERM_LEN = 30`、`MAX_NAME_LEN = 30`；`normalize_rules(value)` 校验并规范化（去首尾空白、丢弃空词条与没有有效词条的规则，格式错误或超限抛 `ValueError`）；`rules_hit(rules, title, content)` 对标题与正文各自去掉全部空白并 `casefold()` 后做包含匹配，规则为空返回 True。
- `app/core/search_catalog.py`：`validate_conds()` 允许 `rules` 键并用 `normalize_rules()` 校验，规范化后写回结果；其余未知键仍 400；`collector.build_params()` 不认识 `rules`，上游入参不变。
- `app/core/worker.py`：`_collect()` 在 `_passes_filter()` 之后、`_insert_item()` 之前判定规则，未命中计入 `ruleMissed`；`_new_diagnostics()` 仅在批次 `conds.rules` 非空时把 `ruleMissed` 加入计数键；`_count()` 改为容错累加，历史诊断缺键不报错。
- `app/routers/presets.py`：`PresetIn.rules: Any = None`（不靠 Pydantic 拦类型，统一 400）、新增 `_rules_out()`；`_create_filters()` 传入且非空才落 `filters.rules`；`update_preset()` 显式传 `rules` 整体替换（空即清空），未传保留已存规则；`run_preset()` 先 `filters.pop("rules")` 再放进 `default_conds()` 的 `rules` 键交 `validate_conds()`，批次 `conds.rules` 有规则、`collect_batches.filters` 列不含 `rules`。
- 前端：新增 `assets/js/rules.js`（在 `collect.js` 之前引入），`collect.js` 在查询条件面板加规则区块并在 `conds.rules` 提交、重置时清空；`review.js` 预设弹窗加规则区块、卡片显示「匹配规则 N 条」、执行弹窗只读展示、`presetSave()` 带 `rules`；`assets/styles.css` 追加 `.rules-box` `.rule-card` `.rule-terms` `.rule-chip` 等样式。
- 测试：新增 `tests/test_match_rules.py`（9 项）；`tests/test_collect.py` 增 2 项（规则落库、非法规则 400）；`tests/test_presets.py` 增 1 项（保存、校验、执行移入 `conds`、保留与清空）；`tests/test_worker.py` 增 2 项（规则过滤与 `ruleMissed`、无规则批次无该键），用例采集条数均为 1。
- 验证：定向 192 passed；全量 604 passed、7 skipped、1 既有 warning、256.41s；`node --check` 三个脚本通过。生产 8000 已于 2026-12-28 重启，`/openapi.json` 200 且 `PresetIn` 含 `rules`。浏览器实测（用户授权用种子管理员账号登录）：`#/collect` 与 `#/presets` 新建弹窗的规则区块可增删规则与词条、空词条提示、名称保持、`conds.rules` 提交内容正确；未保存预设、未发起批次、未调用真实 TikHub/AI。

## REQ-033 关键词库汇总（2026-12-28）

- `app/models/keyword.py`（新增）：`KeywordCategory`（表 `keyword_categories`：`id` 自增主键、`name` `String(30)` 非空、`parent_id` 可空并建索引、`created_at`，唯一约束 `uq_keyword_categories_parent_name` 覆盖 `(parent_id, name)`）与 `Keyword`（表 `keywords`：`id` 自增主键、`keyword` `String(50)` 非空、`category_id` 非空并建索引、`created_at`，唯一约束 `uq_keywords_category_keyword` 覆盖 `(category_id, keyword)`）；表间无数据库外键，由应用层校验。两张表都在 `app/models/__init__.py` 导出，由启动 `create_all` 创建。
- `app/routers/keywords.py`（新增，9 个接口，`api.md` 第 10 节）：读用 `require_perm("collect.view")`、写用 `require_perm("collect.run")`，不新增权限点。
  - 关键词：`GET /keywords/suggest`（`q`、`limit` 1–50 缺省 10，输入为空或无匹配返回空列表，按创建时间倒序取前 N 条）、`GET /keywords`（`q`、`categoryId`、`page`、`size` 1–100 缺省 20，返回 `page()` 包络；按 `categoryId` 筛选时包含该分类全部下级，分类不存在返回空列表）、`POST /keywords`、`PUT /keywords/{id}`（只覆盖传入字段，落库前重新校验唯一）、`DELETE /keywords/{id}`。
  - 分类：`GET /keyword-categories`（不分页，按层级深度优先排序，出参带 `depth`、`path`、`childCount`、`keywordCount`）、`POST /keyword-categories`（不传 `parentId` 或传 null 为顶级）、`PUT /keyword-categories/{id}`（传入 `parentId` 即替换，能把顶级改回顶级；挂到自己或自己的下级返回 400）、`DELETE /keyword-categories/{id}`（有下级分类或有关键词返回 400）。
  - 校验与匹配：`KEYWORD_MAX_LEN = 50`、`CATEGORY_MAX_LEN = 30`，名称与关键词去首尾空白后不能为空；同父分类下分类名唯一、同分类下关键词唯一；模糊匹配在应用层对 `fold_text()` 折叠后的文本做包含匹配，忽略大小写与空白。
- `app/core/match_rules.py`：把私有折叠函数改为公开 `fold_text(value)`，规则命中与关键词查询共用，规则行为不变。
- `app/main.py`：import 并注册 `keywords` 路由（`/api/v1` 前缀），路由文件数 12 → 13。
- 测试：新增 `tests/test_keywords.py`；验证为定向 `test_keywords.py` + `test_match_rules.py` 14 passed、全量 611 passed、7 skipped。生产 8000 已于 2026-12-28 重启：两张表由 `create_all` 建出并复核 DDL，浏览器验收 13 项全部通过，验收数据已删除（两表 0 行）；未发起真实采集、未调用 TikHub/AI。