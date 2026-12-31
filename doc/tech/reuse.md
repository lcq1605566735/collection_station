# GLINT 拾光采集台 复用清单

最后更新：2026-12-31

新增同类实现前必须先查本表。表内已有的能力禁止重复造轮子，确需新建时在决策记录中说明理由。

## 样式与资源

| 路径 | 能力 | 用法 | 限制 | 关联 ID |
|------|------|------|------|---------|
| `assets/styles.css` | 设计变量：颜色、圆角、阴影、字体 | `var(--paper)` `var(--ink)` `var(--terra)` `var(--r)` `var(--mono)` | 新增颜色先加变量，不写裸色值；REQ-028 起变量名沿用旧命名，取值换为浅灰底白色卡片与红色强调（`--paper` `#f5f5f7`、`--surface` `#ffffff`、`--terra` `#ff2442`） | REQ-028 |
| `assets/styles.css` | `.table-wrap` 表格横向滚动容器 | `<div class="table-wrap"><table class="tbl">` | 去边框时用内联 style 覆盖 | BUG-001 |
| `assets/styles.css` | `table.tbl` 统一表格样式 | `class="tbl"`，`min-width` 用内联 style 指定 | - | - |
| `assets/styles.css` | `.page` 页面容器 | 每个 `<route>View()` 最外层 | 页面内不要再套限宽容器 | BUG-001 |
| `assets/styles.css` | 安全原文入口与互动指标排版 | `.source-link` `.source-actions` `.engagement` `.engagement-detail` | 保留现有字体/配色、tabular-nums、列表 16px、详情窄屏 20px/桌面 24px；旧封面原文覆盖链接已移除，窄屏表格只在容器内滚动 | REQ-016、REQ-018 |
| `assets/styles.css` | 原文与审核分段栏防溢出 | `.url-box`、`#rev-tabs .segmented` | 主代理补原文图标 16px/长链接换行、分段栏 max-width:100%/flex-wrap:wrap；四档视口实测，不等同 200% 缩放验收 | REQ-016 |
| `assets/styles.css` | 完整封面、阅读层、图片缩放与入库说明 | `.media-cover` `.reading-layer` `.source-reader` `.image-viewer` `.image-canvas` `.ingest-action` | contain 完整显示已有封面；放大后双向滚动，不以裁切或渐变替代真实图片 | REQ-018 |
| `assets/styles.css` | 关键词联想下拉浮层与分类层级缩进 | `.kw-wrap` 相对定位容器、`.kw-sug` 绝对定位浮层、`.kw-item` 建议项、`.kw-word`/`.kw-path` 关键词与分类路径、`.cat-indent` 按 `--depth` 缩进 | 浮层用 `hidden` 属性开关，重绘或关闭时清空 `innerHTML`；只挂在新建采集的关键词输入框 | REQ-033 |

## 组件

