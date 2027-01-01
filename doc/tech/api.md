# GLINT 拾光采集台 接口文档（按原型倒推）

REQ-031：POST `/api/v1/viral/import`（library.write）或 `/open/v1/viral/import`（materials.write），JSON `{"url":"小红书笔记链接"}`。内部 GET materials 支持 viral=true。素材增加 viral、stats.collects 和 images（有序正文图 URL），封面仍为 coverUrl。

开放导入使用 `Authorization: Bearer <API Key>`，复用限流配额，成功返回 `{code:0,data:素材摘要,rate_limit}`，不含内部备注、个人标记与审核信息。内部导入返回标准素材详情。支持小红书笔记长链、xhslink.com 和 xhslink.cn 短链。已导入笔记直接返回；不同短链首次解析仍可能计费。需启用小红书文章 API 工具并配置 TIKHUB_API_KEY，查询 `/api/v1/xiaohongshu/app_v2/get_note_detail`。图片本地静态地址相对站点根路径，部署须持久化 `assets/viral/`。错误包括 400 链接或配置错误、401/403 鉴权失败、429 限流、502/504 上游或下载失败。

| 项 | 内容 |
|----|------|
| 状态 | 已确认（首期实现范围见 `doc/requirements/REQ-001.md`，落地约定见 `doc/tech/decisions/ADR-001.md`） |
| 来源 | 由 `index.html` + `assets/js/*.js` + `assets/data.js` 的页面操作倒推 |
| 最后更新 | 2026-12-28 |
| 关联 | `GLINT_ARCHITECTURE.md`（表结构与业务流程）、`doc/tech/overview.md`（约束）、REQ-001、REQ-013、REQ-022、REQ-023、REQ-024、REQ-033、ADR-001 |

本文件只登记**原型上真实存在的页面操作**所对应的接口。原型没有的操作一律不写进清单，缺的能力集中放在第 9 节「待确认」。

## 1. 通用约定

| 项 | 约定 |
|----|------|
| 内部管理接口基址 | `/api/v1`（已确认，ADR-001） |
| 对外开放接口基址 | 生产 `https://api.glint.studio/v1`；本地单服务用 `/open/v1`（ADR-001） |
| 内部鉴权 | `Authorization: Bearer <JWT>`；权限按权限点判定，见第 2 节 |
| 对外鉴权 | `Authorization: Bearer <API Key>`，按 scope 判定 |
| 列表分页 | 入参 `page`、`size`；返回 `items`、`total` |
| 对外响应包络 | `{ code, data: { items, total, page, size }, rate_limit: { limit, reset, remaining } }` |
| 内部响应包络 | `{ code, message, data }`，`code` 为 0 表示成功（ADR-001） |
| 时间字段 | 原型用展示串（`12 分钟前`、`2026-12-09 14:20`），接口应返回标准时间戳，展示由前端格式化 |

### 状态枚举（以原型实际取值为准）

| 对象 | 字段 | 取值 |
|------|------|------|
| 审核项 AI 初筛 | `ai.status` | `pass`、`fail`、`timeout`（调用失败、超时、输出不是 JSON 时写入，REQ-013）；落库初始值 `pending` |
| 审核项人工复筛 | `human.status` | `pending`、`ok`、`drop` |
| 审核项最终状态 | `finalStatus` | `queued`、`in_review`、`dropped`、`library`（REQ-013） |
| 采集批次 | `status` | `running`、`paused`、`done`、`partial_done`、`failed`（`partial_done` 为采到部分后中断，REQ-013） |
| 采集工具 | `status` | `ok`、`warn`、`down` |
| 采集工具 | `kind` | 固定 `api`：工具管理只接关键词列表查询接口（REQ-008） |
| 模型 | `status` | `ok`、`offline`、`warn` |
| 模型 | `kind` | `ai-screen`、`human-assist` |
| API Key | `status` | `active`、`revoked` |
| 用户 | `status` | `active`、`disabled` |
| 用户 | `role` | `admin`、`operator`、`editor`、`viewer` |

## 2. 权限点

| 权限点 | 说明 | 控制路由或操作 |
|--------|------|----------------|
| `library.view` | 查看素材库与采集审核 | `dashboard`、`library`、审核队列与审核项详情（只读） |
| `library.write` | 维护素材与审核写操作 | 新增素材、入库、人工复筛、批量复筛、AI 重跑、AI 改判、批量删除审核项（REQ-024） |
| `collect.view` | 配置采集任务 | `collect` 向导（渠道目录与统一查询条件）、预设列表、关键词库列表与分类树、采集关键词联想（REQ-033） |
| `collect.run` | 执行采集与调度 | 「开始采集」、预设新建/修改/删除/执行、批次暂停与继续、关键词与分类的增删改（REQ-033） |
| `batch.view` | 查看采集批次 | `batches` 列表与详情 |
| `tools.manage` | 配置采集工具 | `tools`、`models`、`apis` |
| `users.manage` | 管理用户与权限 | `users` |

角色默认权限：`admin` 全部 7 项；`operator` 无 `users.manage`；`editor` = `library.view`、`library.write`、`batch.view`；`viewer` = `library.view`、`batch.view`。

## 3. 接口总览

| # | 方法 | 路径 | 说明 | 权限 | 原型操作 |
|---|------|------|------|------|----------|
| 1 | POST | `/auth/login` | 登录 | 公开 | `doLogin()` |
| 2 | POST | `/auth/logout` | 退出 | 登录 | `logout` |
| 3 | GET | `/auth/me` | 当前用户与权限 | 登录 | 页面初始化 |
| 4 | GET | `/dashboard/overview` | 概览统计 | `library.view` | `dashboardView()` |
| 5 | GET | `/meta/platforms` | 渠道列表 | 登录 | 多页读取 `DB.platforms` |
| 6 | GET | `/meta/tags` | 标签列表 | 登录 | 素材库、审核页 |
| 7 | GET | `/meta/permissions` | 权限点定义 | `users.manage` | 用户与权限页 |
| 8 | GET | `/materials` | 素材列表 | `library.view` | 素材库筛选 |
| 9 | GET | `/materials/{id}` | 素材详情 | `library.view` | `open-material` |
| 10 | POST | `/materials` | 补录素材 | `library.write` | `save-material` |
| 11 | PATCH | `/materials/{id}/star` | 收藏切换 | `library.view` | `star` |
| 12 | GET | `/collect/schema` | 渠道目录与统一查询条件 | `collect.view` | `collectView()`、工具页绑定配置 |
| 13 | GET | `/presets` | 预设列表 | `collect.view` | `presetsView()` |
| 14 | POST | `/presets` | 新建预设 | `collect.run` | `preset-save` |
| 15 | PUT | `/presets/{id}` | 修改预设 | `collect.run` | `preset-save` |
| 16 | DELETE | `/presets/{id}` | 删除预设 | `collect.run` | `preset-del-confirm` |
| 17 | POST | `/presets/{id}/run` | 执行预设，按渠道建批次并立即采集 | `collect.run` | `preset-run` |
| 18 | POST | `/collect/batches` | 落库生成批次并立即采集 | `collect.run` | `collect-submit` |
| 19 | GET | `/collect/batches` | 批次列表 | `batch.view` | `batchesView()` |
| 20 | GET | `/collect/batches/{id}` | 批次详情与进度 | `batch.view` | `batch-open` |
| 21 | POST | `/collect/batches/{id}/pause` | 暂停采集 | `collect.run` | `batch-pause` |
| 22 | POST | `/collect/batches/{id}/resume` | 继续采集 | `collect.run` | `batch-resume` |
| 23 | GET | `/review/items` | 审核队列 | `library.view` | `reviewView()` |
| 24 | GET | `/review/items/{id}` | 审核项详情 | `library.view` | `rev-open` |
| 25 | PATCH | `/review/items/{id}/human` | 人工复筛结果（REQ-024 起前端只保存标签与备注，固定提交 `pending`） | `library.write` | `rev-human-save` |
| 26 | POST | `/review/items/batch-human` | 批量人工复筛（REQ-024 起前端不再调用，接口保留） | `library.write` | 无 |
| 27 | POST | `/review/items/{id}/ai-rerun` | 重新跑 AI 初筛 | `library.write` | `rev-ai-rerun` |
| 28 | POST | `/review/items/{id}/ai-override` | 人工改判 AI 结论（`pass` / `fail`） | `library.write` | `rev-ai-override` |
| 29 | POST | `/review/items/ingest` | 审核项直接入库（入库即记人工通过，REQ-023） | `library.write` | `rev-ingest` |
| 30 | GET | `/tools` | 工具列表 | `tools.manage` | 工具页、采集向导选工具 |
| 31 | POST | `/tools` | 新增工具 | `tools.manage` | `save-tool` |
| 32 | PATCH | `/tools/{id}` | 保存工具配置 | `tools.manage` | `tool-save` |
| 33 | PATCH | `/tools/{id}/enabled` | 工具启用开关 | `tools.manage` | `tool-enabled` |
| 34 | POST | `/tools/{id}/test` | 测试连接 | `tools.manage` | `tool-test` |
| 35 | GET | `/models` | 模型列表 | `tools.manage` | `modelsView()` |
| 36 | PATCH | `/models/{id}` | 保存模型配置 | `tools.manage` | `md-save`、`md-kind` |
| 37 | PUT | `/models/{id}/enabled` | 设为唯一启用模型 | `tools.manage` | `model-enabled` |
| 38 | DELETE | `/models/{id}` | 删除模型 | `tools.manage` | `model-delete`、`md-delete` |
| 39 | POST | `/models/{id}/test` | 测试连接 | `tools.manage` | `model-test` |
| 40 | GET | `/api-keys` | API Key 列表 | `tools.manage` | `apisView()` |
| 41 | POST | `/api-keys` | 新建 API Key | `tools.manage` | `save-apikey` |
| 42 | POST | `/api-keys/{id}/rotate` | 重生成 Key | `tools.manage` | `md-regen` |
| 43 | GET | `/open-api/endpoints` | 对外接口清单 | `tools.manage` | `docs-ep` |
| 44 | GET | `/users` | 用户列表 | `users.manage` | 用户页 |
| 45 | POST | `/users` | 添加用户 | `users.manage` | `save-user` |
| 46 | PATCH | `/users/{id}/role` | 修改角色 | `users.manage` | `user-role` |
| 47 | PATCH | `/users/{id}/status` | 启用或停用 | `users.manage` | `user-status` |
| 48 | GET | `/roles` | 角色与权限 | `users.manage` | 用户页 |
| 49 | PUT | `/roles/{role}/perms` | 保存角色权限 | `users.manage` | `perm` |
| 50 | PUT | `/users/{id}` | 修改用户 | `users.manage` | `save-user` |
| 51 | DELETE | `/users/{id}` | 删除用户 | `users.manage` | `confirm-delete-user` |
| 52 | POST | `/models` | 新增模型 | `tools.manage` | `save-model` |
| 53 | PUT | `/models/{id}` | 修改模型信息 | `tools.manage` | `md-save` |
| 54 | DELETE | `/collect/batches/{id}` | 删除失败批次及其任务与审核项 | `collect.run` | `batch-delete`、`confirm-delete-batch` |
| 55 | GET | `/models/screen-prompt` | 读取 AI 初筛全局系统提示词 | `tools.manage` | `screenPromptCard()` |
| 56 | PUT | `/models/screen-prompt` | 保存 AI 初筛全局系统提示词（空白恢复默认） | `tools.manage` | `save-screen-prompt`、`confirm-reset-screen-prompt` |
| 57 | POST | `/review/items/delete` | 批量硬删除审核项（不可恢复，已入库跳过，REQ-024） | `library.write` | `rev-delete-open`、`rev-delete-submit` |
| 58 | GET | `/keywords/suggest` | 采集关键词联想（模糊匹配，缺省最多 10 条，REQ-033） | `collect.view` | `kwSuggestQuery()` |
| 59 | GET | `/keywords` | 关键词列表（模糊筛选、按分类含下级、分页，REQ-033） | `collect.view` | `loadKeywords()` |
| 60 | POST | `/keywords` | 新建关键词（REQ-033） | `collect.run` | `kw-save` |
| 61 | PUT | `/keywords/{id}` | 修改关键词（REQ-033） | `collect.run` | `kw-save` |
| 62 | DELETE | `/keywords/{id}` | 删除关键词（REQ-033） | `collect.run` | `kw-delete-confirm` |
| 63 | GET | `/keyword-categories` | 分类列表（层级深度优先，不分页，REQ-033） | `collect.view` | `loadKeywords()` |
| 64 | POST | `/keyword-categories` | 新建分类（REQ-033） | `collect.run` | `kw-cat-save` |
| 65 | PUT | `/keyword-categories/{id}` | 修改分类名称与父分类（REQ-033） | `collect.run` | `kw-cat-save` |
| 66 | DELETE | `/keyword-categories/{id}` | 删除分类（有下级或有关键词时 400，REQ-033） | `collect.run` | `kw-cat-delete-confirm` |
| 67 | GET | `/tools/logs` | 工具接口调用日志（最新在前，只读，REQ-036） | `tools.manage` | `loadToolLogs()` |

