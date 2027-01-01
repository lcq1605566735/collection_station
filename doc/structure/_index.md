# GLINT 拾光采集台 功能到文件反向索引

最后核对时间：2027-01-01

修 bug 与改功能的第一入口。覆盖所有用户可感知的功能。

| 功能 | 入口文件 | 相关文件 | 文档 |
|------|----------|----------|------|
| 登录与角色切换；REQ-029 起登录页为左右分栏（左栏品牌标识、文案与封面拼贴，右栏登录卡片），配色沿用 REQ-028 | `assets/js/core.js` | `assets/data.js` `assets/styles.css` | REQ-003、REQ-028、REQ-029 |
| 后台拆解任务及计时、六层与分类型结果、内嵌模板管理与环节配置 | `backend/app/core/breakdown.py` `assets/js/breakdown.js` | `backend/app/main.py`  `backend/tests/test_breakdown.py` `backend/app/routers/models.py` `assets/js/models_apis.js` `backend/app/routers/materials.py` `backend/app/models/material.py` `backend/app/models/model.py` `assets/js/library.js` `assets/js/core.js` `assets/styles.css` `index.html` | REQ-031、REQ-022 |
| 视频爆款拆解：视频素材自动走解析、带 Referer 下载、本地分析与抽帧拼图、多模态拆解与纯文本回退、阶段进度与失败原因、本地分析证据展示 | `backend/app/core/breakdown.py` `assets/js/breakdown.js` | `backend/app/core/video_parse.py` `backend/app/core/video_fetch.py` `backend/app/core/video_analyze.py` `backend/app/core/video_temp.py` `backend/app/core/config.py` `backend/app/routers/materials.py` `backend/app/main.py` `assets/js/library.js` `backend/tests/test_video_breakdown.py` | REQ-037 |
| 拆解结果删除：结果列表与结果详情的删除按钮、确认框、删除后素材回到待拆解 | `assets/js/breakdown.js` `backend/app/routers/materials.py` | `backend/tests/test_breakdown.py` | REQ-038 |
| 拆解片段真实截取与播放：拆解时截取片段文件、带令牌读取并播放、去掉模拟时间轴 | `assets/js/breakdown.js` `backend/app/core/video_clips.py` `backend/app/core/breakdown.py` | `backend/app/routers/materials.py` `backend/app/core/config.py` `backend/tests/test_video_breakdown.py` | REQ-039 |
| 爆款导入、双库图文视频居中详情、拆解 | `assets/js/library.js` `backend/app/core/viral.py` | `backend/app/core/xhs_note.py` `backend/app/models/material.py` `backend/app/routers/materials.py` `backend/app/routers/open_api.py` `backend/app/routers/api_keys.py` `backend/tests/test_viral.py` `backend/tests/test_xhs_note.py` `assets/js/core.js` `assets/styles.css` | REQ-031 |
| 素材详情评论区、楼层与回复 | `assets/js/library.js` | `assets/js/core.js` `assets/styles.css` `backend/app/models/material.py` `backend/app/routers/materials.py` `backend/tests/test_materials.py` | REQ-030 |
| 概览看板 | `assets/js/core.js` | `assets/data.js` | - |
| 素材库：筛选、网格/表格/详情、审核入库来源、列表封面进详情，详情内缩放、独立窗口看原文与互动指标；REQ-027 起网格卡片只保留渠道/类型/收藏、标签与标题，每页 24 条，封面 12:5、网格 4–6 列、表格在 `#mat-results` 内紧凑 | `assets/js/library.js` | `assets/js/core.js` `assets/data.js` `assets/styles.css` `backend/app/routers/materials.py` | REQ-001、REQ-013、REQ-016、REQ-018、REQ-019、REQ-027 |
| 新建采集向导：渠道、工具、统一查询条件、匹配规则、每次采集条数默认/重置 20、200 仅建议、发起落库、提交成功后跳转采集批次页；批次已创建面板状态刷新与轮询（BUG-011） | `assets/js/collect.js` | `assets/js/rules.js` `assets/js/core.js` `assets/js/manage.js` `assets/styles.css` `backend/app/routers/collect.py` | REQ-008、REQ-017、REQ-021、REQ-032、BUG-011 |
| 匹配规则：规则名称 + 词条（核心词/同义变体）、规则内任一词命中即命中、命中任一规则即保留、只匹配标题 + 正文、忽略大小写与空格 | `assets/js/rules.js` `backend/app/core/match_rules.py` | `assets/js/collect.js` `assets/js/review.js` `backend/app/core/search_catalog.py` `backend/app/core/worker.py` `backend/app/routers/presets.py` `backend/tests/test_match_rules.py` `assets/styles.css` | REQ-032 |
| 条件预设：卡片列表、新建与修改、删除、按渠道执行；REQ-025 起卡片改紧凑尺寸并展示、新建/编辑必填、执行预填「每次采集条数」（1–200，缺省 20）；REQ-032 起可配匹配规则并在执行时移入批次 `conds` | `assets/js/review.js` | `assets/js/rules.js` `assets/js/api.js` `assets/styles.css` `backend/app/routers/presets.py` | REQ-013、REQ-025、REQ-032 |
| 新建采集关键词联想下拉：输入防抖 200ms 模糊查询、点选把输入框内容整体替换为所选关键词、点击外部与 Esc 关闭、失败静默、不整页重绘 | `assets/js/collect.js` | `assets/js/keywords.js` `assets/styles.css` `backend/app/routers/keywords.py` | REQ-033 |
| 关键词库：关键词库列表与分类列表两个页签、关键词与分类的增删改查、关键词模糊筛选、分类筛选（含下级）、分页、删除二次确认 | `assets/js/keywords.js` | `assets/js/core.js` `assets/js/collect.js` `assets/styles.css` `index.html` | REQ-033 |
| 采集审核：只显示待审批入库项、AI/人工复筛、无「通过」入口、未入库即可直接入库与提交锁、行内/批量/抽屉三处删除与确认框和结果条、完整图片/独立窗口看原文、草稿保护与互动指标、列表只保留 勾选/渠道/内容/AI 初筛/操作 五列（已删除「人工复筛」「状态」两列，2026-12-22 起「内容」排在「AI 初筛」之前）；REQ-026 起服务端比对素材库，同渠道同链接的项不显示 | `assets/js/review.js` | `assets/js/core.js` `assets/js/api.js` `assets/styles.css` `backend/app/routers/review.py` | REQ-013、REQ-016、REQ-018、REQ-019、REQ-023、REQ-024、BUG-008、REQ-026 |
| 采集批次：列表、详情、已采/上限、停止原因与计数、历史 NULL、暂停与继续、失败批次二次确认删除、跳转审核 | `assets/js/manage.js` | `assets/js/api.js` `assets/styles.css` `backend/app/routers/collect.py` | REQ-013、BUG-007、REQ-021 |
| 安全独立新窗口（单次 `window.open`、尺寸/位置请求参数）、手动新标签退路与非阻塞提示、完整图片查看器、独立阅读栈/分层关闭、URL 校验与互动指标 | `assets/js/core.js` | `assets/js/library.js` `assets/js/review.js` `assets/styles.css` | REQ-016、REQ-018、REQ-019 |
| 原文图标 16px/长链接换行、审核分段栏限宽换行与四档视口防溢出 | `assets/styles.css` | `assets/js/library.js` `assets/js/review.js` | REQ-016 |
| 工具管理：绑定渠道与采集内容类型；自定义小红书工具只配网关地址、测试连接探测第三方网关（REQ-035）；工具列表与日志管理两个页签，日志页签记录每次接口调用返回情况、失败时同时展示本系统原因与上游报错（REQ-036） | `assets/js/manage.js` | `assets/js/collect.js` `assets/js/core.js` | REQ-008、REQ-035、REQ-036 |
| 用户与权限：列表、添加、修改、删除、角色、启用停用 | `assets/js/manage.js` | `assets/data.js` | REQ-002 |
| 模型管理：模型卡片与配置抽屉、独立的 AI 初筛系统提示词配置块（读取/编辑/保存/恢复默认，与切换模型互不影响） | `assets/js/models_apis.js` | `assets/js/core.js` `assets/data.js` `backend/app/routers/models.py` `backend/app/core/screening.py` | REQ-009、REQ-022 |
| 开放 API 与 Key | `assets/js/models_apis.js` | `assets/data.js` | - |
| 全局布局：左侧栏导航、顶栏面包屑与账号区、内容区宽度；REQ-028 起浅灰底白色卡片与红色强调主题；REQ-029 起导航还原为左侧栏、≤980px 收成抽屉，登录页还原为左右分栏 | `assets/styles.css` | `assets/js/core.js` `index.html` | BUG-001、REQ-028、REQ-029 |
| 模拟数据 | `assets/data.js` | `assets/js/core.js` `assets/js/library.js` | REQ-001 |
| 前端接口层：请求、token、错误提示 | `assets/js/api.js` | `index.html` `assets/js/core.js` | REQ-001 |
| 后端：应用入口、路由注册、静态托管、启动建表 | `backend/app/main.py` | `backend/app/core/` `backend/app/models/` | REQ-001、ADR-001 |
| 后端：初始化数据 | `backend/app/seed.py` | `backend/app/seeds/` | REQ-001 |
| 后端：移除西瓜视频种子、搜索目录与分页，保留通用能力 | `backend/app/seeds/platforms.py` `backend/app/seeds/tools.py` | `backend/app/core/search_catalog.py` `backend/app/core/collector.py` `backend/tests/test_meta.py` `backend/tests/test_tools.py` `backend/tests/test_collect.py` `backend/tests/test_worker.py` | REQ-015 |
| 后端：登录与当前用户 | `backend/app/routers/auth.py` | `backend/app/core/security.py` `backend/app/core/deps.py` | REQ-001 |
| 后端：概览与元数据 | `backend/app/routers/dashboard.py` `backend/app/routers/meta.py` | `backend/app/models/` | REQ-001 |
| 后端：素材统一序列化 _material_out，出参带审核来源与 coverUrl，无迁移 | `backend/app/routers/materials.py` | `backend/app/models/material.py` `backend/tests/test_materials.py` | REQ-001、REQ-013、REQ-018 |
| 后端：工具管理 | `backend/app/routers/tools.py` | `backend/app/models/tool.py` `backend/app/core/search_catalog.py` `backend/app/core/tikhub.py` `backend/app/seeds/` | REQ-001、REQ-008、REQ-012、REQ-035 |
| 后端：工具接口调用日志写入（独立会话、保留最近 2000 条、不记凭据）与 `GET /tools/logs` 查询 | `backend/app/core/call_log.py` `backend/app/models/tool_call_log.py` `backend/app/routers/tools.py` | `backend/app/core/xhs_custom.py` `backend/app/core/tikhub.py` `backend/app/core/collector.py` `backend/tests/test_call_log.py` | REQ-036 |
| 后端：自定义小红书改接第三方网关搜索与详情、鉴权探测测试连接 | `backend/app/core/xhs_custom.py` | `backend/app/core/config.py` `backend/app/core/worker.py` `backend/app/routers/tools.py` `backend/app/routers/collect.py` `backend/app/seeds/tools.py` `backend/tests/test_xhs_custom.py` | REQ-035、BUG-010 |
| 后端：新建采集缺省 100 且不设 200 硬限制、批次列表/详情与暂停继续响应、诊断白名单及历史 NULL 兼容、评论工具建批与评论批次续采 400 拒绝、失败批次删除（连带任务与审核项、保留已入库素材） | `backend/app/routers/collect.py` | `backend/app/core/search_catalog.py` `backend/app/models/batch.py` `backend/app/models/job.py` `backend/app/models/review.py` `backend/app/models/material.py` `backend/tests/test_collect.py` `backend/tests/test_presets.py` `backend/tests/test_collector_stability.py` | REQ-008、REQ-013、BUG-007、REQ-017、REQ-020、REQ-021 |
| 后端：条件预设；REQ-025 起 `filters.limit` 存每次采集条数（1–200，新建缺省 20），执行预设默认带出且不写入批次 `filters` | `backend/app/routers/presets.py` | `backend/app/models/preset.py` `backend/app/routers/collect.py` | REQ-013、REQ-025 |
| 后端：关键词与分类的增删改查、分类树与完整路径、同级重名与成环校验、删除引用校验、应用层模糊筛选、采集关键词联想 | `backend/app/routers/keywords.py` | `backend/app/models/keyword.py` `backend/app/core/match_rules.py` `backend/tests/test_keywords.py` | REQ-033 |
| 后端：采集审核六类写入口共用 _lock_items，有序去重行锁/刷新、入库直接放行并记人工通过、id 存在性整体校验与幂等、批量硬删除并保护已入库项、列表只返回待审批入库项与四项计数；REQ-026 起 `_not_in_materials` 在列表查询里追加素材库同渠道同链接的 NOT EXISTS 过滤，计数分页同步 | `backend/app/routers/review.py` | `backend/app/models/review.py` `backend/app/models/material.py` `backend/app/core/screening.py` `backend/tests/test_review.py` | REQ-013、REQ-018、REQ-023、REQ-024、BUG-008、REQ-026 |
| 后端：批次执行与 AI 初筛、预算快照、诊断计数/停止原因、游标保护、暂停续采 | `backend/app/core/worker.py` | `backend/app/core/config.py` `backend/app/core/collector.py` `backend/app/core/screening.py` `backend/app/models/job.py` `backend/app/models/review.py` `backend/tests/test_worker.py` | REQ-013、BUG-007 |
| 后端：抖音显式分页标记、非内容页继续、直接视频对象与异常结构检查 | `backend/app/core/collector.py` | `backend/app/core/worker.py` `backend/tests/test_worker.py` | BUG-007 |
| 后端：小红书与公众号解析、分页及探测默认参数 | `backend/app/core/collector.py` `backend/app/core/search_catalog.py` | `backend/app/core/worker.py` `backend/tests/test_worker.py` `backend/tests/test_tools.py` | REQ-014 |
| 后端：六渠道解析/分页异常分类、知乎服务端 offset 与筛选、微博尾注时间、工具/预设/建批/续采的评论能力拒绝 | `backend/app/core/collector.py` `backend/app/core/search_catalog.py` `backend/app/routers/tools.py` `backend/app/routers/presets.py` `backend/app/routers/collect.py` | `backend/app/core/worker.py` `backend/tests/test_collector_stability.py` | REQ-020 |
| 后端：AI 初筛失败分类与重试（可重试失败最多共尝试 3 次；截断先抢救字段，抢救不到才在下一次加倍 max_tokens） | `backend/app/core/screening.py` | `backend/app/core/worker.py` `backend/app/routers/review.py` `backend/tests/test_worker.py` | REQ-013、REQ-020、BUG-009 |
| 后端：模型管理 | `backend/app/routers/models.py` | `backend/app/models/model.py` `backend/app/core/llm.py` | REQ-001、REQ-009、REQ-022 |
| 后端：AI 初筛全局系统提示词（单行表读写、内置五类规则提示词、与启用模型解耦） | `backend/app/core/screening.py` | `backend/app/models/screen_setting.py` `backend/app/routers/models.py` `backend/tests/test_worker.py` `backend/tests/test_models.py` | REQ-022 |
| 后端：开放 API 与 Key | `backend/app/routers/api_keys.py` `backend/app/routers/open_api.py` | `backend/app/core/deps.py` | REQ-001 |
| 后端：用户与权限 | `backend/app/routers/users.py` | `backend/app/models/user.py` `backend/app/models/role.py` | REQ-001、REQ-002 |
| 数据库表结构（字段级）、collect_jobs.diagnostics 已迁移与历史 NULL 边界 | `doc/tech/database.md` | `backend/app/models/` | ADR-001、BUG-007 |