| 路径 | 能力 | 用法 | 限制 | 关联 ID |
|------|------|------|------|---------|
| `assets/js/core.js` | 弹窗 | `modalShell(title, sub, body, foot, wide)` `openModal()` `closeModal()` | - | - |
| `assets/js/core.js` | 抽屉 | `openDrawer(html)` `closeDrawer()` | - | - |
| `assets/js/core.js` | 轻提示 | `toast(msg, kind)` | - | - |
| `assets/js/core.js` | 图标 | `icon(name, cls)` | 图标名取自 core.js 内置表 | - |
| `assets/js/core.js` | 状态徽标与进度条 | `statusBadge(status)` `progressHtml(b)` | - | - |
| `assets/js/core.js` | 左侧栏导航、顶栏与账号弹层 | `railHtml()` `topbarHtml()` `popoverHtml()` | 导航项为图标 + 文字；窄屏 ≤980px 侧栏收成抽屉（`.shell.rail-open` + `.rail-scrim`），菜单按钮 `data-act="toggle-rail"`；无分组标签 | REQ-029 |
| `assets/js/core.js` | 独立窗口看原文与手动退路 | `sourceLink(value, body, cls, label, mode)` `openSource()` `sourcePopupFeatures()` `sourceFeedback()` | value 可为 URL 或素材/审核对象，body 仅用受信任模板或 esc；默认点击/Enter 在用户手势内同步 `window.open` 一次（`noopener,noreferrer`，尺寸位置是请求参数，浏览器可能纠正），显式 tab 才是手动安全新标签；null 句柄不判定失败、不自动重试，只显示非阻塞提示；不再创建 iframe 或加载计时器 | REQ-016、REQ-018、REQ-019 |
| `assets/js/core.js` | 安全完整封面与图片查看器 | `coverImage()` `coverImageState()` `openImage()` `imageScale()` | HTTP/HTTPS 校验与属性转义，缺图/坏图明确提示；适应窗口、原比例、缩放，上限 400%、下限 min(10%, 适应比例)；不是完整图集采集 | REQ-018 |
| `assets/js/core.js` | 独立阅读栈与弹层收尾 | `openReading()` `closeReading()` `closeTopOverlay()` `syncOverlayState()` `restoreOverlayFocus()` | 动态 reading-root 不覆盖 drawer-root 草稿；Esc 只关顶层并恢复焦点，最后释放滚动锁；路由切换清理开窗提示，无 iframe/计时器 | REQ-018、REQ-019 |
| `assets/js/review.js` | 可见入库入口、合格项筛选与提交锁 | `revIngestButton()` `revIngestable()` `revToolbarHtml()` `revIngestModal()` `H['rev-ingest']` | library.write 可见；REQ-023 起凡未入库项都可入库（不再要求已保存 `human.status=ok`），已入库、提交中、无可入库项时禁用并说明；失败保留选择，成功刷新审核/素材并失效缓存；前端锁不替代后端事务 | REQ-018、REQ-023 |
| `assets/js/review.js` | 删除确认弹窗、顶部结果条与确认按钮焦点 | `revDeletable()` `revDeleteModal()` `revNoticeHtml()` `revPatchNotice()` `revSetNotice()` `revSkipLines()` `revFocusConfirm()` `H['rev-delete-open']` `H['rev-delete-submit']` `H['rev-notice-clear']` | 行内、工具栏批量与抽屉三处删除共用同一个确认框（REQ-024，原批量丢弃弹窗已移除）；无可删项时不弹窗，改写结果条；弹窗预列前 8 条并提示删除后不可恢复、已入库素材不受影响、批次「已采」条数不变，打开后焦点移到确认按钮；提交期间禁用按钮，失败保留弹窗与选择，成功刷新列表与计数；结果条常驻「已删除 N 条」与跳过原因，点「知道了」清空 | REQ-024、REQ-023、BUG-008 |
| `assets/js/core.js` | 点赞、评论、转发统一指标 | `engagementHtml(stats, detail, showComments, showCollects)`（双库 showMaterial 默认加载评论，指标关闭折叠按钮、显示平台收藏；detailMedia 复用 coverImage） | 素材库/审核五视图共用；复用 fmt 和完整数字，0 保留，缺失/非法/负值显示未知，不伪造为零 | REQ-016 |
| `assets/js/manage.js` | 工具管理页签与接口调用日志列表 | `TOOL_TABS` `loadToolLogs()` `toolLogsReload()` `toolLogRowHtml()` `toolLogsHtml()` `H['tool-tab']` `H['tool-log-refresh']` `CHANGE_HANDLERS['tool-log-failed']` `CHANGE_HANDLERS['tool-log-source']` | 页签与日志状态在 `core.js` 的 `state.toolLogs`，切换账号时随 `resetCaches()` 重置；只读，不提供清空；失败时同时展示本系统原因与上游报错 | REQ-036 |
| `assets/js/manage.js` | 批次诊断与计数展示 | `BATCH_STOP_REASON` `BATCH_JOB_STATUS` `batchCountsText()` `batchDiagnosticsHtml()` | 历史 null 显示未保存原因；已采/上限与累计处理次数分开；动态文本经 esc，completeHistory=false 提示部分历史 | BUG-007 |
| `assets/js/manage.js` | 批次列表提示与失败批次删除 | `batchNoticeHtml()` `batchReload()` `H['batch-delete']` `H['confirm-delete-batch']` | 仅 `status === 'failed'` 且 `can('collect.run')` 的行显示删除；二次确认不可省，取消不发请求；删除后 `batchReload()`，当前页仅剩一条且 `page > 1` 时回退页码 | REQ-021 |
| `assets/js/rules.js` | 匹配规则区块（规则名称 + 词条 chips、增删规则与词条、前端上限校验、提交前规范化） | `matchRulesSet(scope, rules)` `matchRulesGet(scope)` `matchRulesCheck(rules)` `matchRulesPayload(rules)` `matchRulesHtml(scope)` `matchRulesRefresh(scope)` `H['rules-add']` `H['rules-del']` `H['rules-term-add']` `H['rules-term-del']` | 新建采集用 scope `collect`、条件预设弹窗用 scope `preset`；事件走 core.js 的全局委托，动态重绘节点无需再绑；上限与后端 `match_rules.py` 一致（20 条 / 30 词 / 30 字） | REQ-032 |
| `assets/js/breakdown.js` | 爆款拆解三页签 | `bdRoute`、`bdRange`、`breakdownView` | 复用素材分页 running/done，后台任务轮询 bdPoll，列表和详情共用 bdTiming 计时，按类型展示六层与七项，模板复用与溯源 | REQ-031 |
| `assets/js/keywords.js` | 关键词库两个页签、关键词与分类的增删改查、筛选分页与结果区局部刷新 | `loadKeywords()` `kwReload(local)` `kwUpdateResults()` `keywordsView()` `keywordModal()` `categoryModal()` `H['kw-*']` `INPUT_HANDLERS['kw-q']` `CHANGE_HANDLERS['kw-cat-filter']` | 筛选与翻页只重绘 `#kw-results` 以保输入焦点；改库后整页重绘；写入口按 `can('collect.run')` 显示；成环与删除引用交给后端返回 400 | REQ-033 |
| `assets/js/collect.js` | 关键词联想下拉 | `kwSuggestInput()` `kwSuggestQuery()` `kwSuggestRender()` `kwSuggestClose()` `H['kw-pick']` | 只挂在 `cond.key === 'keyword'` 的输入框；防抖 200ms、最多 10 条，失败静默不提示、不整页重绘；点选把输入框内容整体替换为所选关键词并写 `conds.keyword`；点击外部与 Esc 关闭 | REQ-033 |
| `assets/js/models_apis.js` | 按环节管理模型和系统提示词 | `modelStageCard(stage)`、`stage-model`、`sp-text` / `bp-text` | 初筛与爆款拆解各自选择模型、保存或恢复提示词，换模型不覆盖提示词 | REQ-022、REQ-031 |