路径均相对内部基址 `/api/v1`。对外开放接口见第 8 节，不在上表内。

首期实现范围：第 4、5、8 节（认证、概览、元数据、素材库、工具、模型、开放 API、用户）。第 6、7 节已全部实现：条件预设、采集批次、采集审核三个菜单由 REQ-013 落地，`POST /collect/batches` 与 `POST /presets/{id}/run` 建好批次后立即在后台线程真实采集，详见 `doc/requirements/REQ-013.md`；`GET /collect/schema` 仍按 REQ-008，见 `doc/requirements/REQ-001.md` 与 `doc/requirements/REQ-008.md`。第 10 节（关键词库）由 REQ-033 新增，见 `doc/requirements/REQ-033.md`。

### 首期落地差异（REQ-001 / ADR-001）

首期实现时对上文做了以下补充或收紧，后续改动以本表为准。

| 位置 | 文档原述 | 实际落地 |
|------|----------|----------|
| `GET /meta/platforms` | 返回 `id`、`name`、`short`、`color`、`tint`、`kinds[]` | 追加 `status`：`active` 已接入、`reserved` 待接入（百度、谷歌为 `reserved`） |
| `GET /meta/tags` | 返回 `name`、`count` | 返回「标签字典 ∪ 素材实际标签」；`count` 按 `materials.tags` 实时统计 |
| `GET /dashboard/overview` | 字段表未含今日与成功率 | 追加 `todayCollected`（今日 UTC 条数）、`successRate`（本轮为 `null`）；`alerts` 由服务端按真实状态生成：待接入渠道一条、`status ≠ ok` 工具一条 |
| `GET /materials` | 分页 | `size` 默认 9；关键词与标签在应用层匹配（`tags` 为 JSON 列，SQL 侧匹配不到中文） |
| `PUT /models/{id}/enabled` | 无入参 | 可选 body `{"enabled": false}` 表示停用；停用最后一个启用模型返回 409；启用中的模型不能删除（REQ-010） |
| `POST /tools/{id}/test` | 刷新 `lastRun` | 真实探测该工具渠道的 TikHub 搜索端点（REQ-012），`ok` 刷新 `lastRun`，`warn` / `down` 不刷新；未配置 `TIKHUB_API_KEY` 时不发请求，返回「未配置」 |
| 对外接口路径 | 表内写 `/api/v1/...` | 生产域名不变；本地单服务实际前缀为 `/open/v1`（ADR-001）。`GET /open-api/endpoints` 返回的 `path` 仍按生产写法 `/api/v1/...` |
| 对外 `GET /materials/count` | 按平台、标签、时间统计 | `data.items` 为按平台分组的 `{platform, count}`，`data.total` 为命中总条数 |
| 对外鉴权状态码 | 未定义 | 缺 Key 或未知 Key 401；已吊销 403；scope 不足 403；限流或配额超限 429；`size` 上限 100 |
| 对外计数口径 | 未定义 | 鉴权通过即 `requests+1` 并写 `lastUsed`；403、429、404 再 `errors+1`；真正被服务才 `quotaUsed+1`；限流为单进程按 Key 每分钟窗口 |
| `POST /api-keys` | `rateLimit`、`quotaTotal` | `rateLimit` 同时接受整数与「60/分钟」文本，缺省 60；`quotaTotal` 缺省 18000，`0` 表示不限额 |
| `GET /users` | `online` | 定义为 `lastLogin` 在 15 分钟内 |
| `POST /users` | 邀请用户 | 入参加 `password`（必填），管理员直接设置初始口令，新用户可立即登录；角色传 `admin` 返回 400 |
| `PUT /users/{id}`、`DELETE /users/{id}` | 文档未定义 | REQ-002 新增，规则见第 8 节「用户与权限」 |
| `POST /models`、`PUT /models/{id}` | 文档未定义 | REQ-004 新增，规则见第 8 节「模型」；密钥落库、出参只回掩码、编辑留空不改；REQ-005 起密钥加密落库；REQ-006 起角色只保留 `ai-screen` 与 `human-assist`，`dimensions` 入参忽略 |
| `POST /models`、`PUT /models/{id}`、`PATCH /models/{id}` 的 `systemPrompt` | 模型上的系统提示词参与 AI 初筛 | REQ-022 起初筛提示词改为全局唯一配置，由 `GET/PUT /models/screen-prompt` 读写；模型上的 `systemPrompt` 入参与出参保留，但不再影响初筛，规则见第 8 节「模型」 |
| `POST /models/{id}/test` | 只读 `status`，`offline` 时 `success` 置 0 | REQ-009 起真实探测上游 `chat/completions` 并回写 `status`、`success`、`lastRun`，规则见第 8 节「模型」 |
| `DELETE /models/{id}` | 删除启用模型自动补位，全部删光后允许没有启用模型 | REQ-010 起启用中的模型与最后一个模型都不能删除，返回 409 且不补位，规则见第 8 节「模型」 |
| `PATCH /users/{id}/role`、`PATCH /users/{id}/status` | 返回更新后的用户 | 不能修改当前登录账号自身的角色与状态，返回 403 |
| `GET /collect/schema` | 返回渠道筛选维度数组 | REQ-008 起返回渠道目录与 6 项统一查询条件，见第 6 节 |
| `POST /collect/batches` | 入参含 `type`、`presetId` | REQ-008 起不接收 `type` 与 `presetId`，采集内容类型取工具配置，见第 6 节 |
| `GET /tools`、`POST /tools`、`PATCH /tools/{id}` | 工具无采集内容类型，类型四选一 | REQ-008 起工具绑定渠道与采集内容类型，`kind` 固定 `api`，见第 8 节 |
| `POST /presets`、`PUT /presets/{id}`、`DELETE /presets/{id}` | 权限 `collect.view`；`PUT` 是否合并 `filter` 待确认 | REQ-013 起写操作改为 `collect.run`；`PUT` 只覆盖传入字段，`filter` 只要传入任一键就整体替换；`DELETE` 保留批次与审核项，只把 `collect_batches.preset_id` 置空；REQ-025 起 `filter` 增加第 8 键 `limit`（每次采集条数 1–200），`PUT` 未传 `limit` 时保留已存条数 |
| `POST /presets/{id}/run` | 文档未定义 | REQ-013 新增，按渠道逐个建批次并立即采集；只有至少成功启动一个批次时 `runs` 才 +1，起不来的渠道写进 `skipped`，见第 6 节；REQ-025 起 `limit` 改为可选，未传时取预设条数（历史预设回落 20），条数不写入批次 `filters` 列 |
| `POST /collect/batches` | 只落库生成批次，初始 `paused`，同步写审核项 | REQ-013 起落库后立即在后台线程真实采集，初始 `running`，不再同步写审核项 |
| `GET /collect/batches` | `status` 取值 4 态 | REQ-013 起增加 `partial_done`；`counts` 按全部批次统计，不随 `status` 筛选变化 |
| `GET /collect/batches/{id}` | 返回批次对象，附带初筛概况 | REQ-013 起返回 `batch`、`progress`、`jobs`、`ai` 四段，规则见第 6 节 |
| `POST /collect/batches/{id}/pause`、`/resume` | 权限 `batch.view` | REQ-013 起改为 `collect.run`；暂停后后台线程停止采集，批次停在 `paused` 不结单 |
| `GET /review/items` | `status` 取值 6 项 | REQ-013 起增加 `ai_timeout`、`human_drop`、`dropped`，并新增 `batchId` 入参；REQ-024 起只返回待审批入库项，`status` 收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout`，`counts` 只含这四项 |
| 审核写操作 | 权限 `library.view` | REQ-013 起人工复筛、批量复筛、AI 重跑、AI 改判全部改为 `library.write`；REQ-024 起批量删除审核项同为 `library.write` |
| `POST /review/items/batch-human` | 标记 OK 时强制改写 AI 结论 | REQ-013 起不改写 AI 字段，只写人工侧并置 `human_ai_override` |
| `POST /review/items/{id}/ai-override` | 强制覆盖为 `pass` | REQ-013 起可覆盖为 `pass` 或 `fail`，覆盖原因与时间单独留痕，模型快照保留 |
| `POST /review/items/ingest` | 不满足前置条件的项拒绝并返回原因 | REQ-013 起任一项不合格即整体返回 400 且一条都不入库；REQ-023 起不再校验人工复筛状态，只有不存在的 id 整体返回 400，入库即把人审记为通过并写审核人与时间；已入库的项跳过并写原因 |
| 已入库审核项 | 文档未定义 | REQ-013 起 `finalStatus = library` 的审核项不可再改：人工复筛、AI 重跑、AI 改判返回 400，批量复筛跳过并写原因 |
| `GET /materials` | 素材字段无来源信息 | REQ-013 起追加 `source{reviewItemId, batchId, presetId, aiModel, aiScore, ingestedAt}`，手动补录与种子素材为 `null` |
| 9.3 各项 | 吊销 Key、`materials.write` 与 `batches.read` 对应接口 | 本轮未实现 |

## 4. 认证、概览与元数据

### POST `/auth/login`

- 入参：`email`、`password`
- 校验：邮箱忽略大小写匹配；`status === 'disabled'` 拒绝登录
- 返回：`id`、`name`、`email`、`role`、`perms[]`
- 原型说明：登录页的演示账号填表按钮（`demo-login`）已在 REQ-003 移除，不落接口；「忘记密码」只有提示，不落接口

### POST `/auth/logout`

无入参，返回成功标识。

### GET `/auth/me`

返回当前用户 `id`、`name`、`email`、`role`、`perms[]`，供路由权限判断与左侧栏导航渲染。

### GET `/dashboard/overview`

| 返回字段 | 内容 |
|----------|------|
| `materialTotal` | 素材总量 |
| `weeklyGrowth` | 本周新增 |
| `weekly[]` | `label`、`value` |
| `platformDist[]` | `id`、`count` |
| `runningBatches`、`pausedBatches` | 批次计数，左侧栏导航徽标用 `runningBatches` |
| `recentBatches[]` | 前 4 条，字段同批次列表 |
| `alerts[]` | 概览提示文案；原型是写死的一句「有 1 个批次正在采集，B 站解析器验证码拦截率上升，建议查看工具状态。」，是否由服务端生成待确认 |

原型中「今日已采集 236」「成功率 97.4%」「本周 +96」为硬编码，接口需由服务端真实统计，字段名待确认。

### GET `/meta/platforms`

返回 `id`、`name`、`short`、`color`、`tint`、`kinds[]`。`kinds` 保留渠道字典与历史类型，不代表当前采集器已实现评论；可选能力以 `/collect/schema` 为准（REQ-020 当前仅 article）。

### GET `/meta/tags`

返回 `name`、`count`。

### GET `/meta/permissions`

返回 `key`、`label`、`hint`。

## 5. 素材库

REQ-031 二期（内部接口）：GET /materials 支持 decomposition=all|pending|done；GET /breakdown/pending-count 仅计爆款。GET /materials/{id}/breakdown 返回 fields、clips、tplId、aiSummary；POST 同路径传 duration（可空秒数），成功复用已存结果。POST /materials/{id}/summary 单独生成一句话；POST /materials/{id}/template 创建唯一草稿。GET /templates 列表，PATCH /templates/{id} 传 action=enable|disable|use，仅已启用可复用。读取需 library.view，写入需 library.write。

GET/PUT /models/breakdown-setting 需 tools.manage，modelId 与 systemPrompt 按传入字段分别更新，null 分别取消分配、恢复默认。初筛沿用原模型启用和 screen-prompt 接口。

REQ-037（视频拆解）：入口不变，POST /materials/{id}/breakdown 由后端按内容判定图文还是视频，图文行为与字段不变。判定顺序是素材已存直链按视频，否则用素材链接或分享文案调 parse-video：解析出视频直链按视频拆解，只解析出图集按图文拆解；解析不了时素材已有视频记录的按解析阶段失败，否则回退文本拆解且不算失败。视频素材走解析 → 下载 → 分析 → 抽帧 → 模型 → 落库；阶段进度只在进程内维护，`task` 在 `status`、`error` 之外按需带 `stage`（`parse` 解析、`download` 下载、`analyze` 分析、`frames` 抽帧、`model` 模型、`persist` 落库），没有阶段时不返回该字段；解析、下载、分析、抽帧任一阶段失败时 `error` 带「<阶段>阶段失败：」前缀。视频拆解结果的 `clips` 在 `duration`、`first3`、`segments` 之外带 `visual`（是否做了画面分析）与 `analysis`（`视频元数据`、`场景切点（秒）`、`音量（dB）`、`抽帧时间点（秒）`、`画面拼图`，回退时另有 `画面分析`），时长优先用 ffprobe 实测值。接口与日志都不返回视频直链和临时文件路径。

REQ-038（拆解结果删除）：DELETE /materials/{id}/breakdown 需 library.write，只删除该素材的拆解结果、用时记录与遗留的失败任务记录，素材、模板、一句话总结与视频记录保留，删除后素材回到待拆解；任务 running 时返回 409，素材不存在或没有拆解结果返回 404。

REQ-039（拆解片段）：GET /materials/{id}/breakdown/clips/{key} 需 library.view，按拆解结果 clips.files 登记的相对路径返回 video/mp4 文件（键为 first3 或片段序号）；没有登记、路径不合法或文件不存在返回 404。片段在视频拆解时用 ffmpeg 从原视频截取（开头 3 秒加每 5 秒一段），登记在 clips.files，clips.clipNote 说明未截取的原因；片段数超过 VIDEO_CLIP_MAX_COUNT 时只截取前 N 个。

### GET `/materials`

| 入参 | 取值 |
|------|------|
| `q` | 关键词，命中 `title`、`author`、`content`、`note`、`tags` |
| `platform` | `all` 或渠道 id |
| `type` | `all`、`article`、`comment` |
| `tag` | `all` 或标签名 |
| `batch` | `all` 或批次 id |
| `sort` | `new`（默认）、`hot`（按 `stats.likes` 降序）、`old`（按 `collectedAt` 升序）、`title` |
| `page`、`size` | 分页；原型网格标注每页 9 条 |

返回 `items[]` 与 `total`。素材字段：`id`、`platform`、`type`、`cover`、`coverUrl`、`title`、`author`、`tags[]`、`content`、`url`、`note`、`batch`、`stats{likes, comments, shares}`、`collectedAt`、`starred`、`source{reviewItemId, batchId, presetId, aiModel, aiScore, ingestedAt}`。

`source` 为审核入库的来源留痕（REQ-013）：`reviewItemId` 审核项 id、`batchId` 采集批次 id、`presetId` 条件预设 id、`aiModel` 初筛模型名、`aiScore` 初筛分数、`ingestedAt` 入库时间。手动补录与种子素材这 6 个字段均为 `null`。

`coverUrl`（REQ-018）为始终存在的 `string | null` 字段，原样返回现有 `materials.cover_url`，不替换原有数字 `cover`。审核入库沿用审核项 `cover_url`；历史空值返回 `null`，存量空串仍为 `""`。列表、详情、新建和收藏响应共用此序列化；本轮不扩展补录入参，手动新建的 `coverUrl` 为 `null`。仅内部 `/api/v1` 素材接口增补字段，对外 `/open/v1` 契约不变；无迁移、无历史回填、无图片下载/探测/代理。API 返回原始采集地址，不保证地址安全或图片可访问，展示端仍必须执行 HTTP/HTTPS 校验和 HTML 属性转义，不能直接信任该字符串。

展示边界（REQ-019 当前；REQ-018 历史）：当前已有封面与内容摘要不是完整图集/全文；原文默认在用户手势内同步打开独立窗口（`noopener,noreferrer`），不再创建页内 iframe，也不新增全文、图集采集或网页代理接口。第三方网站能否正常显示由站点与浏览器决定；窗口尺寸与位置只是开窗请求参数，浏览器与操作系统可能纠正。前端保留限制说明与手动安全新标签退路，不绕过 CSP/X-Frame-Options、登录或防盗链限制。

### GET `/materials/{id}`

返回单条素材，字段同上。

### GET `/materials/{id}/comments`（REQ-030）

`library.view`；不传 `parentId` 查顶层，传入则查该评论的直接回复。`page` 从 1 开始，`size` 默认 20、上限 100。返回 `items`（id、parentId、author、content、likes、publishedAt、replyCount）、`page`、`size`、`total`（本层）、`collectedTotal`（本素材全部已采集评论含回复）。按 id 升序，素材或指定父评论不存在返回 404。

### POST `/materials`

补录素材，权限 `library.write`。

- 入参：`platform`、`type`、`title`（必填）、`author`、`content`、`url`、`note`、`tags[]`、`batch`
- 返回：新建素材完整字段，`stats` 初始为 0，`starred` 为 `false`，`coverUrl` 为 `null`，`source` 各字段为 `null`
- 副作用：素材总量加 1

### PATCH `/materials/{id}/star`

入参 `starred`（布尔），返回最新完整素材（含 `coverUrl`），不改封面。入参缺省时翻转收藏状态。

## 6. 采集、预设与批次

### GET `/collect/schema`

渠道目录与统一查询条件，权限 `collect.view`（REQ-008）。

- 入参：`platform`（可选）；`type` 不再使用
- 不传 `platform`：返回 `{"channels": [{ platform, name, endpoint, keywordParam, pagination, contentTypes[{ value, label }] }]}`，只含有关键词列表查询接口的渠道（6 个：抖音、小红书、B 站、微博、公众号、知乎，端点见 `doc/tech/tikhub.md`）；渠道字典里没有搜索端点的渠道不在其中。西瓜视频已由 REQ-015 移除
- 传 `platform`：在 `channels` 外追加 `conditions` 数组，固定 6 项且顺序固定：关键词 `keyword`、排序 `sort`、发布时间 `publishTime`、内容垂类 `contentType`、时长 `duration`、每页条数 `pageSize`
- 条件项字段：`key`、`label`、`type`、`required`、`supported`、`param`、`options[]`、`ph`、`unit`、`note`、`default`；渠道不支持的条件 `supported: false`、`param` 为 `null`、`options` 为空，向导据此禁用
- `type` 取值 `text`、`select`、`number`、`daterange`、`numberrange`；`select` 的 `value` 均为字符串；区间条件提交 `{start, end}` 或 `{min, max}`。`numberrange` 保留为通用校验与渲染能力，当前六渠道未配置该类型
- 非目录渠道返回 400「该渠道没有关键词列表查询接口」
- REQ-020：`contentTypes` 只返回已实现的 `article`，不再提供评论采集选项；公众号 `contentType` 垂类只允许 `article`，提交 all/account/video/sticker 等非文章值明确返回 400。知乎设置排序/垂类时自动加 `search_source=Filter`。

### GET `/presets`

预设列表，权限 `collect.view`。

- 入参：`limit`（可选，1–100），按创建时间倒序取前 N 条；采集向导第 1 步只取前 4 条
- 返回：`{"items": [...]}`，每项 `id`、`name`、`icon`、`color`、`scope`（`article`、`comment`）、`channels[]`、`desc`、`filter{keyword, publish, likes, views, upvotes, zone, notes, limit, rules}`、`author`、`createdAt`、`runs`
- `filter` 只含保存时传入的键，空串不落库；REQ-025 起 `limit` 始终返回：新建预设落 20，历史预设没有该键时回落 20；REQ-032 起 `rules` 只在预设配置了匹配规则时返回，结构为 `[{name, terms[]}]`

### POST `/presets`

新建预设，权限 `collect.run`。

- 入参：`name`（必填，去空格后 1–64 字）、`desc`、`scope`（只支持 `article`，缺省 `article`；comment 返回 400「评论采集尚未实现」）、`channels[]`（必填，至少一个且必须存在于渠道表，重复项去重）、`icon`（缺省 `filter`）、`color`（缺省 `#3b82f6`）、`keyword`、`publish`、`likes`、`views`、`upvotes`、`zone`、`notes`、`limit`（每次采集条数，可选，1–200 的整数，缺省 20）
- `filter` 只取本次显式传入的键：整型键 `likes`、`views`、`upvotes` 必须为非负整数，否则 400；文本键去空格后为空则不写入
- REQ-025：`limit` 写入 `collect_presets.filters` JSON，不改表结构；未传落 20，显式传入非 1–200 的整数（含 `null`）返回 400「每次采集条数必须为 1–200 的整数」
- REQ-032：可选 `rules`（匹配规则，`[{name, terms[]}]`）写入 `collect_presets.filters` JSON 的 `rules` 键，不改表结构；规则最多 20 条、每条最多 30 个词条、每个词条与规则名称最多 30 字，空词条丢弃，没有有效词条的规则整条丢弃，全部为空则不落库；格式错误或超限返回 400
- 返回：新建预设，`runs` 初始为 0，`author` 取当前登录用户