REQ-018 当前状态为已验证：104 项前端合成检查、337 项后端隔离测试、独立 SQLite 真实接口入库与生产只读联调分开记录，详见 `doc/requirements/REQ-018.md`。第三方完整网站嵌入不可保证，已有封面/摘要不是完整图集/全文；MySQL 多连接竞争未验证。REQ-016 旧默认开窗仅保留历史，居中方案未交付且已撤销。REQ-019 已把原文改回独立新窗口并完成真实浏览器验收（浏览器不采纳窗口几何参数为第三方限制），REQ-018 的页内原文层只作历史；REQ-020 的真实复测、隔离端到端与未解决项见 `doc/requirements/REQ-020.md`。REQ-021 的失败批次删除与开始采集跳转由隔离 SQLite + 本地假上游验证，未调用真实 TikHub/AI、未写生产数据，生产 MySQL 删除事务与并发未验证，详见 `doc/requirements/REQ-021.md`。REQ-027 的卡片与表格紧凑只由引用项目样式的静态复刻页量测验证，未做带登录令牌的真实页面验收，`size=24` 未在真实服务上验证，详见 `doc/requirements/REQ-027.md`。REQ-022 的全局系统提示词与切换模型互相独立由后端自动测试与隔离 SQLite 端到端验证，真实 AI 初筛效果与评论区规则未验证，详见 `doc/requirements/REQ-022.md`。REQ-028 的换肤与顶部导航由登录页真实截图、离线骨架夹具（真实脚本 + 固定夹具）和静态复刻页验证，未做带登录令牌的各页面验收，详见 `doc/requirements/REQ-028.md`。REQ-023 去掉全部「通过」入口、人工审核直接入库（确认入库即记人工通过），BUG-008 补齐批量丢弃的提交锁、结果条、确认按钮焦点与 `human_drop`/`dropped` 计数，均由后端自动测试与隔离实例 8139 浏览器验收验证；键盘激活确认按钮与生产环境未验证，详见 `doc/requirements/REQ-023.md`、`doc/bugs/BUG-008.md`。其中「丢弃」入口、抽屉复筛结论与 `human_drop`/`dropped` 计数已由 REQ-024 取代：改为三处删除加确认框硬删除，列表只显示待审批入库项，计数收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout`，验证见 `doc/requirements/REQ-024.md`。REQ-029 的左侧栏导航与登录左右分栏由登录页真实截图与离线骨架夹具验证，未做带登录令牌的各页面验收，详见 `doc/requirements/REQ-029.md`。