## 工具函数

| 路径 | 能力 | 用法 | 限制 | 关联 ID |
|------|------|------|------|---------|
| `assets/js/core.js` | 路由到视图映射 | `pageFor(route)` | 新增路由必须在此加分支 | - |
| `assets/js/core.js` | 渲染管线 | `render()` `renderPage()` `afterRender()` | - | - |
| `assets/js/core.js` | 权限判断 | `can(perm)`，权限码见 `DB.permDefs` | - | - |
| `assets/js/core.js` | 批次进度模拟 | `simulateBatch(id)` | 仅原型演示 | - |
| `assets/js/library.js` | 平台徽标、历史封面底色函数 | `platformChip(p, on)` `coverBg(m)` | coverBg 定义保留但素材网格/表格/详情不再调用，不用于替代真实 coverUrl | REQ-018 |
| `assets/js/core.js` | 原文 URL 校验与事件隔离 | `sourceUrl()` `sourceLinkEvent()` | 仅绝对 HTTP/HTTPS，拒绝凭据、控制字符、内部空白和反斜杠；默认原文点击/Enter 同步开独立窗口，Ctrl/Cmd/Shift/Alt/中键与显式 tab 保留原生新页行为，不截获复选/收藏/审核 | REQ-016、REQ-018、REQ-019 |

## 接口与数据访问