### PUT `/presets/{id}`

修改预设，权限 `collect.run`。

- 入参与新建相同，全部可选；预设不存在 404
- 规则：只覆盖本次传入的字段，未传字段保留；`filter` 只要传入任一键就整体替换为本次传入的键
- REQ-025：`filter` 被整体替换时未传 `limit` 则保留已存条数，历史预设没有该键时回落 20；显式传入的 `limit` 仍按 1–200 校验
- REQ-032：显式传 `rules` 时整体替换已存规则，传空数组或空规则即清空；未传 `rules` 时保留已存规则（`filter` 被整体替换时同样保留）
- REQ-020：显式改 scope 为 comment 拒绝；已有评论预设仍可读取、改其他字段或删除，不自动改写历史 scope，不能执行。
- 返回：更新后的预设

### DELETE `/presets/{id}`

删除预设，权限 `collect.run`。

- 规则：引用该预设的批次与审核项保留，只把批次的 `preset_id` 置空；预设不存在 404
- 返回：`{"id": 预设 id, "deleted": true}`

### POST `/presets/{id}/run`

执行预设，权限 `collect.run`。

- 入参：`limit`（可选，每个渠道本次的采集条数上限，范围 1–200，越界 422）；REQ-025 起未传时取预设 `filter.limit`，历史预设没有该键时回落 20，显式传入时按传入值
- 规则：
  - REQ-020：历史评论预设在建批前返回 400「评论采集尚未实现，历史评论预设不能执行」，runs、历史记录不变
  - 预设 `filter.keyword` 为空返回 400「预设没有配置关键词，无法执行」
  - 按 `channels[]` 逐个渠道处理：渠道不在目录内记 `skipped`「该渠道没有关键词列表查询接口」；没有绑定该渠道、已启用且内容类型与 scope 一致的工具记 `skipped`「该渠道没有启用且已配置采集内容类型的工具」；同类型中取 id 最小的，不再降级到其他类型工具
  - 查询条件按渠道补齐必填项的缺省值，关键词取预设关键词；条件校验不过记 `skipped` 并写原因
  - REQ-032：预设的匹配规则移入批次查询条件 `conds.rules`，不写入批次 `filters` 列；规则为空时批次不带 `rules` 键
  - 批次名 `{预设名} · {渠道名}`，批次带 `presetId`，预设的阈值条件（点赞、播放、赞同与「近 N 天」）在采集端过滤
  - 只有成功启动至少一个批次，预设 `runs` 才 +1；一个都没启动时整体回滚，`runs` 不变
