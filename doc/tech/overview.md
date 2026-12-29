# GLINT 拾光采集台 技术总览

最后更新：2026-12-29

## 技术栈

| 项 | 选型 | 版本 |
|----|------|------|
| 原型前端 | 纯 HTML + CSS + 原生 JS，无框架、无构建 | - |
| 路由 | `location.hash` 单页路由 | - |
| 数据 | `window.DB` 内存对象 | - |
| 静态服务 | 原型期 PowerShell `System.Net.HttpListener`，端口 8123；现由后端静态托管 | PowerShell 5 |
| 后端 | Python 3.12.10 + FastAPI 0.166 + Uvicorn | 见 ADR-001 |
| ORM 与驱动 | SQLAlchemy 2.1 + PyMySQL + cryptography | - |
| 数据库 | MySQL 8.0.17（服务 `MySQL80`），库名 `glint`；未配置 `DATABASE_URL` 时默认 SQLite `glint_dev.db`；表结构见 `doc/tech/database.md` | - |
| 内部鉴权 | PyJWT Bearer token；口令 `hashlib.pbkdf2_hmac` | - |
| 对外鉴权 | API Key，库内存 hash 与前缀 | - |
| 测试 | pytest + FastAPI TestClient | - |
| Python 环境 | 解释器 `D:\python\Python312`，虚拟环境 `D:\python\venvs\glint` | 用户全局规则 |
| 生产目标栈 | Celery + Redis + Alembic 本轮未落地 | 见 `GLINT_ARCHITECTURE.md` |

## 运行与验证命令

| 用途 | 命令 |
|------|------|
| 安装依赖 | `D:\python\venvs\glint\Scripts\python.exe -m pip install -r backend/requirements.txt` |
| 本地运行 | `D:\python\venvs\glint\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000`，启动时建表并幂等初始化角色、用户、渠道与渠道工具；素材、标签、模型、API Key 只建表不初始化数据 |
| 前端访问 | `http://localhost:8000/`（由后端静态托管） |
| 构建 | 无 |
| 单元测试 | `D:\python\venvs\glint\Scripts\python.exe -m pytest backend/tests -q`（`backend/tests/conftest.py` 负责把 `backend` 加入 `sys.path`） |
| 原型静态服务 | 静态服务根目录为项目根，地址 `http://localhost:8123/`；启动脚本未落盘 |
| 资源可访问性检查 | `Invoke-WebRequest -Uri 'http://localhost:8000/assets/data.js' -UseBasicParsing` |

## 系统架构

| 模块 | 职责 | 依赖 | 被谁调用 |
|------|------|------|----------|
| 骨架 | 登录、RBAC、路由、左侧栏导航、弹层、Toast、概览 | `window.DB` | 所有页面 |
| 素材库 | 素材筛选、网格与表格、详情抽屉及只读分层评论区（REQ-030）、新增 | 骨架 | `#/library` |
| 采集 | 三步向导：渠道、筛选、方式；发起采集 | 骨架 | `#/collect` |
| 审核与预设 | 审核队列、AI 初筛结果、人工复筛、批量审核、条件预设 | 骨架 | `#/review` `#/presets` |
| 管理 | 采集批次、工具管理、用户与权限 | 骨架 | `#/batches` `#/tools` `#/users` |
| 模型与 API | 模型管理、开放 API Key 管理 | 骨架 | `#/models` `#/apis` |
| 前端接口层 | `assets/js/api.js`：统一请求、token、错误提示 | 后端路由 | 所有页面 |
| 后端核心 | 配置、数据库会话、鉴权、包络 | MySQL | 所有路由 |
| 后端路由 | auth、dashboard、meta、materials、tools、models、api_keys、open_api、users | 后端核心 | 前端与外部调用方 |
| 后端采集执行 | `collector.py` 统一参数与六渠道解析，`worker.py` 分页、赞评转筛选、匹配规则过滤（`match_rules.py`，REQ-032）、去重、落审核库、AI 初筛（xhs_custom 直连第三方小红书网关，见 `xhs_custom.py`） | 渠道目录、TikHub、数据库 | 批次与预设执行；REQ-013、REQ-014、REQ-032、REQ-035 |