| 路径 | 能力 | 用法 | 限制 | 关联 ID |
|------|------|------|------|---------|
| `assets/js/api.js` | 内部接口请求、token、错误提示 | `API.get(path, params)` `API.post(path, body)` `API.patch` `API.put` `API.del`；`API.token()` `API.setToken()` `API.setUser()` `API.clearSession()`；`apiQuery(params)` | 基址固定 `/api/v1`；返回包络里的 `data`；401 自动回登录页；`opts.silent` 关闭错误提示 | REQ-001 |
| `assets/data.js` | 全部模拟数据 | `DB.platforms` `DB.tags` `DB.materials` `DB.batches` `DB.tools` `DB.users` `DB.permDefs` `DB.presets` `DB.reviewQueue` `DB.models` `DB.apiKeys` `DB.apiEndpoints` | 已实现的 7 个菜单不再以 `window.DB` 为数据源；仅未实现页面与演示数据使用 | REQ-001 |
| `assets/data.js` | AI Prompt 版本快照 | `AI_PROMPTS.v12` | 新增版本追加键，不改历史键 | - |
| `backend/app/core/responses.py` | 内部与对外包络、错误码 | `ok(data, message)` `page(items, total, page, size)` `fail(message, status, code, data)` `open_page(items, total, page, size, rate_limit)` | 路由内禁止自造 `JSONResponse`，异常统一由 `main.py` 转包络 | REQ-001、ADR-001 |
| `backend/app/core/deps.py` | 当前用户与权限校验 | `get_current_user` `require_perm(perm)` `get_role_perms(db, role)` `PERM_DEFS` | 内部接口一律用 `require_perm`；对外接口用 `open_api.require_open_key` | REQ-001、ADR-001 |
| `backend/app/core/security.py` | 口令、JWT、API Key | `hash_password` `verify_password` `create_token` `decode_token` `generate_api_key` `hash_api_key` `api_key_prefix` | 明文 Key 只在创建与轮换时返回 | ADR-001 |
| `backend/app/core/db.py` | 引擎、会话、基类、UTC 时间 | `Base` `engine` `SessionLocal` `get_db` `utcnow` | 表模型只用 SQLite 与 MySQL 通用类型 | ADR-001 |
| `backend/app/core/search_catalog.py` | 六渠道端点、条件与探测默认参数、通用区间校验 | `CHANNELS[platform]`、`probe`、`condition_specs`、`validate_conds` | xhs/wx 的 probe 同时供采集首页使用；B 站最小探测页大小不用于采集；保留 numberrange，当前渠道未配置该类型 | REQ-012、REQ-014、REQ-015 |
| `backend/app/core/match_rules.py` | 匹配规则校验规范化与命中判定；文本折叠 | `normalize_rules(value)` `rules_hit(rules, title, content)` `fold_text(value)` `RULES_KEY` `MAX_RULES` `MAX_TERMS` `MAX_TERM_LEN` `MAX_NAME_LEN` | 只匹配标题 + 正文，忽略大小写与空白，包含匹配，不用正则；规则为空不过滤；规则不是上游入参，不参与 `build_params`；`fold_text` 同时供关键词库模糊查询复用 | REQ-032、REQ-033 |
| `backend/app/models/keyword.py` | 关键词分类树与关键词表模型 | `KeywordCategory` `Keyword` | 只用 SQLite 与 MySQL 通用类型；表间无外键，由启动 `create_all` 建表 | REQ-033 |
| `backend/app/routers/keywords.py` | 关键词与分类 CRUD、分类树与完整路径、列表筛选分页、采集关键词联想 | `list_keywords` `list_categories` `suggest_keywords` `_category_items()` `_tree()` `_descendants()` `_matches()` | 模糊匹配在应用层做包含匹配，不用 SQL `LIKE`；读 `collect.view`、写 `collect.run`；同父重名、同分类关键词唯一、成环与删除引用都在应用层校验 | REQ-033 |
| `backend/app/core/collector.py` | 六渠道解析、字段归一化、分页、请求与链接摘要 | `CollectItem`、`PageResult`、`build_params`、`fetch_payload`、`parse_page`、`_parse_douyin`、`strip_html`、`url_hash` | 抖音显式 0/1 标记兼容布尔/数字/字符串，支持包装与直接对象，非内容页不直接结束、异常结构报错；xhs 外层分页、wx 精简文章和通用能力保留，不自动请求详情 | REQ-013、REQ-014、REQ-015、BUG-007 |
| `backend/app/core/worker.py` | 批次翻页、过滤、去重、诊断、初筛与暂停续采 | `run_batch` `_collect` `_insert_item` `_count` `_save_diagnostics` `_cursor_key` `_pause_job` `_finalize` | has_more 与游标推进/循环保护；各关键词独立预算，暂停继续不重置；异常/预算/停滞明确 partial_done/failed，暂停不结单；新任务写入及继续由隔离测试验证 | REQ-013、REQ-014、BUG-007 |
| `backend/app/core/config.py` | 有界采集页预算、第三方小红书网关凭据与视频拆解设置 | `Settings.COLLECT_MAX_PAGES`、`Settings.XHS_API_KEY`、`Settings.PARSE_VIDEO_BASE_URL`、`Settings.VIDEO_TEMP_ROOT`、`Settings.VIDEO_MAX_BYTES`、`Settings.VIDEO_FRAME_MAX_COUNT` 等 | 页预算默认 20，范围 1–100，首次执行快照到 diagnostics.pageLimit，不提高生产默认预算；`XHS_API_KEY` 只从环境变量读取，不入库、不回显；视频临时根目录留空时用系统临时目录下的 `glint-video` | BUG-007、REQ-035、REQ-037 |
| `backend/app/core/xhs_custom.py` | 第三方小红书网关的搜索、笔记详情与连通性探测 | `search_page(base_url, conds, state, thresholds)` `check_service(config)` `count(value)` `_request()` | 凭据只读 `Settings.XHS_API_KEY`，请求不传 `account_id`；搜索层只有点赞数，评论与转发阈值在详情回来后判定；仅 `upstream_risk_control` 降频重试一次；未配置凭据时不发请求 | REQ-035 |
| `backend/app/core/call_log.py` | 工具接口调用日志写入 | `record(source=, action=, target=, request=, ok=, http_status=, upstream_code=, message=, upstream_error=, duration_ms=)` `compact(value)` `KEEP` | 独立会话写入，异常全部吞掉并只打服务日志，不影响采集、探测与测试连接；写入后超过 `KEEP = 2000` 条即清理旧行；文本截断 500 字；凭据与 `xsec_token` 由调用方不入参 | REQ-036 |
| `backend/app/models/tool_call_log.py` | 工具接口调用日志表模型 | `ToolCallLog` | 只用 SQLite 与 MySQL 通用类型；由启动 `create_all` 建表；只保留最近 2000 条 | REQ-036 |
| `backend/app/core/video_parse.py` | parse-video 解析（链接或分享文案 → 视频直链与标题、作者）与内容类型探测 | `parse(text)` `probe(text)` | 每 IP 每秒 1 次串行排队，429 按 `Retry-After` 退避最多 2 次；错误码映射为中文提示；v1 与旧版信封都认；`parse` 必须拿到视频直链否则报错，`probe` 用于判定图文还是视频（图集或解析不了返回空串 / `None`，不抛错）；不回显直链 | REQ-037 |
| `backend/app/core/video_temp.py` | 视频临时目录生命周期 | `root()` `create_dir()` `track()` `untrack()` `cleanup()` `sweep_expired()` `sweep_all()` `total_bytes()` | 与业务数据目录、静态资源目录隔离；删除前先结束登记的子进程，失败退避重试 3 次后入待清理队列；日志只记数量与重试次数，不写临时路径 | REQ-037 |
| `backend/app/core/video_fetch.py` | 带平台 Referer 与浏览器 UA 的视频下载 | `referer_for(platform, link)` `download(url, target, referer)` | 写 `.part` 后原子改名；单文件 200 MB、下载 90 秒上限；拒绝内网与回环地址；不记录直链 | REQ-037 |
| `backend/app/core/video_analyze.py` | ffprobe 元数据、场景切点、音量、抽帧与拼图 | `probe` `cuts` `volume` `frame_times` `frames` `data_url` | 前 3 秒密抽 + 每 5 秒 1 帧，帧数预算 27、拼图宽度上限 1536；子进程登记到任务目录，删除前先结束 | REQ-037 |
| `backend/app/models/job.py` | 诊断 JSON 与续采检查点持久化 | `CollectJob`、`diagnostics` | 生产列已由主代理迁移；历史 SQL NULL 不回填，更新时替换 JSON 对象，不保存上游原始响应或鉴权头 | BUG-007 |
| `backend/app/routers/collect.py` | 列表/详情诊断白名单与历史兼容 | `diagnostics_out` `batch_out` | 不返回内部 state/seenCursors/错误细节；读取不回填，列表批量查子任务；batch.total 是上限，job.total 是累计处理次数 | BUG-007 |
| `backend/app/core/viral.py` | 页面与开放 API 共用笔记入库 | `import_note` | 按笔记 ID 去重，复用素材，封面与正文分离 | REQ-031 |
| `backend/app/routers/materials.py` | 内部素材统一序列化 | `_material_out` | 列表/详情/新建/收藏含 coverUrl，原样返回既有 cover_url，null/空串保留；数字 cover、补录入参及对外接口不变，无迁移 | REQ-018 |
| `backend/app/routers/review.py` | 审核写入口有序锁与旧对象刷新 | `_lock_items` | 五类审核写入口按去重 ID 升序主键 FOR UPDATE 并 populate_existing，响应按首次出现顺序；不扩大到 worker，不以 SQLite 顺序测试宣称生产 MySQL 并发通过 | REQ-018 |
| `backend/app/core/screening.py` | AI 初筛输出解析、失败分类与重试 | `screen()` `_screen_once()` `_parse_output()` `_salvage()` `_token_limits()` | worker 初筛与审核页 AI 重跑共用；调用超时、网络错误、HTTP 408/429/5xx、响应体不是 JSON、返回结构异常、输出不是 JSON 最多共尝试 `SCREEN_MAX_ATTEMPTS`（3）次，接口地址无效与其余 4xx 不重试；`finish_reason == "length"` 且解析不出 JSON 时先抢救已完整字段，抢救不到才在下一次加倍 `max_tokens`（上限 `MAX_TOKEN_RETRY_CAP`），返回内容为空且 `finish_reason` 为 `length` 同样加倍；三次都失败才标 timeout 并在原因末尾追加「（共尝试 3 次）」 | REQ-013、REQ-020、BUG-009 |
| `backend/app/core/screening.py` | AI 初筛全局系统提示词读写与内置提示词 | `DEFAULT_PROMPT` `MAX_PROMPT_CHARS` `screen_prompt_row()` `load_screen_prompt()` `save_screen_prompt()` | 提示词存 `screen_settings` 单行表，与启用模型解耦；未配置或空白回落内置五类规则提示词；超过 `MAX_PROMPT_CHARS` 由路由返回 400 | REQ-022 |
| `backend/app/routers/collect.py` | 评论能力拒绝 | `create_batch` `resume_batch` | 评论工具建批、评论批次续采在落库与启动线程前返回 400；历史评论工具/预设/批次记录保留不改 | REQ-020 |
| `backend/app/routers/collect.py` | 失败批次删除 | `delete_batch` | 仅 `failed` 可删，其余状态 400 且不改数据、不存在 404；同一事务按 `batch_id` 删除 `collect_jobs` 与 `review_items` 后删批次；`materials` 不删除；`collect.run` 权限，与暂停/继续共用 `batch_guard` | REQ-021 |