- 返回：`{"batches": [批次对象], "skipped": [{channel, reason}]}`；提示「已启动 N 个批次」或「没有可启动的渠道」

### POST `/collect/batches`

落库生成批次并立即采集，权限 `collect.run`。

| 入参 | 说明 |
|------|------|
| `channel` | 渠道 id，必须在 `/collect/schema` 目录内 |
| `tool` | 工具 id，必须绑定该渠道、已启用、已配采集内容类型 |
| `conds` | 查询条件，键取自 `/collect/schema` 的 `conditions[].key`；渠道不支持的条件传了返回 400；REQ-032 起可带 `rules`（匹配规则，`[{name, terms[]}]`），只做本地过滤、不作为上游入参，格式错误或超限返回 400 |
| `mode` | 固定 `api` |
| `limit` | 本次采集条数上限，缺省 20，须 ≥ 1；新建采集页面建议不超过 200，但本接口不新增 200 硬限制（REQ-017），显式 201/500 原样保留 |
| `name` | 批次名，缺省 `{渠道名} · {关键词}`，截断 128 |

- 不接收 `type` 与 `presetId`：采集内容类型取工具配置，客户端传入的 `type` 被忽略
- 校验顺序：渠道 → `mode` → `limit` → 工具（不存在 404；不属于该渠道、未启用、未配内容类型 400；内容类型为 `comment` 400「评论采集尚未实现，不能绑定或执行评论工具」）→ 条件。评论守卫在落库之前执行，命中时不产生批次、不启动线程（REQ-020 主流程补齐）
- 条件值校验：`select` 必须在该渠道选项内；`number` 为正整数；`daterange` 起止都必填且起点不晚于终点；`numberrange` 可只填一边且最小值不大于最大值
- 落库后立即在后台线程真实采集（REQ-013），接口同步返回批次对象，提示「批次已创建并开始采集」
- 返回批次对象：`id`、`name`、`platform`、`type`、`mode`、`tool`、`toolName`、`endpoint`、`status`、`collected`、`total`、`startedAt`、`finishedAt`、`createdAt`、`duration`、`owner`、`filters`、`aiModel`、`promptVersion`、`presetId`、`error`、`diagnostics`（BUG-007 增量字段，新建响应为 `null`）
- 出参 `filters` 是归一化后的查询条件；预设执行时带入的阈值条件单独落在批次的 `filters` 列，不在出参里；REQ-025 起预设执行的条数只作为批次 `total` 上限，不写入 `filters` 列；REQ-032 起 `rules` 随 `conds` 落库并出现在出参 `filters` 里（规范化后的规则），不写入批次 `filters` 列
- 批次初始 `status` 为 `running`、`collected` 为 0、`startedAt` 为落库时间、`presetId` 为 `null`、`finishedAt` 与 `duration` 与 `error` 为 `null`；**初筛模型由服务端确定**：取全局唯一启用的模型，无启用模型时 `aiModel` 为 `null`
- 结单规则：达到上限或全部关键词正常耗尽记 `done`（含空结果）；预算截断、游标停滞、解析/上游失败时，已有审核项记 `partial_done`，无审核项记 `failed`；子任务同步同一结单状态；回写 `finishedAt`、`duration` 与 `error`。`done` 不代表达到上限，以诊断 `targetReached` 区分（BUG-007）。

REQ-020 评论入口现状：工具/预设入口拒绝评论、schema 不再展示评论；主流程已在 `create_batch` 与 `resume_batch` 补守卫，历史已启用评论工具直接建批、已有评论批次继续执行均返回 400 且不改批次状态、不启动线程。客户端额外 `type` 字段仍被忽略，内容类型只取工具配置。历史评论工具、评论预设、评论批次记录未删除或自动改类型。

### GET `/collect/batches`

批次列表，权限 `batch.view`。

- 入参：`status`（`all`、`running`、`paused`、`done`、`partial_done`、`failed`）、`page`（≥ 1）、`size`（1–100，缺省 20）；状态不合法返回 400「批次状态不合法」
- 返回：`items[]`（字段同批次对象）、`total`（当前筛选条件下的条数）、`counts`（各状态计数加 `all`，按全部批次统计，不随 `status` 变化）
- 排序：按创建时间倒序，同时间按 id 倒序

### GET `/collect/batches/{id}`

批次详情，权限 `batch.view`；批次不存在 404。

- 返回四段：
  - `batch`：批次对象
  - `progress`：`collected`、`total`、`status`、`duration`，前端可轮询
  - `jobs[]`：子任务 `id`、`channel`、`status`、`total`、`collected`、`error`、`startedAt`、`finishedAt`、`diagnostics`；`total` 是累计处理条目次数，不是采集目标
  - `ai[]`：该批次审核项按模型与提示词版本聚合的 `model`、`provider`、`promptVersion`、`total`、`pass`、`fail`、`timeout`、`pending`、`passRate`（`pass / (pass + fail)`，没有已筛样本时为 `null`）与最多 3 条样本 `samples[]`（字段同审核项）

### 采集诊断（BUG-007，增量兼容）

列表 `items[].diagnostics`、详情 `batch.diagnostics` 与对应渠道 `jobs[].diagnostics` 使用同一结构，旧字段不删除。当前每批次一个渠道；列表一次批量查询本页子任务，不逐批追加查询。无记录/历史诊断为空时返回 `null`，读取不回填。

| 字段 | 语义 |
|------|------|
| `version` | 当前 1 |
| `pageLimit` | 首次执行的每关键词请求上限快照；服务配置 `COLLECT_MAX_PAGES`，默认 20、范围 1–100 |
| `completeHistory` | 新任务为 true；历史暂停任务开始新诊断时若已有处理/采集数则 false，统计不包含之前的未知历史 |
| `stopReason` | `target_reached`、`upstream_exhausted`、`page_cap`、`cursor_stalled`、`parse_error`、`upstream_error`、`paused`；REQ-020 worker 增加 `worker_error`（意外执行异常）、`model_snapshot_error`（模型快照不可用）；执行中可以为 null |
| `targetReached` | 采集阶段汇总时已采数是否达到批次上限；暂停可保留已结束采集阶段的结果，不代表整个流程结单 |
| `counts` | `requestedPages`、`parsed`、`processed`、`filtered`、`deduplicated`、`inserted`，均为非负累计整数；REQ-032 起配置了匹配规则的批次另有 `ruleMissed`（规则未命中），无规则的批次不含该键 |
| `keywords[]` | 按输入顺序排列的 `keyword`、`stopReason`、`counts`；未执行/执行中的关键词原因 null，计数为实际值 |