采集适配约定（REQ-014）：xhs / wx 复用渠道目录 `probe` 作为首页默认参数，用户筛选覆盖默认值，分页状态最后覆盖。小红书分页元数据取外层 `data`；公众号使用 `business_type=article`、`raw=false` 的精简文章响应，原样透传 cursor 与 offset。执行器以 `has_more` 决定翻页，非内容卡片页不提前结束；保留每关键词最多 20 页与目标数量限制。

自定义小红书改接第三方网关（REQ-035，2026-12-29）：`xhs_custom.py` 不再请求本机 `xhs_im_console`，改为 `POST /api/xhs/search/notes` 与 `POST /api/xhs/notes/detail`，凭据取环境变量 `XHS_API_KEY`、请求不传 `account_id`；搜索层只有点赞数，所以仅「类型 + 点赞阈值」达标的笔记取详情，评论、转发与发布时间在详情回来后判定；翻页 4 秒、详情 2 秒，仅风控拦截降频重试一次；测试连接改探测网关首页频道接口。默认地址 `https://internal-api.retens.cn`，工具配置只保留可选 `baseUrl`。

采集诊断修复（BUG-007）：抖音 has_more 兼容布尔/数字/字符串 0、1，不再依赖解析条目非空；支持包装与直接视频对象，明显异常结构报解析错误。执行器对 has_more=true 的后续页检查分页位置重复/循环，抖音要求数值游标向前推进；搜索会话参数变化不能绕过游标保护。

费用预算：`Settings.COLLECT_MAX_PAGES` 默认 20，限定 1–100；新任务将值快照到子任务 diagnostics.pageLimit，各关键词独立预算。暂停继续沿用剩余请求次数与检查点，未处理完的页可重请求并去重，重请求计入预算；已完成关键词不重请求。本轮未修改生产配置、未提高默认值、未重跑历史批次。

诊断持久化：`collect_jobs.diagnostics` 为新增可空 JSON，记录关键词及总计的请求页数、解析/处理/过滤/去重/新增次数和停止原因。达到上限、正常耗尽可 done，异常/预算/停滞按是否已有审核项为 partial_done/failed；暂停不结单。旧数据 NULL 不回填；批次 total 是上限，子任务 total 是累计处理次数；500 不保证有 500 个唯一结果，AI 淘汰不减少采集数。完整字段见 `doc/tech/api.md`。

BUG-007 验证边界（2026-12-16）：后端代理全量 296 passed、2 条既有弃用警告、124.45 秒；使用内存 SQLite 与 HTTP/mock、外网拦截，不调用真实 TikHub/LLM。设置 `PYTHONDONTWRITEBYTECODE=1`，测试命令追加 `-p no:cacheprovider --tb=short`，临时浏览器脚本与截图仅在系统 Temp。manage.js 语法与 18 项离线断言、ego 合成数据验证通过。主代理已完成生产备份、diagnostics 可空 JSON 列迁移、历史记录不变核对及端口 8000 重启，真实列表/批次 4 详情显示 104/500、历史停止原因未保存、累计处理 139 次及 AI 1/99/4；旧 jobs 保持 diagnostics=NULL。新任务诊断写入和分页继续仍由隔离自动测试验证，未创建生产验证批次，历史终止原因仍未知；`create_all` 不升级已有表，DDL 已执行，不应重复迁移。详见 BUG-007 与 `doc/tech/database.md`。