## REQ-018 / REQ-019 验证与使用边界

- 主流程实际执行证据见 `doc/requirements/REQ-018.md`：前端 104 项合成 API 检查、后端 337 passed/2 既有 warnings/191.51s，以及 8139 独立 SQLite 真实入库与串行重复跳过；8000 仅作生产数据只读联调，没有生产入库。
- REQ-018 的页内原文 iframe 已由 REQ-019 改回独立新窗口，真实 ego 验收覆盖单次开窗、`window.opener === null`、父页草稿保留、Esc 分层关闭、图片缩放与 iframe 数 0；REQ-018 的 iframe 记录只作历史。第三方完整网站能否显示正文不由本系统保证，已有封面/摘要不是完整图集/全文，始终保留手动备用入口。
- 窗口尺寸与位置只是开窗请求参数：ego 浏览器忽略几何参数并全屏打开，真实浏览器与操作系统也可能纠正，不能承诺像素级居中或跨屏位置。

## REQ-020 验证与使用边界

- 六渠道真实复测（13 次 TikHub）与隔离 SQLite 端到端（5 个可用渠道各 1 次 TikHub + 1 次 AI）见 `doc/requirements/REQ-020.md`；小红书真实请求 HTTP 400 未解决。
- 知乎跨页重复、微博与公众号互动计数全 0、抖音 `play_count` 为 0、B 站课程项无发布时间均为上游事实，不是解析结论；真实上游样本只代表当次请求。
- 合成单测、真实响应离线回放与隔离 SQLite 不等于生产 MySQL 并发验证，也不等于永久稳定。