- 请求页数包含失败请求；解析数只计成功解析整页的内容，不含非内容卡片；处理数仅计实际进入过滤/去重/新增的条目，满足 `processed = filtered + deduplicated + inserted`（REQ-032 起配置了匹配规则的批次为 `processed = filtered + ruleMissed + deduplicated + inserted`）。达到上限或暂停后未处理的页内条目仍可计入 parsed，因此 parsed 可大于 processed。
- 顶层 counts 是关键词计数之和；AI 初筛的 pass/fail/timeout 与采集统计独立，AI 不通过不扣减 collected/inserted。
- 全批达到上限时原因优先为 `target_reached`；否则按 `parse_error > upstream_error > cursor_stalled > page_cap` 选取异常原因，全部正常结束才是 `upstream_exhausted`。关键词已截断时，另一个关键词耗尽不能把批次判为全部正常完成。
- 请求/解析错误沿用立即结束采集的行为，其余尚未执行关键词保留 null；页预算/游标保护结束当前关键词，可继续后续关键词。顶层最终达到上限可以 done，同时保留早先关键词的截断原因。
- 不返回内部游标状态、已访问游标、上游原始响应、诊断内部错误字段或 REQ-020 的 `_modelSnapshot` 加密字段；错误文案仍通过既有 `error` 提供。历史批次 4 不填诊断、不改数量或状态，前端显示「历史记录未保存停止原因」。
- REQ-020：意外异常先回滚当前事务，再按已提交审核项数量结为 `failed`/`partial_done`，批次与子任务同步计数、终态、错误及完成时间；不写原始异常文本，不自动重试可能已计费的请求。重复 URL 唯一键冲突只回滚插入保存点，计入 deduplicated；其他约束失败不当作重复成功。数据库持续不可写或进程被强杀不在可持久化结单保证内。
- REQ-020 解析修复：B站内层业务码、微博 parse_success=false、知乎 error、各渠道缺失/畸形列表不再当正常空页。显式仍有下一页时不依赖有效内容数；微信/小红书/知乎重复位置保留 has_more 交现有 worker 判 cursor_stalled，非法/缺失游标及数字位置回退报 parse_error，B站响应页码与请求不一致报 parse_error。微博样本 pagination={} 仍以原始 results 是否为空推断结束，没有声称线上耗尽规则已验证。

### POST `/collect/batches/{id}/pause`

暂停采集，权限 `collect.run`。

- 规则：只有 `running` 批次可以暂停，否则 400「只有执行中的批次可以暂停」；批次不存在 404
- 副作用：批次和已存在的子任务置为 `paused`，已有诊断顶层原因置 `paused`；后台线程在下一页/条或初筛检查点停止，不正常结单，不写 `finishedAt` 与 `duration`。已经登记预算的采集请求或已开始的模型调用不能撤销；模型结果可落库，未完成采集页保留检查点。正在采集的关键词由线程记录 paused，已完成采集阶段的关键词原因保留；没有诊断时不伪造统计。
- 返回：最新批次对象，提示「批次已暂停」

### POST `/collect/batches/{id}/resume`

继续采集，权限 `collect.run`。

- 规则：只有 `paused` 批次可以继续，否则 400「只有已暂停的批次可以继续」；批次不存在 404；批次 `type` 为 `comment` 返回 400「评论采集尚未实现，历史评论批次不能继续」，状态保持 `paused`、不启动线程（REQ-020 主流程补齐）
- 副作用：批次/子任务置为 `running`，已有诊断顶层原因清为 null，`startedAt` 为空时补当前时间；按已落库条数、关键词检查点续采。REQ-020 启动前登记单批执行者，已有线程时记录继续意图，由旧线程结束本轮后交接，不并行开启第二个执行体。预算快照及累计计数不重置，已结束关键词不再请求；页中暂停时重请求未完成页、按链接去重，重请求也消耗剩余页数。采集已结束而初筛暂停时只继续待初筛项，最终停止原因按持久化关键词结果恢复，不遗留 null。
- 返回：最新批次对象，提示「批次已继续」

### DELETE `/collect/batches/{id}`

删除失败批次，权限 `collect.run`（REQ-021）。

- 规则：只有 `failed` 批次可以删除，否则 400「只有失败的批次可以删除」，不改任何数据；批次不存在 404；未登录 401、无 `collect.run` 403
- 副作用：与暂停/继续共用单批控制锁；同一事务内先按 `batch_id` 删除该批次全部 `collect_jobs`，再删除全部 `review_items`，最后删除批次行。表间无数据库外键，必须显式按 `batch_id` 清理，不能只删批次行。删除不可恢复
- 保留：`materials` 不删除；已入库素材的 `review_item_id` / `source_batch_id` 继续指向已删除记录，素材仍可查询，不因批次删除被拒
- 返回：`data` 为 `{ id, deletedJobs, deletedReviewItems }`，提示「批次已删除」；前端必须二次确认并写明连带删除范围

REQ-020 worker 模型固定与部署边界：首次 worker 执行、任何上游请求之前，以现有 Fernet 能力加密完整模型配置（ID、名称、地址、模型标识、凭据、Prompt、参数及初始不可用原因），保存到现有 `collect_jobs.diagnostics._modelSnapshot`；续采只解密该快照，不再读取当前启用模型，首次模型不可用也不会在续采时自动改用新模型。已执行旧任务没有快照，或快照损坏/加密密钥失效时，在新请求之前以 `model_snapshot_error` 结单，不能从模型名称猜回历史 Prompt，需新建批次。仅执行了暂停、尚未被 worker 执行过的新任务可首次建立快照。接口白名单不暴露内部快照，已有审核项公开 Prompt 快照契约不变。无新列、无 DDL、无历史回填，沿用已有 diagnostics 列；上线须由主流程在无活跃任务时协调重载，不能把进程内锁热替换到旧线程。互斥与控制锁只保证单进程，未实现多进程租约、崩溃自动恢复或工具级限流/并发配置执行；真实 MySQL 多连接竞争未验证。本分工仅离线验证，不操作生产/收费服务。

## 7. 采集审核

REQ-018 写入保护：入库、单条/批量人工复筛、AI 重跑与 AI 改判统一通过 `_lock_items`，对去重后的审核项 ID 升序逐条按主键执行 `SELECT ... FOR UPDATE`，刷新会话中可能过期的对象，再校验和修改，锁保持到事务提交或回滚。读取接口不加写锁。批量入库/复筛按 ID 首次出现的顺序处理和返回原因，同一 ID 仅计数一次；加锁顺序与响应顺序分离。AI 重跑在调用期间持锁，可能延长其他同项写请求等待；未新增锁等待/死锁自动重试。保护范围为上述审核路由，不代表后台 worker 或任意直接数据库写入均采用相同协议。

### GET `/review/items`

审核队列，权限 `library.view`。

| 入参 | 取值 |
|------|------|
| `status` | `all`、`ai_pass`、`ai_fail`、`ai_timeout`（REQ-024 起只接受这四项，其余取值 400） |
| `presetId` | `all` 或预设 id |
| `batchId` | 批次 id，可选 |
| `q` | 关键词，命中 `title`、`author`、`content`、`ai.reason`、`human.note` |
| `page`、`size` | 分页，`size` 1–100，缺省 20 |

- 列表范围（REQ-024）：只返回待审批入库项，即 `finalStatus != library` 且 `human.status` 不是 `ok`、不是 `drop`；人工已通过、人工已丢弃、已入库的项一律不返回，AI 初筛不通过与超时的项仍算待人工审批，继续返回
- 去重（REQ-026）：与素材库同渠道同链接的项不返回，即 `materials` 中存在 `platform` 相同且 `url` 全等的素材时该项不进列表；`items`、`total`、`counts`、`modelDistribution` 与分页都基于去重后的集合；其他渠道的同链接素材不算重复，`materials.url` 为空不隐藏任何项；列表只隐藏不删数据，按 id 取详情不受影响
- 校验：`status` 不在枚举内返回 400「状态取值不合法」；`presetId` 不是整数返回 400「预设 id 不合法」
- 筛选口径：`ai_pass`、`ai_fail`、`ai_timeout` 按 `ai.status` 在待审批入库项内再筛一层；`all` 不再按 `human.status` 或 `finalStatus` 过滤
- 关键词在应用层匹配（忽略大小写）；`counts` 与 `modelDistribution` 按关键词、预设、批次筛选并与素材库去重后的待审批入库项统计，不随 `status` 变化
- 返回：
  - `items[]`：当前状态筛选并分页后的审核项
  - `total`：当前状态筛选后的条数；`page`、`size`
  - `counts`：`all`、`ai_pass`、`ai_fail`、`ai_timeout`（REQ-024 起只保留这四项；AI 未初筛的项只计入 `all`）
  - `modelDistribution[]`：按模型与提示词版本聚合的 `model`、`provider`、`promptVersion`、`total`、`pass`、`fail`、`timeout`、`pending`、`passRate`
- 审核项字段：`id`、`title`、`platform`、`type`、`author`、`cover`、`coverUrl`、`content`、`url`、`stats{likes, comments, shares, views, upvotes}`、`presetId`、`batchId`、`createdAt`、`publishAt`、`finalStatus`、`ai{...}`、`human{...}`、`aiOverride{...}`
  - `ai`：`status`、`model`、`provider`、`modelVersion`、`promptVersion`、`promptSnapshot`、`score`、`reason`、`suggestedTags[]`、`ranAt`
  - `human`：`status`、`tags[]`、`note`、`actorId`、`ranAt`、`aiOverride`（布尔，是否覆盖了 AI 结论）
  - `aiOverride`：`reason`、`at`（人工改判 AI 结论的原因与时间）

### GET `/review/items/{id}`

审核项详情，权限 `library.view`；审核项不存在 404。返回单条审核项，字段同上，含完整 `ai` 快照与 `promptSnapshot` 原文。

### PATCH `/review/items/{id}/human`

单条人工复筛，权限 `library.write`。

- 入参：`status`（`ok`、`drop`、`pending`）、`tags[]`、`note`
- 校验：`status` 不合法 400；审核项不存在 404；已入库（`finalStatus === 'library'`）返回 400「该审核项已入库，不能再修改」
- 规则：标签去重并截断到 32 字；备注去空格后为空写 `null`；记录操作人与时间；`finalStatus` 同步为 `ok → in_review`、`drop → dropped`、`pending → queued`；标记 `ok` 且 `ai.status !== 'pass'` 时置 `human.aiOverride = true`，AI 侧字段不改
- 返回：更新后的审核项，提示「人工复筛已保存」