原文与互动指标（REQ-019 当前；REQ-016/REQ-018 历史）：默认点击或 Enter 在用户手势内同步调用一次 `window.open` 打开独立窗口（`noopener,noreferrer`），`sourcePopupFeatures` 按父窗与可用屏幕请求最大 1100×800 的尺寸与位置；不再创建原文 iframe 或加载计时器。null 句柄不判定失败、不自动重试，只显示非阻塞提示与手动新标签链接。`sourceUrl/sourceLink/openSource/sourceLinkEvent` 保留安全校验与事件隔离，`engagementHtml` 继续供五视图复用完整标签和数字、未知值不伪造为零；REQ-016 旧开窗与 REQ-018 页内原文 iframe 只作历史证据。

完整图片与入库（REQ-018）：`coverImage/openImage/imageScale` 完整 contain 显示已有封面并提供缩放，图片和原文共用独立 reading-root 栈，保护底层人审草稿，支持逐层关闭/焦点恢复/滚动锁与路由清理。入库入口对有权限用户可见，必须先保存人工通过（已由 REQ-023 取消：未入库项可直接入库，确认入库即由后端记人工通过并写审核人与时间）；前端提交锁防重复请求，后端审核写入口共用有序行锁与刷新（REQ-024 起共六类，新增批量硬删除）。内部素材接口增加 coverUrl，沿用既有列，无迁移、无完整图集或全文补采。

REQ-018 验收与限制：前端合成 API 浏览器检查 104 项通过；后端内存 SQLite 全量 337 passed、2 既有 warnings、191.51s。主流程已在 8139 独立 SQLite 用真实后端完成草稿保留→保存复筛→入库→素材查询及串行重复跳过；此前确认无 running 批次后已重启 8000 并完成生产只读联调，未写生产审核/素材、未自动采集或调用收费上游/AI。真实抖音 iframe 未展示可读正文，不能凭 load 认定成功或唯一归因为 CSP/登录；第三方完整网站嵌入不可保证，已有封面和摘要不是完整图集/全文，保留限制说明和手动安全新标签退路，不绕过站点安全限制。MySQL 方言 SQL 与 SQLite 顺序测试不证明生产多连接竞争；运行收尾与证据见 REQ-018，本次仅同步文档，不重复代码或生产操作。

REQ-019 验收与限制（2026-12-16）：ego 空间 36 对生产 8000 只读浏览验收，默认入口同步开窗、`window.opener === null`、父页草稿保留、完整图片缩放、Esc 分层关闭、手动新标签退路、iframe 数 0 与真实抖音页面显示均通过。窗口尺寸与位置只是请求参数，ego 浏览器忽略并全屏打开，真实浏览器与操作系统也可能纠正；真实多显示器、200% 缩放与真实拦截设置未验收。详见 REQ-019。

渠道范围（REQ-015）：西瓜视频已移除渠道种子、工具种子、搜索目录和分页分支；当前初始化 9 个渠道、6 条搜索工具，解析支持抖音、小红书、B 站、微博、公众号、知乎。通用 `numberrange` 校验、参数构造与前端渲染、未登记解析器错误处理继续保留。生产已备份并事务删除 `platforms.id='xigua'` 与 `tools.id=3`，重启未补回，现为 9 渠道、6 工具，其他记录逐行未变；ego 实测采集、工具、预设、素材、审核、批次、概览均无西瓜视频。种子初始化本身不删除存量记录，本次清理为独立事务；验收及备份路径见 REQ-015。

新建采集条数（REQ-017）：前端标签为「每次采集条数」，初始与重置、后端 `BatchIn.limit` 缺省统一为 100。输入框右侧「上限建议不超过200条」仅为建议，不新增 max/上限校验或截断；保持批次上限语义、每页条数、分页预算及历史数据不变。预设执行仍默认 20、范围 1–200。REQ-025 起预设自带「每次采集条数」（存 `collect_presets.filters.limit`，1–200，新建缺省 20），执行预设为默认带出并可临时修改，历史预设回落 20，条数不写入批次 `filters`。复用现有表单 `.input`/`.hint`，无新增依赖或可复用能力；全量隔离测试 306 passed、2 既有 warnings，前端 12 项离线断言与三档合成浏览器通过；未触发收费请求、未重启生产服务，详见 REQ-017。