## REQ-021 验证与使用边界

- 失败批次删除与开始采集跳转由隔离环境验证：系统 Temp 独立 SQLite + 本地假上游（工具 `config.baseUrl` 指向 `127.0.0.1`），未调用真实 TikHub/AI、未写生产数据，详见 `doc/requirements/REQ-021.md`。
- 删除为不可恢复操作：批次、任务与全部审核项一并删除，素材库已入库素材保留但 `review_item_id` / `source_batch_id` 指向已删除记录；生产 MySQL 的删除事务、并发与崩溃恢复未验证。
- 「创建失败不跳转」由浏览器内注入的合成 500 验证，不代表真实上游失败的全部形态；生产 8000 已在无活跃批次时重启，OpenAPI 已含 `DELETE /collect/batches/{id}`，无 token 调用 401 且生产数据不变，生产浏览器未复测。

## REQ-022 验证与使用边界

- 初筛系统提示词改为全局唯一配置（`screen_settings` 单行表），与启用模型解耦：切换模型不改提示词，保存提示词不改任何模型的 `enabled`；模型上的 `systemPrompt` 字段保留出入参但不再参与初筛。
- 内置提示词改写为五类规则（标题抓取、真实需求挖掘、合规性过滤、重复剔除、无关剔除），命中任意一条即不通过；评论相关判断只在输入包含评论内容时进行，当前采集未采评论正文与点赞，评论区规则暂无数据可判。
- 验证范围：后端定向 142 passed、全量 509 passed、7 skipped；隔离 SQLite 8139 端到端（保存提示词、切换模型、改模型提示词、恢复默认）；生产 8000 只读核对（OpenAPI 含 `GET/PUT /models/screen-prompt`、无 token 401、`screen_settings` 0 行、批次与审核项计数不变）。未调用真实 TikHub/AI，真实 AI 初筛效果与生产 MySQL 并发未验证。