### POST `/review/items/batch-human`

批量人工复筛，权限 `library.write`。

- 入参：`ids[]`、`status`（只能 `ok` 或 `drop`）、`tags[]`、`note`
- 校验：`ids` 为空 400「请选择审核项」；`status` 不合法 400「批量复筛状态只能是 ok 或 drop」
- 规则：ID 去重并有序锁定后逐条处理，不存在的记 `skipped`「审核项不存在」，已入库的记 `skipped`「已入库，不能再修改」，其余按单条人工复筛的规则写入，不改写 AI 字段；重复 ID 不重复增加 `updated` 或 `skipped`
- 返回：`{"updated": 条数, "skipped": [{id, reason}]}`，提示「已更新 N 条」

REQ-023 起前端批量弹窗只提交 `drop`；REQ-024 起前端不再调用本接口，原「丢弃」入口整体改为 `POST /review/items/delete`，接口本身与 `ok`、`drop` 取值保留。

REQ-023 起前端批量弹窗只提交 `drop`（批量「通过」入口已去掉），接口仍接受 `ok`，已有调用不受影响。

### POST `/review/items/{id}/ai-rerun`

AI 重跑，权限 `library.write`。

- 校验：审核项不存在 404；已入库返回 400
- 规则：用当前全局唯一启用模型重跑一次初筛，覆盖 `ai.status`、`ai.score`、`ai.reason`、`ai.suggestedTags`、`ai.ranAt` 与模型快照；模型不可用（没有启用模型、未配接口地址、未配模型标识、未配密钥或密钥无法解密）时写 `ai.status = timeout` 与原因，接口仍返回 200；调用失败、超时、返回不是 JSON 或输出不是 JSON 同样写 `timeout` 并写明原因
- 输出截断处理（REQ-020，与 worker 初筛共用 `core/screening.py`）：输出不是完整 JSON 且 `finish_reason == "length"` 时，先抢救已经完整输出的 `pass`/`score`/`reason`/`suggestedTags`（缺哪个就不给哪个，缺 `reason` 时写「模型输出被截断，已抢救部分字段」）；`pass` 都抢救不到才把 `max_tokens` 加倍重试一次（`min(max(limit*2, limit+256), 2048)`），重试仍截断写 `模型输出被 max_tokens={limit} 截断，重试后仍不是完整 JSON` 并记 `timeout`。其余失败不重试，不覆盖管理员配置的 `maxTokens`
- 返回：更新后的审核项，提示「AI 初筛已重跑」；模型不可用时提示为不可用原因

### POST `/review/items/{id}/ai-override`

AI 改判，权限 `library.write`。

- 入参：`status`（`pass` 或 `fail`）、`score`（可选）、`reason`、`suggestedTags[]`
- 校验：`status` 不合法 400「AI 结论只能覆盖为 pass 或 fail」；审核项不存在 404；已入库返回 400
- 规则：覆盖 `ai.status`、`ai.score`（缺省 `null`，传了则限制在 0–1 并保留 3 位小数）、`ai.reason`（缺省「人工覆盖为 {status}」，截断 500 字）、`ai.suggestedTags`；模型快照保留不改；另写 `human.aiOverride = true`、`aiOverride.reason`、`aiOverride.at`
- 返回：更新后的审核项，提示「AI 结论已覆盖」

### POST `/review/items/ingest`

入库，权限 `library.write`。

- 入参：`ids[]`；为空或缺省返回 400「请选择要入库的审核项」；重复 ID 只处理一次
- 整体校验（REQ-023）：只校验 id 是否存在；任一项不存在即整体返回 400，`data` 带 `[{id, reason}]`（原因「审核项不存在」），一条都不入库；不再校验人工复筛状态，未人工通过、已人工丢弃的项都能入库
- 鉴权：未登录 401，无 `library.write` 返回 403；AI 状态不限制入库，`fail`、`timeout`、`pending` 都能直接入库，入库不改 AI 结论与快照
- 写入规则：
  - 已入库或已存在关联素材的项跳过，记 `skipped`「已入库」
  - 标签回落顺序：`human.tags` → `ai.suggestedTags` → `['未分类']`
  - 写入素材字段：`platform`、`type`、`cover`（审核项 id 取模 6）、`title`、`author`（缺省「未标注作者」）、`tags`、`content`（缺省「（暂无正文摘录）」）、`url`、`note`（缺省「（暂无备注）」）、`batch`（取 `batchId`）、`stats`、`collectedAt`（取审核项 `createdAt`）、`starred: false`、`coverUrl`，以及来源 `reviewItemId`、`batchId`、`presetId`、`aiModel`、`aiScore`、`ingestedAt` 与入库人
  - 入库同时把人审记为通过（REQ-023）：复用单条人工复筛写入，写 `human.status="ok"`、审核人与时间，`ai.status !== 'pass'` 时置 `human.aiOverride = true`；已保存的人工标签与备注按原值沿用（去重、截断到 32 字、空白备注写 `null`），不被覆盖
  - 审核项 `finalStatus` 置为 `library`，此后不可再改；已人工丢弃的项入库后由 `dropped` 变为 `library`
- 返回：`{"ingested": 条数, "skipped": [{id, reason}]}`，提示「已入库 N 条」

REQ-023 前端调用约定：行内、详情与常驻批量区域对 `library.write` 用户提供入库入口，未入库项一律可点；已入库项、提交中、无可入库项时禁用并在 title 说明原因。确认弹窗列出可入库条数，并提示已入库项不提交、已人工丢弃项确认后改记为人工通过；确认后设置提交锁，失败保留选择并解锁，成功刷新审核/素材并失效相关缓存，顶部结果条常驻「已入库 N 条，已记为人工通过」。前端筛选和锁不取代服务端权限、整体校验与事务。已去掉全部「通过」入口（行内、工具栏批量通过、抽屉复筛结论）；抽屉对历史上已人工通过但未入库的项显示禁用且选中的「通过（已标记）」、保存复筛不降级，属 REQ-023 当时的实现，抽屉复筛结论下拉已由 REQ-024 移除。

REQ-024 前端调用约定：原「丢弃」入口整体改为删除。行内「删除」、工具栏「批量删除」与抽屉「删除」三处都先弹同一个确认框，打开后 `revFocusConfirm('rev-delete-submit')` 把焦点移到确认按钮；确认框写明删除后不可恢复、已入库素材不受影响、批次「已采」条数不变、同一链接之后可再次采集。提交期间锁确认按钮并显示「提交中…」，失败保留弹窗与选择可重试；成功后关闭弹窗、关闭被删项抽屉、清除已删选择、刷新列表与计数，结果条常驻「已删除 N 条」与跳过原因。抽屉只保留标签与备注，保存固定提交 `status: 'pending'`，不再改人审状态。前端按钮与筛选不取代服务端权限与已入库保护。

REQ-018 前端调用约定（已被 REQ-023 取代，保留历史）：行/详情/常驻批量区域对 `library.write` 用户提供可发现入口，未保存人工通过时禁用并说明「须先保存人工通过」；草稿选择 `ok` 不等同服务端已保存，AI fail 不阻止人工已通过项。确认后复用本接口并设置提交锁，失败保留选择并解锁，成功刷新审核/素材并失效相关缓存；前端筛选和锁不取代服务端权限、整体校验与事务。

REQ-018 事务与自动验证：校验全部通过后才写素材及 `finalStatus`，单次提交；沿用 `materials.review_item_id` 唯一约束和已存在素材跳过规则，不覆盖已入库素材。数据库写入异常不当作成功或 `skipped`，未提交事务由请求会话关闭回滚。31 个新增测试实例覆盖封面/null/空串与收藏契约、审核→人审→入库→素材列表/详情、来源及标签备注复制、AI 状态矩阵、混合非法项前后顺序、重复 ID 与重复/混合请求幂等、权限拒绝、已入库项不可修改、flush 后故障回滚及重试、锁查询顺序及旧对象刷新。2026-12-16 定向 57 passed、1 既有 warning、27.68s；全量 337 passed、2 既有 warnings、191.51s。上述后端代理自动测试使用隔离内存 SQLite、禁止外网与后台线程，未操作生产或重启服务、未调用收费接口；不应将此阶段边界套用于主流程已完成的重启与联调。

REQ-018 并发边界：锁语句是在实际路由执行时捕获并以 MySQL 方言编译断言，SQLite 不执行 MySQL 行锁，旧对象刷新测试为顺序模拟，不是多连接竞争测试。未验证生产 MySQL 锁等待、并发提交、死锁或 worker 竞争；前端重复点击仅一次请求、真实接口串行幂等均不证明生产并发。

REQ-018 主流程真实接口验收（已实际执行，非用户确认）：8139 使用实际后端副本与独立 SQLite，阻断外网和收费/AI 入口；合成批次 18000、审核项 18001/18002 不属于生产数据。浏览器对 18001 保存人工通过后提交真实入库请求，素材总数 1，600×2400 本地封面、标签「REQ018实际接口验收」、备注、`source.reviewItemId=18001`、`source.batchId=18000` 及互动数 180/18/9 均保留。串行重复 `POST /api/v1/review/items/ingest`（`{"ids":[18001]}`）返回数据 `{"ingested":0,"skipped":[{"id":18001,"reason":"已入库"}]}`，总数仍 1。

REQ-018 生产只读与收尾：主流程确认无 running 批次后已重启 8000，无表结构变更、无生产审核/素材写入、无自动采集；实际观察 20 条审核行入口、真实审核封面及现有素材 755×1006 封面加载/缩放。8139 隔离服务及浏览器空间 31 已关闭，收尾时 8000 保留运行，SQLite 证据仅保留系统 Temp。执行事实与第三方嵌入边界见 `doc/requirements/REQ-018.md`；本次只同步文档，不重新访问生产或执行上述验证。

### POST `/review/items/delete`

批量硬删除审核项，权限 `library.write`（REQ-024）。

- 入参：`ids[]`；为空返回 400「请选择要删除的审核项」，不删任何数据；重复 ID 只处理一次
- 鉴权：未登录 401，无 `library.write` 返回 403
- 规则：ID 去重后经 `_lock_items` 按主键升序加写锁，再按传入顺序逐条处理
  - 不存在的项跳过，记 `skipped`「审核项不存在」
  - `finalStatus = library` 或已有 `materials.review_item_id` 指向的项跳过，记 `skipped`「已入库，不能删除」，不删审核行也不删素材
  - 其余直接把 `review_items` 行硬删除，不可恢复；`(platform, url_hash)` 唯一约束随之释放，同一链接之后可再次采集
  - 不改 `collect_batches.collected`，批次「已采」条数保持原值（worker 续跑或结束时才按现存审核项重算，属既有行为）