六渠道真实采集与稳定性（REQ-020，2026-12-16）：修复后真实复测 13 次 TikHub 与隔离 SQLite 端到端（5 个可用渠道各 1 次 TikHub + 1 次 AI）完成，采集→AI→审核→入库在隔离库通过；本轮修复 AI 输出被 `max_tokens` 截断（抢救已完整字段，必要时加倍重试一次）与历史评论入口未封堵（建批、续采 400）；全量回归 501 passed、1 条既有 warning。小红书真实请求仍为 HTTP 400（上游侧，未解决）；知乎跨页重复、微博/公众号互动计数全 0、抖音 `play_count` 为 0、B 站课程项无发布时间均为上游事实；六渠道自然耗尽、生产 MySQL 并发、多进程部署与崩溃恢复未验证。TikHub 复测阶段 18/18、真实 AI 6/6 已用满，详见 REQ-020。

审核项删除与列表范围（REQ-024，2026-12-22）：审核列表只返回待审批入库项，即未入库且人审状态不是 `ok`、不是 `drop`；人工已通过、人工已丢弃、已入库的项不再显示，AI 未通过与超时的项仍算待人工审批、继续显示。`status` 与 `counts` 收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout` 四项，其余取值返回 400。行内、工具栏批量与抽屉三处「丢弃」改为「删除」，先弹确认框再调 `POST /review/items/delete` 硬删除，不可恢复；已入库或已有 `materials.review_item_id` 指向的项由服务端跳过并写原因，素材与批次「已采」条数不变，`(platform, url_hash)` 唯一约束释放后同一链接可再次采集。抽屉不再有复筛结论下拉，保存只写标签与备注。验证：定向 `tests/test_review.py` 43 passed，全量 513 passed、7 skipped；隔离实例 8139 浏览器验收通过，未调用真实 TikHub/AI；生产 8000 已重启并做无损接口验证（不存在 id 与已入库 id 均跳过，审核项 166、素材 4、批次 9 前后一致），随后按用户要求对生产审核页全部待审批项执行了一次性硬删除（68 条），详见 REQ-024。

关键词库（REQ-033，2026-12-28）：新增「关键词库」菜单，页面分「关键词库列表」与「分类列表」两个页签；关键词条目只有关键词与所属分类，分类为多级树，新建与编辑可选父分类。后端新增 `keyword_categories`、`keywords` 两张表与 9 个接口（`backend/app/routers/keywords.py`），读 `collect.view`、写 `collect.run`，模糊匹配在应用层做包含匹配（忽略大小写与空白）；新建采集关键词输入框输入时防抖 200ms 调 `GET /keywords/suggest`，点选建议把输入框内容整体替换为所选关键词。验证：后端定向 14 passed、全量 611 passed、7 skipped，前端三个脚本 `node --check` 通过；生产 8000 已于 2026-12-28 重启建表并复核 DDL，浏览器验收通过且验收数据已清理，详见 REQ-033。

## 目录结构

```text
项目根目录
├── index.html            入口，按顺序引入脚本（`api.js` 在 `core.js` 之前，`rules.js` 在 `collect.js` 之前，`keywords.js` 在 `rules.js` 之后）
├── GLINT_ARCHITECTURE.md 生产落地蓝图：架构、数据库、业务流程
├── assets/
│   ├── data.js           window.DB 模拟数据 + AI_PROMPTS
│   ├── styles.css        全部样式
│   └── js/
│       ├── core.js       骨架、路由、登录、概览
│       ├── api.js        接口请求封装、token、错误提示
│       ├── breakdown.js  后台拆解任务（material_breakdown_tasks，运行中每 3 秒轮询、每秒更新计时，成功后起止时间存 breakdown_timings）、六层与分类型结果、模板库三页签；初筛沿用 enabled，拆解模型与提示词独立存入 breakdown_settings
│       ├── library.js    素材库、爆款库共用居中详情与爆款拆解入口（REQ-031）；视频仍属 article，material_videos 按素材一对一保存可空播放地址，封面和正文图保持独立
│       ├── rules.js      匹配规则区块（新建采集与条件预设共用，REQ-032）
│       ├── keywords.js   关键词库：关键词库列表与分类列表两个页签、增删改查与筛选分页（REQ-033）
│       ├── collect.js    新建采集（REQ-033 起关键词输入框带联想下拉）
│       ├── review.js     采集审核 + 条件预设
│       ├── manage.js     批次 / 工具 / 用户
│       └── models_apis.js 模型管理 / 开放 API
├── backend/              后端工程，结构见 ADR-001
└── doc/                  本文档体系，入口 doc/INDEX.md
```

| 目录 | 用途 |
|------|------|
| `assets/` | 静态资源：数据、样式、脚本 |
| `assets/js/` | 按功能拆分的页面脚本，全局函数，无模块化 |
| `backend/` | FastAPI 后端：`app/core`、`app/models`、`app/routers`、`app/seeds`、`app/seed.py`、`tests` |
| `doc/` | 文档体系 |

## 代码规范

| 项 | 约定 |
|----|------|
| 命名 | 页面视图 `<route>View()`；行渲染 `<name>Row()`；抽屉 `<name>Drawer()`；弹窗 `<name>Modal()`；样式类名小写连字符 |
| 点击事件 | `H['key']` 注册，节点写 `data-act="key"` |
| change 事件 | `CHANGE_HANDLERS['id']` 注册，节点写 `data-change="id"` |
| input 事件 | `INPUT_HANDLERS['id']` 注册，节点写 `data-input="id"` |
| 动态节点事件 | `innerHTML` 重建后的节点必须用原生 `document.addEventListener` 委托，`H` 注册对已渲染节点无效 |
| 格式化 | 2 空格缩进，模板字符串拼接 HTML |
| 错误处理 | 前端接口失败统一走 `assets/js/api.js` 的提示；后端统一返回内部包络 `{ code, message, data }` |
| 后端命名 | 路由文件 `app/routers/<域>.py`；表模型 `app/models/<表>.py`；入参与出参 Pydantic 模型内联在路由文件；权限依赖用 `require_perm('<权限点>')` |
| 注释 | 只在约定与坑点处写，不写描述性注释 |
| 文档先行 | 改代码前先读 `doc/INDEX.md` 与对应需求或缺陷记录，按文档定位到文件与符号；改完回写文档并追加 `doc/INDEX.md` 变更登记 |

## 禁止项

| 类型 | 内容 |
|------|------|
| 只读目录 | 无 |
| 禁改文件 | 无 |
| 禁止新增同类实现 | 见 `doc/tech/reuse.md` |
| 范围约束 | 每次采集只用一种模型 + 一个 Prompt 版本；全局只能启用一个模型，启用模型即采集审核阶段 AI 初筛所用模型；不得擅自扩大接口清单或新增设定 |
| 接口约束 | 内部 `/api/v1/*`，对外 `/open/v1/*`；不得新增 `doc/tech/api.md` 之外的接口 |
| 环境约束 | Python 解释器、虚拟环境与 pip 组件统一装在 `D:\python`，不得装到 C 盘 |
| 状态约束 | 入库前置条件为 `human.status === 'ok'` |
| 流程约束 | 无文档不开发；未回写文档视为任务未完成；定位优先级为反向索引 → 文档标注符号 → 范围内 Grep，禁止未读文档的全库扫描 |

## 关联文档

- 复用清单 `doc/tech/reuse.md`
- 术语表 `doc/tech/glossary.md`
- 接口文档 `doc/tech/api.md`
- 数据库表结构 `doc/tech/database.md`
- TikHub 端点调研 `doc/tech/tikhub.md`
- 需求 `doc/requirements/REQ-001.md`
- 决策记录 `doc/tech/decisions/ADR-001.md`
- 生产蓝图 `GLINT_ARCHITECTURE.md`