## REQ-023 与 BUG-008 验证与使用边界

- 复用入口：`assets/js/review.js` 的 `revIngestable()`/`revIngestButton()`（入库筛选与禁用原因）、`revBatchModal()`/`H['rev-batch-submit']`（批量丢弃弹窗与提交锁，已由 REQ-024 的 `revDeleteModal()`/`H['rev-delete-submit']` 取代）、`revNoticeHtml()`/`revSetNotice()`/`revSkipLines()`/`revPatchNotice()`（顶部结果条）、`revFocusConfirm()`（弹窗焦点）；后端 `backend/app/routers/review.py` 的 `ingest()`（直接入库并记人工通过）与 `COUNT_KEYS`（`human_drop`、`dropped` 计数，REQ-024 起只保留四项）。
- 验证范围：后端定向 `tests/test_review.py` 39 passed、全量 509 passed、7 skipped、210.18s；隔离实例 8139（独立 SQLite）浏览器验收覆盖直接入库、抽屉已标记项、批量丢弃提交锁与跳过原因、失败重试、结果条关闭、只选已入库项，无 JS 报错。
- 使用限制：批量丢弃失败时 API 层与处理器各弹一条提示，属于现状未改；键盘激活确认按钮未验证（CDP 合成 Enter 既不确认也不关闭）；未写生产数据、未调用真实 TikHub/AI，生产 MySQL 并发未验证。