- 返回：`{"deleted": 条数, "skipped": [{id, reason}]}`，提示「已删除 N 条」；对同一批 ID 重复调用不报错，第二次全部记「审核项不存在」

REQ-024 验证（2026-12-22）：定向 `tests/test_review.py` 43 passed，全量 513 passed、7 skipped；隔离实例 8139 实测行内、批量、抽屉三处删除各发 1 次请求，已入库 id 跳过且素材保留，批次 `collected` 不变，未写生产数据、未调用真实 TikHub/AI。

## 8. 工具、模型、开放 API、用户

### 工具

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/tools` | `kind`、`platform`（可选） | `id`、`name`、`vendor`、`kind`、`platform`、`contentType`、`status`、`success`、`calls`、`lastRun`、`enabled`、`note`、`config{baseUrl, key, limit, concurrency, proxy, endpoints{search}}` |
| POST `/tools` | `name`（必填）、`vendor`、`kind`、`platform`（必填）、`contentType`（必填）、`note`、`config` | 新建工具，`status` 初始 `ok`，`enabled` 初始 `true`；`kind` 只能为 `api`，否则 400；`config.endpoints` 写入渠道的搜索端点 |
| PATCH `/tools/{id}` | `platform`、`contentType`、`config.baseUrl`、`config.key`、`config.limit`、`config.concurrency`、`config.proxy` | 更新后的工具；传了 `platform` 或 `contentType` 时校验绑定，改绑渠道会重写 `config.endpoints` 为该渠道的搜索端点并丢弃 `searchParams` |
| PATCH `/tools/{id}/enabled` | `enabled` | 更新后的工具 |
| POST `/tools/{id}/test` | 无 | 真实探测一次该工具渠道的 TikHub 搜索端点，返回最新 `status`、`success`、`lastRun` 与探测提示；`ok` 刷新 `lastRun`，`warn` / `down` 不刷新；没有可用搜索端点返回 400（REQ-012） |
| GET `/tools/logs` | `limit`（1–500，缺省 100）、`failed`（布尔，缺省 false，仅看失败）、`source`（`xhs_custom` / `tikhub`，留空为全部） | `{items, total, kept}`：`items` 按 id 倒序，每项含 `id`、`createdAt`、`source`、`action`、`target`、`request`、`ok`、`httpStatus`、`upstreamCode`、`message`、`upstreamError`、`durationMs`；`total` 为当前筛选条件下的总条数，`kept` 为保留上限常量 2000；只读，不提供清空（REQ-036） |

调用日志规则（REQ-036）：

- 记录范围：第三方小红书网关的搜索、笔记详情、测试连接探测，以及 TikHub 的采集翻页与测试连接探测；每次真实发出的请求记一条，成功与失败都记；未配置凭据、未发起请求时不记。
- 失败同时记两类信息：`message` 为本系统映射后的原因，`upstream_error` 为上游响应体片段或网络异常文本（截断 500 字），并记录 `httpStatus` 与 `upstreamCode`。
- 成功记结果摘要：搜索记返回条数与 `has_more`、详情记笔记类型、网关探测记首页频道数、TikHub 采集与探测记上游返回成功。
- 不记录任何凭据：`Authorization` 头、API Key、`xsec_token` 一律不入库；详情请求摘要只记 `note_id`，不记完整链接。
- 保留策略：只保留最近 2000 条，写入时自动清理更早记录；写日志失败不影响采集、探测与测试连接。

绑定规则（REQ-008）：

- 渠道必须在 `/collect/schema` 目录内，否则 400「该渠道没有关键词列表查询接口，不能绑定工具」；渠道字典里没有该渠道 404
- REQ-020：当前只允许已实现的 article；comment 明确 400「评论采集尚未实现，不能绑定或执行评论工具」，其余非法类型仍 400「采集内容类型不在该渠道的可采范围内」
- 启用工具重新校验绑定，历史评论工具不能重新启用；停用、读取及修正为 article 保留，历史字段不自动迁移
- 工具页不暴露接口选择：接口地址与支持的查询条件由渠道目录内置，工具只存渠道与采集内容类型

测试连接规则（REQ-012）：

- REQ-020：历史评论工具在任何探测请求之前返回 400「评论采集尚未实现，不能执行评论工具探测」，不以文章搜索探测冒充评论能力。
- 真实调用工具绑定渠道的搜索端点：方法与路径取 `config.endpoints.search`（缺失时取渠道目录），基址取 `config.baseUrl`（缺省 `https://api.tikhub.io`），请求头 `Authorization: Bearer {TIKHUB_API_KEY}`，关键词参数名取目录 `keywordParam`、值固定为探测词 `测试`，目录 `probe` 登记的必填参数一并带上（B 站 `order=totalrank`、`page=1`、`page_size=1`；知乎 `limit=1`），超时 30 秒
- 判定：HTTP 200 且包络 `code` 为 200 → `status=ok`、`success=100`、刷新 `lastRun`；HTTP 429 → `status=warn`、`success=0`；其他非 2xx、包络 `code` 非 200、超时与网络错误 → `status=down`、`success=0`；非 `ok` 不刷新 `lastRun`
- 未配置 `TIKHUB_API_KEY` 时不发请求，返回「未配置」；没有可用搜索端点返回 400「该工具未配置搜索端点」
- 只回写 `status`、`success`、`lastRun`，不落库任何采集数据；密钥不出现在响应与提示文案里，上游错误信息截断到 120 字
- REQ-014 补探测默认参数：小红书 `page=1`、`sort_type=general`、`note_type=不限`、`time_filter=不限`、`source=explore_feed`、`ai_mode=0`；公众号 `business_type=article`、`sort=0`、`publish_time=0`、`offset=0`、`cursor=null`、`raw=false`。两渠道采集首页复用同一组默认值，端点不变；解析分页见 `doc/tech/tikhub.md`。
- REQ-035 自定义小红书工具（`kind=xhs_custom`）改为鉴权探测第三方网关 `GET {config.baseUrl 或 https://internal-api.retens.cn}/api/xhs/home/channels`，请求头 `Authorization: Bearer {XHS_API_KEY}`，不带 `account_id`；HTTP 200 且 `success=true` → `status=ok`、`success=100`、刷新 `lastRun`，消息带本次随机采集账号与频道数；失败按网关错误码给原因并置 `down`、`success=0`；未配置 `XHS_API_KEY` 时不发请求，返回「未配置」。只回写 `status`、`success`、`lastRun`，不取回任何账号凭据；自定义工具配置只保留可选 `baseUrl`，不再保存 API Key 与账号 ID，出参 `config` 只回显 `baseUrl`。

### 模型

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/models` | 无 | `id`、`name`、`vendor`、`kind`、`baseUrl`、`key`、`modelName`、`status`、`success`、`calls`、`lastRun`、`enabled`、`purpose`、`systemPrompt`、`params{temperature, maxTokens}` |
| POST `/models` | `name`（必填）、`vendor`、`kind`、`baseUrl`、`key`、`modelName`、`purpose`、`systemPrompt`、`params{temperature, maxTokens}` | 新建模型；`kind` 缺省 `ai-screen`，`enabled` 初始 `false`，`key` 加密后写入 `models.api_key`；返回字段同 `GET /models`，密钥只回掩码；名称去空格后为空 400、角色非法 400 |
| PUT `/models/{id}` | 同 `POST /models`，全部可选 | 更新后的模型；`key` 留空表示不改，填写则整体替换并加密落库；不改 `status`、`success`、`calls`、`enabled`；名称为空 400、角色非法 400、模型不存在 404 |
| PATCH `/models/{id}` | `kind`、`systemPrompt`、`params.temperature`、`params.maxTokens` | 更新后的模型；`dimensions` 入参被忽略（REQ-006） |
| PUT `/models/{id}/enabled` | 无 | 目标模型置为启用，其余全部停用；返回全部模型最新启用状态 |
| DELETE `/models/{id}` | 无 | 删除模型；只剩一个模型时 409「至少保留一个模型」；删除的是启用中的模型时 409「启用中的模型不能删除，请先启用其他模型」；不做任何自动补位；模型不存在 404（REQ-010） |
| POST `/models/{id}/test` | 无 | 真实探测上游后的最新 `status`、`success`、`lastRun`；2xx → `ok`、`success=100`、刷新 `lastRun`；429 → `warn`；其他非 2xx、超时与网络错误 → `offline`、`success=0`；缺接口地址、密钥或上游模型名时不发请求，返回 `offline` 与「未配置接口地址、密钥或上游模型名」；模型不存在 404（REQ-009） |
| GET `/models/screen-prompt` | 无 | `systemPrompt`（当前生效的提示词全文）、`isDefault`（是否内置默认）、`promptVersion`（`p-` + 提示词 sha1 前 8 位）；未配置时返回内置提示词并 `isDefault=true`（REQ-022） |
| PUT `/models/screen-prompt` | `systemPrompt`（字符串，空白表示恢复默认） | 保存后的 `systemPrompt`、`isDefault`、`promptVersion`；去首尾空白后落库，超过 16000 字返回 400 且不写入；提示「系统提示词已保存」或「已恢复默认提示词」；不修改任何模型的启用状态（REQ-022） |

连通性探测（REQ-009）：`POST /models/{id}/test` 调 `backend/app/core/llm.py` 的 `probe_chat()`，向 `{baseUrl}/chat/completions`（`baseUrl` 已以 `/chat/completions` 结尾时直接使用）发一次 `max_tokens=1` 的请求，请求头 `Authorization: Bearer <解密后的密钥>`、`Content-Type: application/json`、`HTTP-Referer`、`X-OpenRouter-Title`，超时 20 秒。上游错误信息截断到 120 字后返回，响应与提示文案不含明文密钥；测试只改 `status`、`success`、`lastRun`。

密钥存储（REQ-005）：`models.api_key` 存 Fernet 密文，密钥取环境变量 `MODEL_KEY_SECRET`；出参先解密再掩码，前端拿不到明文。未配置 `MODEL_KEY_SECRET` 时加解密直接报错；更换该变量后已落库的密文无法解密。

角色与参数（REQ-006）：`kind` 只接受 `ai-screen` 与 `human-assist`，传入 `vector` 等其他值返回 400；`params` 只接受 `temperature` 与 `maxTokens`，`dimensions` 入参被忽略、不落库。

系统提示词独立配置（REQ-022）：AI 初筛提示词存 `screen_settings` 单行表，与启用模型解耦——`PUT /models/{id}/enabled` 切换模型不改提示词，保存提示词也不改任何模型的 `enabled`。未配置或保存为空白时回落 `backend/app/core/screening.py` 的内置五类规则提示词；实际发送给上游的提示词全文与版本照旧写入模型快照与 `collect_batches.prompt_version`、`review_items.ai_model_snap`。模型上的 `systemPrompt` 字段保留出入参，但不再参与初筛。

唯一启用约束（BUG-006）：

- 全局只能有一个模型 `enabled === true`，该模型即采集审核阶段 AI 初筛所用模型。
- 不允许停用最后一个启用模型：原型回滚开关并提示，接口应返回 409 并给出原因。
- 启用互斥必须由服务端事务保证，不能只靠前端。

### 开放 API 与 Key

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/api-keys` | 无 | `id`、`name`、`key`、`owner`、`createdAt`、`lastUsed`、`status`、`rateLimit`、`scope[]`、`requests`、`errors`、`quota{total, used}` |
| POST `/api-keys` | `name`（必填）、`owner`、`rateLimit`、`quotaTotal`、`scope[]` | 新建 Key；明文 `key` 仅本次返回，`status` 初始 `active` |
| POST `/api-keys/{id}/rotate` | 无 | 新明文 `key`，旧 Key 失效 |
| GET `/open-api/endpoints` | 无 | 对外接口清单；原型另有 `/openapi.json` 文档入口 |

Scope 枚举（原型页面已声明）：`materials.read`、`materials.count`、`materials.write`、`batches.read`。

### 对外开放接口（原型已定义）

| 方法 | 路径 | 说明 | scope | 入参 |
|------|------|------|-------|------|
| GET | `/api/v1/materials` | 分页查询素材库 | `materials.read` | `keyword`、`platform`、`tag`、`page`、`size` |
| GET | `/api/v1/materials/{id}` | 单条素材详情 | `materials.read` | 无 |
| GET | `/api/v1/materials/count` | 按平台、标签、时间统计素材数 | `materials.count` | `platform`、`tag`、`start`、`end` |

### 用户与权限

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/users` | 无 | `id`、`name`、`email`、`role`、`status`、`lastLogin`、`online` |
| POST `/users` | `name`、`email`、`password`、`role` | 添加用户；`password` 必填，保存后可直接登录；邮箱查重返回 409；`status` 初始 `active`；角色传 `admin` 返回 400 |
| PUT `/users/{id}` | `name`、`email`、`role`、`password`（可空） | 更新后的用户；`password` 留空表示不改；邮箱查重返回 409；给普通用户设 `admin` 返回 400；改超级管理员的角色返回 403；用户不存在 404 |
| DELETE `/users/{id}` | 无 | `{"id": 用户 id}`；用户不存在 404；删除当前登录账号 403；删除后系统没有超级管理员 403 |
| PATCH `/users/{id}/role` | `role` | 更新后的用户 |
| PATCH `/users/{id}/status` | `status`（`active`、`disabled`） | 更新后的用户 |
| GET `/roles` | 无 | `label`、`desc`、`perms[]` |
| PUT `/roles/{role}/perms` | `perms[]` | 更新后的角色；`admin` 行只读，不接受修改 |

## 9. 待确认

### 9.1 蓝图要求但原型未实现

| 项 | 说明 |
|----|------|
| 入库去重 | 蓝图要求 URL 唯一 + 标题相似度 ≥ 0.9 去重，原型没有；REQ-013 起采集端按「同平台同链接」去重（`review_items` 的 `platform + url_hash` 唯一），标题相似度去重仍未做 |
| 审计日志 | 蓝图有 `audit_logs`，原型没有；哪些操作需要留痕待确认 |
| AI 覆盖留痕 | 蓝图有 `human_ai_override`，原型只把覆盖说明写进 `ai.reason`；REQ-013 起落 `human_ai_override`、`ai_override_reason`、`ai_override_at` |
| 批次状态机 | 蓝图为 `pending`、`running`、`done`、`partial_done`、`failed`、`paused`、`canceling`、`cancelled`，原型只实现 4 态；REQ-013 起实现 `running`、`paused`、`done`、`partial_done`、`failed` 共 5 态，`pending`、`canceling`、`cancelled` 仍未实现 |
| 定时调度 | 蓝图有 `schedule`，原型没有 |
| 采集任务 | 蓝图有 `collect_jobs` 表，原型只有批次；REQ-013 起已建 `collect_jobs` 表，每批次每渠道一条子任务，见 `doc/tech/database.md` |

### 9.2 原型行为与接口语义不一致

| 项 | 原型行为 | 需确认 |
|----|----------|--------|
| 批量放弃未过 AI | `review-drop-all` 直接把 `ai.status === 'fail'` 的项移出队列 | 已由 REQ-013 落地：改为标记 `human.status = drop`、`finalStatus = dropped`，记录保留 |
| 预设执行 | `run-preset` 只把条件回填到采集向导并跳转，不发起采集 | 已由 REQ-013 落地：`POST /presets/{id}/run` 真正按渠道建批次并采集 |
| 模型 Key 重生成 | `md-regen` 只重写掩码文本 | 是否改为真正轮换密钥 |
| 删除启用模型 | 自动启用剩余第一个 | 是否改为拒绝并要求先切换 |
| 内部与对外路径 | 内部 `/api/v1/materials` 与对外 `/api/v1/materials` 同名不同域 | 已由 ADR-001 决定：内部 `/api/v1/*`，对外本地 `/open/v1/*` |

### 9.3 原型未定义接口的能力

| 项 | 说明 |
|----|------|
| `materials.write` scope | 页面已声明该 scope，但对外接口清单没有对应接口 |
| `batches.read` scope | 同上 |
| 重置密码 | 页面已移除「重置密码」入口（REQ-002），管理员通过「修改」直接设置新密码 |
| 新增模型 | 原型「新增模型」只有提示、没有表单；已由 REQ-004 补齐页面表单与 `POST /models`、`PUT /models/{id}` |
| 吊销 API Key | 数据里有 `revoked` 状态，页面没有吊销操作 |

### 9.4 原型缺陷（影响接口倒推，不在本次修复范围）

| 位置 | 问题 |
|------|------|
| `assets/js/collect.js` | `collect-load-preset` 只有标记，未注册处理函数，点击无响应；已由 REQ-013 修复：采集向导不再引用预设，该标记已移除 |
| `assets/js/review.js` | 审核抽屉的 `copy-link` 复用了素材库实现，按审核项 id 在素材库里查不到；已由 REQ-013 修复：审核抽屉不再有复制链接按钮 |
| `assets/js/review.js` | 「批量操作」下拉没有处理函数；已由 REQ-013 修复：改为「批量通过」「批量丢弃」按钮并注册了处理函数（REQ-023 起只保留「批量丢弃」，REQ-024 起改为「批量删除」并改调 `POST /review/items/delete`） |
| `assets/js/models_apis.js` | API Key 的 scope 复选框 `apikey-perm` 没有处理函数 |
| `assets/js/review.js` | 预设表单 `pf-name` 等带 `data-input` 但未注册处理函数，保存时直接读 DOM；已由 REQ-013 修复：表单改为 `pm-*` 控件，渠道、图标、颜色由 `presetDraft` 与 `preset-pick-*` 维护，保存时读表单取值 |

## 10. 关键词库（REQ-033）

关键词条目只有「关键词 + 分类」；分类为多级树（`parentId` 自引用），表间无数据库外键，唯一与成环校验都在应用层。读用 `collect.view`，写用 `collect.run`，不新增权限点。模糊匹配在应用层对 `fold_text()` 折叠后的文本做包含匹配，忽略大小写与空白，不使用 SQL `LIKE`。实现见 `doc/structure/keywords.md`，表结构见 `doc/tech/database.md` 第 18、19 节。

### 关键词

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/keywords/suggest` | `q`（可空）、`limit`（1–50，缺省 10） | `{ items: [{ id, keyword, categoryId, categoryPath, createdAt }] }`；输入为空或无匹配返回空列表；按创建时间倒序取前 `limit` 条 |
| GET `/keywords` | `q`（可空）、`categoryId`（≥1，可空）、`page`（≥1）、`size`（1–100，缺省 20） | `page()` 包络 `items`/`total`/`page`/`size`，`items` 字段同上；`categoryId` 筛选包含该分类的全部下级，分类不存在时返回空列表 |
| POST `/keywords` | `keyword`（去首尾空白后非空，≤50 字）、`categoryId` | 新建后的关键词；分类不存在 404；同分类下关键词重复 400 |
| PUT `/keywords/{id}` | `keyword`、`categoryId`（只覆盖传入字段） | 更新后的关键词；关键词不存在 404；分类不存在 404；落库前重新校验唯一，重复 400 |
| DELETE `/keywords/{id}` | 无 | `{"id", "deleted": true}`；关键词不存在 404 |

### 分类

| 接口 | 入参 | 返回或副作用 |
|------|------|--------------|
| GET `/keyword-categories` | 无 | `{ items: [{ id, name, parentId, depth, path, childCount, keywordCount, createdAt }] }`；不分页，按层级深度优先排序，`path` 用「 / 」分隔 |
| POST `/keyword-categories` | `name`（去首尾空白后非空，≤30 字）、`parentId`（可空，缺省为顶级） | 新建后的分类；父分类不存在 404；同一父分类下名称重复 400 |
| PUT `/keyword-categories/{id}` | `name`、`parentId`（只覆盖传入字段；显式传 `null` 即改为顶级） | 更新后的分类；分类不存在 404；父分类不存在 404；挂到自己或自己的下级下面返回 400；同一父分类下名称重复 400 |
| DELETE `/keyword-categories/{id}` | 无 | `{"id", "deleted": true}`；分类不存在 404；仍有下级分类或关键词时返回 400 |

前端约定：新建采集关键词输入框输入时防抖 200ms 调 `GET /keywords/suggest`，点选建议把输入框内容整体替换为所选关键词并同步写 `state.collect.conds.keyword`；点击外部或按 Esc 关闭，接口失败静默不提示、不整页重绘。

验证状态：2026-12-28 重启生产 8000 后本节 9 个接口已在 `/openapi.json` 加载；浏览器实测通过（列表、模糊筛选、按分类含下级筛选、增删改、成环与删除引用 400、采集关键词联想下拉）。验收数据已清理；随后导入「医美选题词库(1).xlsx」的实际数据并复验通过：关键词列表 14 页（每页 20 条、末页 12 条）、末级分类筛选精确命中、父分类筛选包含全部下级、关键词搜索命中、分类树三级缩进与完整路径、联想下拉最多 10 条并显示三级路径。