## REQ-024 验证与使用边界

- 复用入口：`assets/js/review.js` 的 `revDeletable()`/`revDeleteModal()`（删除筛选与三处共用确认框）、`H['rev-delete-open']`/`H['rev-delete-submit']`（删除入口与提交锁）、`revNoticeHtml()`/`revSetNotice()`/`revSkipLines()`/`revPatchNotice()`（结果条）、`revFocusConfirm()`（弹窗焦点）；后端 `backend/app/routers/review.py` 的 `delete_items()`（硬删除与已入库保护）、`_awaiting_approval()`（待审批入库列表范围）、`STATUS_VALUES`/`COUNT_KEYS`（四项取值与计数）。
- 验证范围：后端定向 `tests/test_review.py` 43 passed、全量 513 passed、7 skipped、222.20s；隔离实例 8139（独立 SQLite）浏览器验收覆盖行内、批量、抽屉三处确认框与取消路径、删除后刷新与计数、结果条、已入库 id 跳过且素材保留、批次 `collected` 不变、`status=library` 等取值 400，无 JS 报错。
- 使用限制：删除是硬删除，不可恢复，同一链接之后可再次采集；已入库项由服务端保护，前端 `revDeletable()` 只是预筛；批次「已采」条数不是实时对账值，worker 续跑或结束时才按现存审核项重算；键盘激活确认按钮未验证（CDP 合成 Enter 不可靠）；未调用真实 TikHub/AI；生产 8000 已重启并做无损接口验证，随后按用户要求对生产审核页全部待审批项执行了一次性硬删除（68 条成功、无跳过），高并发删除未验证。

## REQ-033 验证与使用边界

- 复用入口：前端 `assets/js/keywords.js` 的 `loadKeywords()`/`kwReload()`/`kwUpdateResults()`/`keywordsView()`/`keywordModal()`/`categoryModal()`（页签、列表、局部刷新与弹窗）、`assets/js/collect.js` 的 `kwSuggestInput()`/`kwSuggestQuery()`/`kwSuggestRender()`/`kwSuggestClose()`/`H['kw-pick']`（联想下拉），样式 `assets/styles.css` 的 `.kw-wrap`/`.kw-sug`/`.kw-item`/`.cat-indent`；后端 `backend/app/routers/keywords.py` 的 9 个接口与 `_category_items()`/`_tree()`/`_descendants()`/`_matches()`、`backend/app/models/keyword.py` 的 `KeywordCategory`/`Keyword`、`backend/app/core/match_rules.py` 的 `fold_text()`。
- 验证范围：后端定向 `tests/test_keywords.py` + `tests/test_match_rules.py` 14 passed、全量 611 passed、7 skipped；前端 `assets/js/keywords.js`、`assets/js/collect.js`、`assets/js/core.js` 三个脚本 `node --check` 通过；2026-12-28 重启生产 8000 后浏览器验收 13 项全部通过（页签、层级缩进、改名后路径联动、成环与删除引用提示、筛选含下级、联想下拉的开合与点选替换），验收数据已清理。未发起真实采集、未调用 TikHub/AI。导入词库数据后复验：列表分页、按末级与父分类筛选、关键词搜索、分类树三级路径、联想下拉最多 10 条且显示三级路径，均符合预期。
- 使用限制：模糊匹配在应用层逐条过滤，关键词与分类数据量大时列表与联想的耗时会随之增长（当前词库数据量下浏览器实测正常）；联想下拉只挂在新建采集的关键词输入框，不出现在条件预设弹窗；页面不提供关键词导入导出，数据靠人工维护或一次性脚本写入。
