# GLINT 拾光采集台 开发文档索引

最后更新：2027-01-01

## 阅读顺序

1. 本文件
2. `doc/tech/overview.md`
3. `doc/tech/reuse.md`
4. `doc/structure/_index.md`
5. 本次任务对应的需求文档或缺陷记录

## 需求文档

| ID | 标题 | 状态 | 路径 |
|----|------|------|------|
| REQ-001 | 后端落地首期：登录、权限、开放 API、模型、工具、素材库、概览 | 已验证 | `doc/requirements/REQ-001.md` |
| REQ-002 | 用户管理页改造：只留超级管理员、添加/修改/删除用户 | 已验证 | `doc/requirements/REQ-002.md` |
| REQ-003 | 登录页精简：移除演示账号按钮与「Seed accounts」文案 | 已验证 | `doc/requirements/REQ-003.md` |
| REQ-004 | 模型管理页：添加 / 编辑 / 删除模型，密钥不显示明文 | 已验证 | `doc/requirements/REQ-004.md` |
| REQ-005 | 模型密钥加密存储与删除确认弹窗 | 已验证 | `doc/requirements/REQ-005.md` |
| REQ-006 | 移除向量角色与 dimensions 参数 | 已验证 | `doc/requirements/REQ-006.md` |
| REQ-007 | 渠道字典移除 YouTube 与 Instagram | 已验证 | `doc/requirements/REQ-007.md` |
| REQ-008 | 新建采集向导与工具渠道绑定 | 已验证 | `doc/requirements/REQ-008.md` |
| REQ-009 | 模型测试真实连通性探测与模型数据初始化 | 已验证 | `doc/requirements/REQ-009.md` |
| REQ-010 | 模型管理去掉成本、增加删除入口与删除限制 | 已验证 | `doc/requirements/REQ-010.md` |
| REQ-011 | 新增 GPT 与 DeepSeek 最新对话模型记录 | 已验证 | `doc/requirements/REQ-011.md` |
| REQ-012 | 工具测试连接真实探测 TikHub 搜索端点 | 已验证 | `doc/requirements/REQ-012.md` |
| REQ-013 | 条件预设、采集审核、采集批次三菜单落地 | 已验证 | `doc/requirements/REQ-013.md` |
| REQ-014 | 小红书与公众号恢复后的采集适配 | 已验证 | `doc/requirements/REQ-014.md` |
| REQ-015 | 全局移除西瓜视频 | 已验证 | `doc/requirements/REQ-015.md` |
| REQ-016 | 原网站弹窗观看与互动数据突出展示 | 已验证（历史）；默认开窗已由 REQ-018 取代，居中未交付且已撤销 | `doc/requirements/REQ-016.md` |
| REQ-017 | 新建采集条数文案与默认值 | 已验证 | `doc/requirements/REQ-017.md` |
| REQ-018 | 完整图片查看、可见入库入口与页内原文抽屉 | 已验证（第三方完整网站嵌入不可保证；生产 MySQL 并发未验证） | `doc/requirements/REQ-018.md` |
| REQ-019 | 原网站恢复独立新窗口 | 已验证（真实浏览器验收通过；窗口尺寸/位置为第三方限制） | `doc/requirements/REQ-019.md` |
| REQ-020 | 六渠道真实采集与稳定性专项 | 已验证（有限范围：小红书上游 400 未解决；自然耗尽、生产并发与多进程未验证） | `doc/requirements/REQ-020.md` |
| REQ-021 | 失败批次删除与开始采集跳转采集批次 | 已验证（隔离 SQLite + 本地假上游验证；生产 MySQL 删除事务与并发未验证） | `doc/requirements/REQ-021.md` |
| REQ-022 | AI 初筛系统提示词全局可配置并与模型切换解耦 | 已验证（自动测试、隔离端到端、隔离浏览器验收与生产只读核对；真实 AI 初筛效果与评论区规则未验证） | `doc/requirements/REQ-022.md` |
| REQ-023 | 采集审核去掉「通过」入口、人工审核直接入库 | 已验证（自动测试与隔离实例浏览器验收；生产未写入，键盘激活确认按钮未验证；丢弃入口与计数已被 REQ-024 取代） | `doc/requirements/REQ-023.md` |
| REQ-024 | 采集审核「丢弃」改为直接删除、列表只显示待审批入库项 | 已验证（定向 43 passed、全量 513 passed、隔离实例浏览器验收与生产重启后无损接口验证；键盘激活确认按钮未验证） | `doc/requirements/REQ-024.md` |
| REQ-025 | 条件预设卡片紧凑化与「每次采集条数」 | 已验证（定向 13 passed、全量 516 passed、7 skipped；隔离实例 8139 已验收；生产 8000 已重启） | `doc/requirements/REQ-025.md` |
| REQ-026 | 采集内容比对素材库去重后才显示在采集审核列表 | 已验证（定向 9 passed、全量 522 passed、7 skipped；生产只读核对待审批重复 0 条，无需清理；生产 8000 已重启） | `doc/requirements/REQ-026.md` |
| REQ-027 | 素材库卡片与表格紧凑化、每页 24 条 | 已验证（静态复刻页量测通过；未做带登录令牌的真实页面验收） | `doc/requirements/REQ-027.md` |
| REQ-028 | 全站换肤：浅灰底白色卡片、红色强调、顶部导航 | 已验证（登录页实测、离线骨架夹具与静态复刻页；未做带登录令牌的各页面验收） | `doc/requirements/REQ-028.md` |
| REQ-029 | 导航与登录页结构还原：左侧栏菜单、登录左右分栏，配色不变 | 已验证（登录页实测、离线骨架夹具；未做带登录令牌的各页面验收） | `doc/requirements/REQ-029.md` |
| REQ-031 | 爆款库、双库居中详情、六层与分类型拆解、内嵌模板库 | 已验证（五期 34 项接口测试、5 项离线 DOM；运行中计时和完成用时） | `doc/requirements/REQ-031.md` |
| REQ-030 | 素材详情评论区、分层回复 | 已验证（隔离测试、DOM、MySQL 建表） | `doc/requirements/REQ-030.md` |
| REQ-032 | 新建采集与条件预设的「匹配规则」（关键词与规则并存、本地包含匹配） | 已验证（后端定向 192 passed、全量 604 passed、7 skipped；生产 8000 已重启；浏览器验收通过，保存预设与发起批次未实测） | `doc/requirements/REQ-032.md` |
| REQ-033 | 关键词库菜单（关键词库列表 + 分类列表两个页签、分类多级树）与新建采集关键词联想下拉 | 已实现，已验收（2026-12-28：全量 611 passed、7 skipped；生产 8000 已重启建表并复核 DDL，浏览器验收 13 项全部通过，验收数据已清理；已导入「医美选题词库」数据并复验） | `doc/requirements/REQ-033.md` |
| REQ-034 | 小红书自定义采集每 50 条重新获取 Cookie | 已废弃（被 REQ-035 取代） | `doc/requirements/REQ-034.md` |
| REQ-035 | 小红书自定义采集改接第三方搜索与详情接口 | 已实现，已验收（2026-12-29：全量 618 passed、7 skipped；真实网关 1 页搜索 + 1 条详情 + 测试连接通过；上游偶发 503/429 未解决） | `doc/requirements/REQ-035.md` |
| REQ-036 | 工具管理「日志管理」页签：记录每次接口调用返回情况 | 已实现，已验收（2026-12-30：全量 629 passed、7 skipped；生产 8000 已重启并真实写入 1 条测试连接日志；浏览器页面验收未做） | `doc/requirements/REQ-036.md` |
| REQ-037 | 视频爆款拆解：链接解析 + 抽帧拼图 + 多模态视觉 | 已实现（2026-12-31：定向 38 passed、全量 652 passed、7 skipped；1 条真实链接端到端与 1 次多模态调用通过；生产 8000 已重启，浏览器验收未做） | `doc/requirements/REQ-037.md` |
| REQ-038 | 拆解结果删除：结果列表与结果详情的删除按钮、确认框、删除后回到待拆解 | 已实现（2027-01-01：定向 47 passed、全量 666 passed、7 skipped；生产 8000 已重启并核对删除接口已注册；浏览器页面验收未做） | `doc/requirements/REQ-038.md` |
| REQ-039 | 拆解片段真实截取与播放：拆解时用 ffmpeg 截取片段并保存，页面播放真实片段文件 | 已实现（2027-01-01：定向 53 passed、全量 672 passed、7 skipped；2027-01-02：素材 19 重新拆解后截出 13 个片段，浏览器硬刷新后实测真实播放；旧标签页需刷新） | `doc/requirements/REQ-039.md` |

原型阶段的其余需求仍以对话确认为准。

REQ-018 验收来自主流程实际执行：104 项前端合成 API 检查、337 项后端自动测试、独立 SQLite 真实入库与串行幂等、生产只读联调分别记录；不是用户确认，也不代表生产入库验证。真实抖音 iframe 未展示可读正文，无法唯一归因为 CSP 或登录；当前已有封面/摘要不是完整图集/全文。主流程收尾已关闭隔离服务和浏览器空间、保留 8000；本次仅回写文档，不重新操作代码、服务或生产数据库。

REQ-019 已在真实浏览器（ego 空间 36，生产 8000 只读浏览）验收：默认点击同步打开独立窗口、`window.opener === null`、父页草稿保留、图片缩放、Esc 分层关闭、手动新标签退路、iframe 数 0、真实抖音页面可显示；ego 忽略 `window.open` 尺寸/位置参数并全屏打开，属第三方限制。REQ-018 的页内原文 iframe 记录只作历史。

REQ-020 已完成修复后真实复测（13 次 TikHub）与隔离 SQLite 端到端（5 个可用渠道各 1 次 TikHub + 1 次 AI），全量回归 501 passed；本轮另修复 AI 输出被 `max_tokens` 截断与历史评论入口未封堵。小红书真实请求仍为 HTTP 400（上游侧，未解决）；六渠道自然耗尽、生产 MySQL 并发、多进程部署与崩溃恢复未验证。TikHub 复测阶段 18/18、真实 AI 6/6 已用满，新增真实调用须先向用户报告。

REQ-021 已在隔离环境验证：系统 Temp 独立 SQLite + 本地假上游（工具 `config.baseUrl` 指向 `127.0.0.1`），未调用真实 TikHub/AI、未写生产数据。删除范围为批次 + 采集任务 + 该批次全部审核项，素材库已入库素材保留；仅 `failed` 可删，其余状态 400 且不改数据，不存在 404，无 `collect.run` 权限 403。点击「开始采集」成功后跳转到 `#/batches` 并显示页面提示，创建失败不跳转。后端定向 52 passed、全量 508 passed；生产 8000 已在无活跃批次时重启并提供 `DELETE /collect/batches/{id}`（无 token 调用 401、生产数据不变），但未在生产浏览器复测；生产 MySQL 的删除事务、并发与崩溃恢复未验证。

REQ-022 把 AI 初筛系统提示词改为全局唯一配置（模型管理页独立配置块），与切换模型互相独立；内置提示词改为五类规则、命中任一即不通过。已完成后端自动测试、隔离 SQLite 端到端与生产只读核对，未调用真实 TikHub/AI，评论区规则暂无数据可判，详见 `doc/requirements/REQ-022.md`。

REQ-023 去掉采集审核页全部「通过」入口（行内、工具栏批量通过、抽屉复筛结论），人工审核可直接入库：点「入素材库」即入库，后端在入库时把人审记为通过并写审核人与时间，标签与备注沿用已保存值；已人工丢弃的项也可直接入库并改记为通过。BUG-008 处理批量丢弃确认无效：批量弹窗只丢弃、打开后焦点落在确认按钮、提交期间锁按钮、失败保留弹窗与输入、结果条常驻更新数与跳过原因，并补齐 `human_drop`、`dropped` 计数。定向 39 passed、全量 509 passed、7 skipped、210.18s，隔离实例 8139 浏览器验收通过且无 JS 报错；未写生产数据、未调用真实 TikHub/AI，键盘激活确认按钮因 CDP 合成 Enter 不可靠未验证，用户反馈的「点确认完全不发请求」未能复现，详见 `doc/requirements/REQ-023.md`、`doc/bugs/BUG-008.md`。其中「丢弃」入口、抽屉复筛结论与 `human_drop`/`dropped` 计数已由 REQ-024 取代。

REQ-024 把「丢弃」改为直接删除：行内、工具栏「批量删除」与抽屉「删除」三处都先弹确认框，再调 `POST /review/items/delete` 硬删除，不可恢复；已入库或已有素材指向的项由服务端跳过并写原因，素材与批次「已采」条数不变。审核列表只显示待审批入库项，人工已通过、人工已丢弃、已入库的项不再显示，`status` 与 `counts` 收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout`；AI 未通过与超时的项仍算待人工审批。抽屉去掉复筛结论下拉，保存只写标签与备注。定向 43 passed、全量 513 passed、7 skipped、222.20s，隔离实例 8139 浏览器验收通过且无 JS 报错；未写生产数据、未调用真实 TikHub/AI，键盘激活确认按钮未验证；生产 8000 已重启并做无损接口验证，随后按用户要求删除了生产审核页全部待审批项（68 条），详见 `doc/requirements/REQ-024.md`。

REQ-025 把条件预设单元卡片改紧凑，并给预设补上「每次采集条数」：1440 视口下卡片由 367×218px 缩到 221×207px，「新建预设」卡片由 367×419px 缩到 221×207px（plus 图标 20×20px）；条数存既有 `collect_presets.filters` JSON 的新键 `limit`，1–200 的整数，新建缺省 20，新建与编辑弹窗必填，卡片显示「每次采集 N 条」，执行弹窗预填预设条数并可临时修改，历史预设没有该键时回落 20，条数不写入批次 `filters`。定向 13 passed、全量 516 passed、7 skipped、236.57s；隔离实例 8139 浏览器验收通过（新建 120、编辑 60、0/201/1.5/空被前端拦截且不发请求、历史预设回填 20、执行预填与批次 `total`、无整页横向溢出）；无表结构变更，未写生产数据、未调用真实 TikHub/AI；生产 8000 已于 2026-12-22 重启加载后端（`/openapi.json` 核对 `PresetIn` 含 `limit`、`run` 的 `limit` 可选，未做带令牌的生产实操验证），760px 以下单列布局未实测，浏览器需强刷才能看到新样式，详见 `doc/requirements/REQ-025.md`。

REQ-026 把「对比素材库去重后，采集审核列表才显示」落为明确口径：判定沿用原判定（同渠道 + 同链接，不做标题或正文相似度），只比对素材库同渠道素材，重复内容直接丢弃、不写入审核项，存量待审批重复项一并清理。采集端 `_insert_item()` 本来就在写入前比对 `review_items` 唯一键与素材库同渠道同链接；本轮补的是审核列表显示前的二次比对（`GET /review/items` 追加素材库同渠道同链接的 `NOT EXISTS` 过滤，`items`、`total`、`counts`、`modelDistribution` 与分页同步），并对存量重复项做只读核对与清理。定向 9 passed、全量 522 passed、7 skipped、1 既有 warning、231.10s；生产只读核对 75 条审核项、18 条待审批、素材库 6 条，待审批项与素材库同渠道同链接 0 条，存量无需清理；生产 8000 按用户确认在无活跃批次时重启，`/openapi.json` 200。未做浏览器验收（前端无改动），未写生产数据、未调用真实 TikHub/AI，详见 `doc/requirements/REQ-026.md`。

REQ-027 把素材库改成「一页看到更多素材」：每页 9 → 24 条（`state.materials.size`，后端接口与默认 9 不变），网格卡片只保留渠道/类型/收藏、标签与标题（去掉作者与采集日期、互动指标、批次与「详情」按钮，整卡仍可点击打开详情），封面 16:9 → 12:5 并裁切铺满，网格默认 4 列、≥1900px 5 列、≥2300px 6 列、≤1360px 3 列，表格视图在 `#mat-results` 内同步收紧。静态复刻页（引用项目 `assets/styles.css`）量测：2560 六列卡片 365×256、900px 高度内可见 18 张；1440 四列 273×218；1280 与 800 三列；表格行高八个视口统一 57px、缩略图 48×42，1440 及以上表格无横向滚动，整页无横向溢出。两个 JS `node --check` 通过。复刻页不等同真实页面，未做带登录令牌的真实页面验收，`size=24` 未在真实服务上验证，生产 8000 未动，浏览器需强刷，详见 `doc/requirements/REQ-027.md`。

REQ-035 把自定义小红书工具从「本机 `xhs_im_console` + 本机 cookie」改为直接调用第三方网关的搜索与笔记详情接口：凭据只从环境变量 `XHS_API_KEY` 读取、不入库不回显；请求不传 `account_id`，账号由网关随机挑选；仅「类型 + 点赞阈值」达标的笔记调详情接口，评论、转发与发布时间在详情回来后判定；「测试连接」改为鉴权探测网关首页频道接口，未配置凭据时不发请求。工具配置只保留可选网关地址，前端去掉账号 ID 与 API Key 输入。本机 8765 服务已停、代码不再依赖；REQ-034（每 50 条重新获取 cookie）随之作废。全量 618 passed、7 skipped；真实网关 1 页搜索 20 条、1 条详情与 `POST /api/v1/tools/12/test` 均通过，未建生产批次、未写审核数据。上游偶发 `503 proxy_unavailable` 与 `429 pc_access_deferred` 未解决，详见 `doc/requirements/REQ-035.md`。

## 缺陷记录

| ID | 标题 | 状态 | 路径 |
|----|------|------|------|
| BUG-001 | 右侧内容区未填满页面 | 已验证 | `doc/bugs/BUG-001.md` |
| BUG-002 | 模型管理页整页横向溢出 | 已验证 | `doc/bugs/BUG-002.md` |
| BUG-003 | 除登录页外所有页面右侧与底部大片空白 | 已定位 | `doc/bugs/BUG-003.md` |
| BUG-004 | 侧栏左下角采集配额框需删除 | 已验证 | `doc/bugs/BUG-004.md` |
| BUG-005 | 开始采集后跳转到采集审核而非采集批次 | 已验证 | `doc/bugs/BUG-005.md` |
| BUG-006 | 模型管理可同时启用多个模型 | 已验证 | `doc/bugs/BUG-006.md` |
| BUG-007 | 采集未达上限时停止原因不可见与抖音分页提前终止 | 已验证 | `doc/bugs/BUG-007.md` |
| BUG-008 | 批量丢弃确认无效与结果无反馈 | 已验证（已实测缺陷已修复并回归；用户反馈的「点确认完全不发请求」未复现；丢弃入口与计数已被 REQ-024 取代） | `doc/bugs/BUG-008.md` |
| BUG-009 | AI 超时与模型返回结构异常不重试 | 已验证 | `doc/bugs/BUG-009.md` |
| BUG-010 | 小红书自定义采集不可用：本机采集服务未运行且账号 Cookie 已过期 | 已修复（改接第三方网关，2026-12-29 真实校验通过；上游偶发 503/429 未解决） | `doc/bugs/BUG-010.md` |
| BUG-011 | 新建采集「批次已创建」面板状态不刷新，采集完成后仍显示进行中 | 已修复（2026-12-29 离线桩验证 5 项通过；未做带登录令牌的真实页面验收） | `doc/bugs/BUG-011.md` |
| BUG-012 | 爆款拆解页与素材库把 B 站、抖音、小红书视频都标成图文、按图文拆解 | 已修复（2026-12-31 定向 95 passed；生产补记 5 条视频记录；小红书走笔记详情接口判定，未做真实调用） | `doc/bugs/BUG-012.md` |

## 技术文档

| 文档 | 用途 | 路径 |
|------|------|------|
| 技术总览 | 技术栈、架构、目录结构、代码规范 | `doc/tech/overview.md` |
| 复用清单 | 可复用文件与组件 | `doc/tech/reuse.md` |
| 术语表 | 业务词与代码标识符对照 | `doc/tech/glossary.md` |
| 接口文档 | 按原型倒推的接口清单与字段约定 | `doc/tech/api.md` |
| 数据库表结构 | 首期 13 张表的字段、约束、索引、枚举取值与初始化策略 | `doc/tech/database.md` |
| TikHub 端点 | 7 个渠道的 TikHub 端点、参数与包络，其中 6 个渠道支持关键词搜索 | `doc/tech/tikhub.md` |
| 生产蓝图 | 架构、数据库、业务流程（落地目标） | `GLINT_ARCHITECTURE.md` |

## 决策记录

| ID | 标题 | 状态 | 路径 |
|----|------|------|------|
| ADR-001 | 后端落地技术决策 | 已采纳 | `doc/tech/decisions/ADR-001.md` |

## 项目目录文档

| 模块 | 路径 | 最后核对时间 |
|------|------|--------------|
| 骨架与数据 | `doc/structure/shell.md` | 2026-12-16 |
| 素材库 | `doc/structure/library.md` | 2026-12-22 |
| 新建采集 | `doc/structure/collect.md` | 2026-12-16 |
| 采集审核与条件预设 | `doc/structure/review.md` | 2026-12-22 |
| 关键词库 | `doc/structure/keywords.md` | 2026-12-28 |
| 批次、工具、用户 | `doc/structure/manage.md` | 2026-12-16 |
| 模型管理与开放 API | `doc/structure/models-apis.md` | 2026-12-18 |
| 后端 | `doc/structure/backend.md` | 2026-12-22 |
| 功能到文件反向索引 | `doc/structure/_index.md` | 2026-12-22 |

## 变更登记

2026-12-25 · 功能改动 · REQ-014 · 新增独立小红书工具配置与赞评转过滤，授权搜索接口待接入。

2026-12-25 · 功能改动 · REQ-014 · 自定义工具对接本机采集服务搜索与详情接口，Cookie 由使用者在该服务维护。

2026-12-25 · 功能改动 · REQ-014 · 入库链接保存带 xsec_token 的原文链接，去重键不含 token。

2026-12-25 · 功能改动 · REQ-014 · 已存笔记被再次采到时，审核项与素材链接刷成带最新 token 的原文链接。

2026-12-25 · 功能改动 · REQ-017 · 新建采集「每次采集条数」默认值与重置值由 100 改为 20，接口缺省同步。

2026-12-25 · 展示调整 · REQ-001 · 开放 API Key 列表移除配额与限流两列。

2026-12-25 · 功能改动 · REQ-031 · 取代九字段与比例切片，按六层和媒介七项分析，任务、结果和模板统一为三个页签，旧结果手动升级。

2026-12-25 · 功能改动 · REQ-031 · 拆解起止时间、实时用时和总耗时，按用户要求重置历史结果。

2026-12-25 · 功能改动 · REQ-031 · 任务列表限定拆解中，完成进入结果，详情返回列表，模板删除需确认。

2026-12-25 · 功能改动 · REQ-022/031 · 分环节选模型、独立提示词、九字段拆解、视频片段、模板库及待拆解统计。228 项隔离测试通过，已授权重启 8000 建表，未调用付费模型。

2026-12-25 · 功能改动 · REQ-030/031 · 对齐参考图：双库详情居中、首屏加载评论，支持视频导入与播放回退。104 项隔离测试及离线 DOM 通过；已授权重启并建表，未实测真实流。

2026-12-25 · REQ-031 · 页面多行批量导入，示例关联 #15，已核实列表返回 1 条。

2026-12-25 · 文案 · REQ-031 · 两库按钮与拆解页提示统一为「一键爆款拆解」。

2026-12-25 · 新需求 · REQ-031 · 列表封面进详情、双入口导入笔记、素材多图、爆款拆解原型。

2026-12-28 · 新需求 · REQ-032 · 新建采集与条件预设新增可选匹配规则：规则名称 + 词条，规则内任一词命中即命中该规则，命中任一规则即保留，只匹配标题与正文，忽略大小写与空格；规则存批次 `conds.rules` 与预设 `filters.rules`，不改表结构。

2026-12-28 · 功能改动 · REQ-032 · 批次诊断新增 `ruleMissed`（规则未命中）计数，仅配置了规则的批次出现；后端定向 192 passed、全量 604 passed、7 skipped，生产 8000 已重启（`/openapi.json` 含 `PresetIn.rules`）；浏览器验收通过（新建采集与预设弹窗的规则区块增删、`conds.rules` 提交），保存预设与发起批次未实测。

2026-12-28 · 新需求 · REQ-033 · 新增「关键词库」菜单（关键词库列表 + 分类列表两个页签，关键词条目 = 关键词 + 分类，分类多级树可选父分类），并在新建采集关键词输入框加模糊联想下拉、选中后替换输入框内容；权限沿用 `collect.view` / `collect.run`，不新增权限点。

2026-12-28 · 功能改动 · REQ-033 · 关键词库落地：后端新增 `keyword_categories`、`keywords` 两张表与 `backend/app/routers/keywords.py` 的 9 个接口，前端新增 `assets/js/keywords.js` 及菜单、路由、状态，采集关键词输入框加联想下拉；后端定向 14 passed、全量 611 passed、7 skipped，`node --check` 三个脚本通过。生产 8000 未重启，两张新表待重启后由 `create_all` 创建，浏览器验收未做。

2026-12-28 · 验收 · REQ-033 · 重启生产 8000 建出两张新表并用 `SHOW CREATE TABLE` 复核；用已登录的种子管理员会话做浏览器验收：导航与两个页签、关键词与分类的增删改查、分类层级缩进与完整路径、分类改名后路径联动、成环与删除引用 400 提示、同分类重复与跨分类同名、模糊筛选与父分类含下级筛选、采集关键词联想的弹出与点选替换、Esc 与点击外部关闭、无匹配与空输入不弹，全部符合预期。验收数据已删除，两表 0 行；未发起真实采集、未调用 TikHub/AI。列表分页未在浏览器造数验证，只由后端用例覆盖。

2026-12-28 · 数据导入 · REQ-033 · 从用户提供的「医美选题词库(1).xlsx」导入关键词库：只读「关键词库」工作表，按「方向 → 分类（「·」拆成父/子分类）→ 关键词」建三级分类并挂关键词；词型忽略，另一张「查询条件&筛选方式」工作表不导入。导入用一次性脚本直接写生产库，单事务、幂等（重复执行新增 0 条），不在启动流程，页面仍不提供导入导出。导入后浏览器复验：列表分页 14 页（每页 20 条、末页 12 条）、按末级分类筛选、按父分类筛选含下级、关键词搜索、分类树三级缩进与完整路径、联想下拉最多 10 条且显示三级路径，全部符合预期；未发起真实采集、未调用 TikHub/AI。

2026-12-28 · 安全整改 · REQ-002 · 上传私有仓库前脱敏：初始超级管理员口令改为只从环境变量 `SEED_ADMIN_PASSWORD` 读取，代码、测试与文档不再写死任何口令（测试口令运行时随机生成）；本地 `backend/.env` 补该变量，保持现有管理员登录口令不变。

2026-12-28 · 安全整改 · REQ-001 · 更换生产超级管理员口令与 `JWT_SECRET`（新值只写入本机 `backend/.env`，不入库、不回显）；`JWT_SECRET` 去掉默认值，未配置时签发与校验登录令牌直接报错，测试改用运行时随机密钥；重启 8000 后原登录会话失效，需用新口令重新登录。

历史登记保留当时的实现与验收事实；西瓜视频已由 REQ-015 移除，旧条目中的渠道数量、请求与生产核验不代表当前支持范围或本轮生产操作。

REQ-016 旧开窗记录同样仅为历史；当前交互以 REQ-018 为准，未交付的居中方案不在历史已验证范围内。

| 日期 | 类型 | 对象 | 原因 | 关联 ID |
|------|------|------|------|---------|
| 2026-12-10 | 新增 | `doc/` 全量骨架 | 接入文档先行开发标准 | - |
| 2026-12-10 | 新增 | `doc/bugs/BUG-001.md` | 记录右侧内容区未填满页面 | BUG-001 |
| 2026-12-10 | 修改 | `assets/styles.css` `.page` `.wizard` `.rev-table` | 内容区填满可用宽度，审核表格改为容器内滚动 | BUG-001 |
| 2026-12-10 | 状态 | `doc/bugs/BUG-001.md` | 无头 Edge 四档视口实测回归通过，状态由已定位改为已验证 | BUG-001 |
| 2026-12-10 | 新增 | `doc/bugs/BUG-002.md` | 记录模型管理页整页横向溢出 | BUG-002 |
| 2026-12-10 | 修改 | `assets/styles.css` `.tool-grid` `.tool-card` `.model-kv code` | 轨道与网格项允许收缩，长文本省略号截断，消除整页横向滚动 | BUG-002 |
| 2026-12-10 | 状态 | `doc/bugs/BUG-002.md` | 四档视口实测回归通过，状态由已定位改为已验证 | BUG-002 |
| 2026-12-10 | 修改 | `doc/tech/overview.md` | 将文档先行开发写入项目默认规则 | - |
| 2026-12-10 | 新增 | `doc/bugs/BUG-003.md` | 记录除登录页外页面大片空白，定位结论为样式未重载 | BUG-003 |
| 2026-12-10 | 修改 | `assets/js/core.js` `assets/styles.css` | 删除侧栏采集配额框及其无引用样式 | BUG-004 |
| 2026-12-10 | 修改 | `assets/js/collect.js` | 开始采集后跳转目标改为采集批次 | BUG-005 |
| 2026-12-10 | 新增 | `doc/bugs/BUG-006.md` | 记录模型管理可同时启用多个模型 | BUG-006 |
| 2026-12-10 | 修改 | `assets/js/models_apis.js` `assets/js/collect.js` `assets/data.js` | 启用开关改挂 `CHANGE_HANDLERS` 并强制全局唯一启用，初筛模型取唯一启用模型 | BUG-006 |
| 2026-12-10 | 状态 | `doc/bugs/BUG-006.md` | 浏览器实测回归通过，状态由待定位改为已验证 | BUG-006 |
| 2026-12-10 | 新增 | `doc/tech/api.md` | 按原型页面操作倒推接口清单，登记 48 个内部接口与 3 个对外开放接口 | - |
| 2026-12-10 | 新增 | `doc/requirements/REQ-001.md` | 登记后端落地首期范围、渠道要求与验收标准 | REQ-001 |
| 2026-12-10 | 新增 | `doc/tech/decisions/ADR-001.md` | 登记后端技术选型、目录、表清单与路径前缀决策 | ADR-001 |
| 2026-12-10 | 修改 | `doc/tech/api.md` | 状态改为已确认，落地基址、包络与内外路径前缀 | REQ-001、ADR-001 |
| 2026-12-10 | 修改 | `doc/tech/overview.md` | 补后端技术栈、运行与测试命令、目录结构、接口与环境约束 | REQ-001、ADR-001 |
| 2026-12-10 | 新增 | `doc/structure/backend.md` | 登记后端文件清单与多代理协作约定 | REQ-001 |
| 2026-12-10 | 新增 | `backend/` 全量 | 按 REQ-001 与 ADR-001 落地后端：8 张表、9 个路由、初始化数据与 102 条测试 | REQ-001、ADR-001 |
| 2026-12-10 | 新增 | `assets/js/api.js` | 前端接口层：统一请求、token、错误提示 | REQ-001 |
| 2026-12-10 | 修改 | `index.html` `assets/js/core.js` `assets/js/library.js` `assets/js/manage.js` `assets/js/models_apis.js` | 7 个菜单改为读真实接口；4 个未实现菜单加「未实现」徽标与占位页 | REQ-001 |
| 2026-12-10 | 修改 | `assets/js/collect.js` `assets/js/review.js` | 采集、预设、审核相关视图改为占位页 | REQ-001 |
| 2026-12-10 | 状态 | `doc/requirements/REQ-001.md` | 全量测试 102 passed、浏览器实测 7 菜单可用，状态由已确认改为已验证 | REQ-001 |
| 2026-12-10 | 修改 | `doc/tech/api.md` | 追加「首期落地差异」表 | REQ-001、ADR-001 |
| 2026-12-10 | 修改 | `doc/tech/decisions/ADR-001.md` | 目录结构去掉 `app/schemas/`，追加「落地偏差」与未决项 | ADR-001 |
| 2026-12-10 | 修改 | `doc/structure/backend.md` `doc/structure/_index.md` | 按磁盘实际文件修正文件清单与反向索引 | REQ-001 |
| 2026-12-10 | 修改 | `doc/tech/overview.md` `doc/tech/reuse.md` | 同步后端目录、数据库默认值与可复用项 | REQ-001、ADR-001 |
| 2026-12-10 | 修改 | `doc/structure/shell.md` `doc/structure/library.md` `doc/structure/collect.md` `doc/structure/review.md` `doc/structure/manage.md` `doc/structure/models-apis.md` | 按前端接入后的实际文件更新职责与关键方法；采集与审核模块改为占位说明 | REQ-001 |
| 2026-12-10 | 修改 | `doc/tech/glossary.md` | 登记接口前缀、接口层、token、scope、TikHub、待接入渠道与未实现菜单标识符 | REQ-001、ADR-001 |
| 2026-12-10 | 新增 | `backend/.env` | 本地配置 TikHub Key 与 MySQL 连接串；登记到 `doc/structure/backend.md` | REQ-001 |
| 2026-12-10 | 修改 | `backend/.env.example` | 恢复模板：真实 Key 与连接串口令改回占位 | REQ-001 |
| 2026-12-10 | 修改 | `doc/requirements/REQ-001.md` `doc/tech/decisions/ADR-001.md` | 登记 MySQL 落地验证结果，移除「MySQL root 密码」未决项 | REQ-001、ADR-001 |
| 2026-12-10 | 新增 | `doc/tech/database.md` | 登记首期 8 张表字段级结构、初始化数据策略与生产蓝图差异 | REQ-001、ADR-001 |
| 2026-12-10 | 修改 | `backend/app/seed.py` `backend/app/seeds/` | 初始化收敛为角色、用户、渠道与渠道工具，删除素材、标签、模型、API Key 四个 mock 初始化模块 | REQ-001 |
| 2026-12-10 | 新增 | `backend/tests/demo_data.py` | 素材、标签、模型、API Key 的夹具数据迁入测试目录，只进测试库 | REQ-001 |
| 2026-12-10 | 修改 | `doc/structure/backend.md` `doc/structure/_index.md` `doc/tech/overview.md` `doc/tech/decisions/ADR-001.md` `doc/requirements/REQ-001.md` | 同步初始化范围、数据库表结构文档与空库验证结果 | REQ-001、ADR-001 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-002.md` | 登记用户管理页改造的范围、规则与验收标准 | REQ-002 |
| 2026-12-11 | 修改 | `backend/app/seeds/users.py` | 生产初始化只保留 1 个超级管理员 | REQ-002 |
| 2026-12-11 | 修改 | `backend/app/routers/users.py` | `POST /users` 增加必填密码并落真实哈希，新增 `PUT /users/{id}` 与 `DELETE /users/{id}` | REQ-002 |
| 2026-12-11 | 修改 | `backend/tests/demo_data.py` `backend/tests/test_users.py` | 非超管成员迁入测试夹具，补充添加、修改、删除与保护规则用例，全量 116 passed | REQ-002 |
| 2026-12-11 | 修改 | `assets/js/manage.js` `assets/data.js` | 「邀请用户」改「添加用户」，新增添加/修改弹窗与删除确认，操作列去掉「重置密码」改为「修改」「删除」；演示账号只留超级管理员 | REQ-002 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/requirements/REQ-001.md` `doc/structure/backend.md` `doc/structure/manage.md` `doc/structure/_index.md` | 同步接口清单、初始化策略、验收结果与文件清单 | REQ-002 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-002.md` | 全量测试 116 passed、线上接口实测与浏览器添加/修改/删除全流程通过，状态由已确认改为已验证 | REQ-002 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-003.md` | 登记登录页移除演示账号按钮与「Seed accounts / 点击填入邮箱」文案的范围与验收标准 | REQ-003 |
| 2026-12-11 | 修改 | `assets/js/core.js` `assets/styles.css` | 登录页删除演示账号按钮、`.demo-box` 区块、`demo-login` 处理函数与无引用样式，欢迎语不再指向种子账号 | REQ-003 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/requirements/REQ-001.md` `doc/requirements/REQ-002.md` `doc/structure/shell.md` | 同步登录页演示入口移除后的说明与核对时间 | REQ-003 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-003.md` | 浏览器实测登录页无演示账号按钮与文案、脚本可用、控制台无报错，状态由已确认改为已验证 | REQ-003 |
| 2026-12-11 | 修改 | `assets/js/core.js` `assets/styles.css` | 登录页品牌区文案「八个内容平台」改为「多个内容平台」，删除「已接入真实后端 · 采集、预设、审核、批次本轮未实现」整行与无引用的 `.login-meta` 样式 | REQ-003 |
| 2026-12-11 | 修改 | `doc/requirements/REQ-003.md` | 追加本轮文案调整与提示行移除的范围与 ego-browser 验收证据 | REQ-003 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-004.md` | 登记模型管理页添加 / 编辑 / 删除、密钥掩码与汇总框精简的范围与规则 | REQ-004 |
| 2026-12-11 | 修改 | `backend/app/routers/models.py` `backend/tests/test_models.py` | 新增 `POST /models` 与 `PUT /models/{id}`（密钥落库、出参只回掩码、留空不改），补 7 条用例，全量 123 passed | REQ-004 |
| 2026-12-11 | 修改 | `assets/js/models_apis.js` | 新增「新增模型」表单与可编辑详情抽屉，密钥框不回填明文，移除「累计成本」「初筛 / 复筛 / 向量」两个汇总框与 API Key 说明文字 | REQ-004 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/structure/models-apis.md` `doc/requirements/REQ-001.md` | 同步新增接口、文件关键方法与遗留项 | REQ-004 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-004.md` | 全量测试 123 passed、ego-browser 实测新增 / 编辑 / 删除与密钥掩码通过，状态由已确认改为已验证 | REQ-004 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-005.md` | 登记模型密钥加密存储与删除确认弹窗的范围与规则 | REQ-005 |
| 2026-12-11 | 修改 | `backend/app/core/config.py` `backend/app/core/security.py` `backend/app/models/model.py` `backend/app/routers/models.py` | 模型密钥 Fernet 加密落库、出参解密后掩码，`models.api_key` 列改为 `text` | REQ-005 |
| 2026-12-11 | 修改 | `backend/.env` `backend/.env.example` | 写入 `MODEL_KEY_SECRET` 并补样例说明 | REQ-005 |
| 2026-12-11 | 修改 | `backend/tests/conftest.py` `backend/tests/demo_data.py` `backend/tests/test_models.py` | 测试用独立 Fernet 密钥、夹具密钥加密，补 4 条用例，全量 127 passed | REQ-005 |
| 2026-12-11 | 修改 | `assets/js/models_apis.js` | 删除模型前弹确认弹窗（先关抽屉再确认） | REQ-005 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/models-apis.md` `doc/requirements/REQ-001.md` `doc/requirements/REQ-004.md` | 同步密钥加密存储、列类型、文件清单与遗留项 | REQ-005 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-005.md` | 全量测试 127 passed、MySQL 落库密文实测与浏览器确认弹窗通过，状态由已确认改为已验证 | REQ-005 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-006.md` | 登记移除向量角色与 `dimensions` 参数的范围与规则 | REQ-006 |
| 2026-12-11 | 修改 | `backend/app/routers/models.py` | `KIND_VALUES` 去掉 `vector`，`ModelParamsIn` 去掉 `dimensions`，`_apply_params` 去掉向量分支 | REQ-006 |
| 2026-12-11 | 修改 | `backend/tests/demo_data.py` `backend/tests/test_models.py` | 夹具删除 `glint-embedding`，用例改为断言 `vector` 返回 400、`dimensions` 入参被忽略，全量 127 passed | REQ-006 |
| 2026-12-11 | 修改 | `assets/js/models_apis.js` `assets/data.js` | `MODEL_KIND` 去掉 `vector`，副标题去掉「与向量化」，`max_tokens` 不再回填与提交 `dimensions`，演示数据删除 `glint-embedding` | REQ-006 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/models-apis.md` `doc/requirements/REQ-004.md` `doc/requirements/REQ-005.md` | 同步角色取值、参数键、文件清单与遗留项 | REQ-006 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-006.md` | 全量测试 127 passed、MySQL 无向量残留与浏览器实测通过，状态由已确认改为已验证 | REQ-006 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-007.md` | 登记渠道字典移除 YouTube 与 Instagram 的范围与规则 | REQ-007 |
| 2026-12-11 | 修改 | `backend/app/seeds/platforms.py` `backend/tests/test_meta.py` `backend/tests/demo_data.py` `backend/tests/test_materials.py` `backend/tests/test_dashboard.py` | 渠道字典由 12 条改为 10 条，夹具删除两条渠道素材，断言与 `SEEDED_TOTAL` 同步 | REQ-007 |
| 2026-12-11 | 修改 | `assets/data.js` | 演示数据去掉 youtube、ins 渠道条目及其素材、分布、筛选字段块与预设 | REQ-007 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/requirements/REQ-001.md` `doc/structure/backend.md` | 同步渠道字典取值、初始化策略与关联 ID | REQ-007 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-007.md` | 全量测试通过、生产库渠道行删除与残留检索通过，状态由已确认改为已验证 | REQ-007 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-008.md` | 登记新建采集向导、统一查询条件与工具渠道绑定的范围、规则与验收标准 | REQ-008 |
| 2026-12-11 | 新增 | `backend/app/core/search_catalog.py` `backend/app/routers/collect.py` `backend/app/models/batch.py` | 内置 7 渠道关键词列表查询接口目录与 6 项统一查询条件，新增 `GET /collect/schema` 与 `POST /collect/batches` 落库批次 | REQ-008 |
| 2026-12-11 | 修改 | `backend/app/models/tool.py` `backend/app/models/__init__.py` `backend/app/routers/tools.py` `backend/app/seeds/tools.py` `backend/app/main.py` | 工具新增 `content_type` 列与渠道绑定校验，类型固定 `api`，初始化只留 7 条渠道工具，注册采集路由 | REQ-008 |
| 2026-12-11 | 修改 | `backend/tests/test_tools.py` `backend/tests/test_collect.py` | 重写工具用例并新增采集用例，全量 146 passed | REQ-008 |
| 2026-12-11 | 修改 | `assets/js/collect.js` `assets/js/manage.js` `assets/js/core.js` | 新建采集向导落地（渠道、工具、只读内容类型、条件按渠道禁用、发起落库），工具页可绑定渠道与采集内容类型 | REQ-008 |
| 2026-12-11 | 修改 | 生产库 `glint` | 手工新增 `tools.content_type` 列，删除 3 条非关键词列表查询工具，7 条工具内容类型置 `article`，新建 `collect_batches` 表 | REQ-008 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/collect.md` `doc/structure/manage.md` `doc/structure/backend.md` `doc/structure/_index.md` | 同步接口实现、表结构、文件清单与反向索引 | REQ-008 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-008.md` | 全量测试 146 passed、生产库核对与浏览器实测通过，状态由已确认改为已验证 | REQ-008 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-009.md` | 登记模型测试按钮真实连通性探测与模型数据初始化的范围、规则与验收标准 | REQ-009 |
| 2026-12-11 | 新增 | `backend/app/core/llm.py` | 按 OpenRouter 约定实现 `chat/completions` 最小探测请求与结果判定 | REQ-009 |
| 2026-12-11 | 修改 | `backend/app/routers/models.py` `backend/tests/test_models.py` | 测试接口改为真实探测并回写状态，补 6 条用例，全量 150 passed | REQ-009 |
| 2026-12-11 | 修改 | `assets/js/models_apis.js` | 测试按钮按服务端探测结果提示，三种状态分别提示 | REQ-009 |
| 2026-12-11 | 修改 | 生产库 `glint` | 手工写入 1 条 `minimax/minimax-m4` 模型记录并设为唯一启用，密钥留空待填 | REQ-009 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/models-apis.md` `doc/structure/_index.md` `doc/requirements/REQ-009.md` | 同步探测接口规则、初始化数据、文件清单、反向索引与验收证据 | REQ-009 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-009.md` | 全量测试 150 passed、OpenRouter 请求格式验证与浏览器实测通过，状态由已确认改为已验证 | REQ-009 |
| 2026-12-11 | 修改 | `doc/requirements/REQ-009.md` | 用户填入真实密钥后浏览器复测通过（接口 200、连接正常、成功率 100%），补验收证据并结掉真实密钥遗留项 | REQ-009 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-010.md` | 登记去掉成本、卡片删除入口与删除限制（启用中与最后一个模型不可删）的范围、规则与验收标准 | REQ-010 |
| 2026-12-11 | 修改 | `backend/app/models/model.py` `backend/app/routers/models.py` `backend/tests/demo_data.py` `backend/tests/test_models.py` | 去掉 `cost` 的 ORM 映射与出参，删除接口改为启用中与最后一个模型不可删（409、不补位），删除用例同步重写 | REQ-010 |
| 2026-12-11 | 修改 | `assets/js/models_apis.js` | 卡片去掉成本展示、增加「删除模型」按钮，被拒绝时弹框提示原因 | REQ-010 |
| 2026-12-11 | 修改 | 生产库 `glint` | 手工执行 `ALTER TABLE models DROP COLUMN cost` | REQ-010 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/models-apis.md` | 同步删除接口规则、去成本后的字段与文件职责 | REQ-010 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-010.md` | 全量测试 150 passed、浏览器实测通过，状态由已确认改为已验证 | REQ-010 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-011.md` | 登记新增 GPT 与 DeepSeek 最新对话模型记录的范围、规则与验收标准 | REQ-011 |
| 2026-12-11 | 修改 | 生产库 `glint` | 手工新增 `openai/gpt-6.2-astra` 与 `deepseek/deepseek-v4-pro-0813` 两条模型记录，密钥密文与 `minimax/minimax-m4` 一致，均为未启用 | REQ-011 |
| 2026-12-11 | 修改 | `doc/tech/database.md` | 同步 `models` 手工写入记录与 `openai/gpt-5.2` 已不存在 | REQ-011 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-011.md` | 生产库核对与浏览器实测通过，状态由已确认改为已验证 | REQ-011 |
| 2026-12-11 | 新增 | `doc/requirements/REQ-012.md` | 登记工具测试连接真实探测 TikHub 搜索端点的范围、规则与验收标准 | REQ-012 |
| 2026-12-11 | 新增 | `backend/app/core/tikhub.py` | 按 TikHub 约定实现搜索端点最小探测请求与结果判定 | REQ-012 |
| 2026-12-11 | 修改 | `backend/app/core/search_catalog.py` `backend/app/routers/tools.py` | 目录补 B 站、知乎的探测必填参数；测试连接改为真实探测并回写状态、成功率与最近运行 | REQ-012 |
| 2026-12-11 | 修改 | `backend/tests/test_tools.py` | 改写测试连接用例并补探测请求与错误映射用例，全量 154 passed | REQ-012 |
| 2026-12-11 | 修改 | `assets/js/manage.js` | 工具测试按钮按服务端探测文案与状态提示 | REQ-012 |
| 2026-12-11 | 修改 | `doc/tech/api.md` `doc/structure/backend.md` `doc/structure/manage.md` `doc/structure/_index.md` | 同步测试连接规则、文件清单与反向索引 | REQ-012 |
| 2026-12-11 | 状态 | `doc/requirements/REQ-012.md` | 全量测试 154 passed、浏览器实测 7 个工具真实探测通过，状态由已确认改为已验证 | REQ-012 |
| 2026-12-15 | 新增 | `doc/requirements/REQ-013.md` | 登记条件预设、采集审核、采集批次三菜单落地的范围、规则与验收标准 | REQ-013 |
| 2026-12-15 | 新增 | `backend/app/routers/presets.py` `backend/app/routers/review.py` `backend/app/models/preset.py` `backend/app/models/job.py` `backend/app/models/review.py` `backend/app/core/collector.py` `backend/app/core/screening.py` `backend/app/core/worker.py` | 落地条件预设与采集审核接口、三张新表模型、TikHub 采集与 AI 初筛、批次执行后台线程 | REQ-013 |
| 2026-12-15 | 修改 | `backend/app/routers/collect.py` `backend/app/routers/materials.py` `backend/app/models/batch.py` `backend/app/models/material.py` `backend/app/models/__init__.py` `backend/app/main.py` | 批次列表、详情、暂停与继续；素材出参带审核入库来源；注册新表模型与预设、审核路由 | REQ-013 |
| 2026-12-15 | 修改 | `assets/js/review.js` `assets/js/manage.js` `assets/js/collect.js` `assets/js/library.js` `assets/js/core.js` `assets/styles.css` | 条件预设、采集审核、采集批次三菜单改为读真实接口；新建采集去掉预设加载；素材详情显示审核入库来源 | REQ-013 |
| 2026-12-15 | 新增 | `backend/tests/test_presets.py` `backend/tests/test_review.py` `backend/tests/test_worker.py` | 登记预设、审核、批次执行用例 | REQ-013 |
| 2026-12-15 | 修改 | `backend/tests/conftest.py` `backend/tests/test_collect.py` `backend/tests/test_materials.py` | 夹具与用例同步批次列表、详情、暂停继续与素材来源，全量 202 passed | REQ-013 |
| 2026-12-15 | 修改 | 生产库 `glint` | 新建 `collect_presets`、`collect_jobs`、`review_items` 三张表，扩展 `collect_batches` 与 `materials` 的列与索引 | REQ-013 |
| 2026-12-15 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/review.md` `doc/structure/manage.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` `doc/requirements/REQ-013.md` | 按实现与生产库回写接口、表结构、文件清单与反向索引 | REQ-013 |
| 2026-12-15 | 状态 | `doc/requirements/REQ-013.md` | 全量测试 202 passed、生产库与浏览器实测三菜单通过，状态由已确认改为已验证 | REQ-013 |
| 2026-12-15 | 修改 | `doc/structure/shell.md` `doc/structure/library.md` `doc/structure/collect.md` | 去掉未实现占位页旧表述，补弹窗层级、素材来源区块、新建采集立即后台采集 | REQ-013 |
| 2026-12-15 | 新增 | `doc/requirements/REQ-014.md` | 根据原端点恢复的实测响应，先登记解析分页、探测默认参数与回归范围；密钥不变 | REQ-014 |
| 2026-12-15 | 修改 | `backend/app/core/collector.py` `backend/app/core/search_catalog.py` `backend/app/core/worker.py` | 补两渠道解析分页与共享默认参数，执行器按 has_more 处理非内容卡片页 | REQ-014 |
| 2026-12-15 | 修改 | `backend/tests/test_worker.py` `backend/tests/test_tools.py` | 新增 32 条测试实例，全量 234 passed；完整响应离线回放小红书 20 条、公众号 37 条 | REQ-014 |
| 2026-12-15 | 修改 | `doc/requirements/REQ-007.md` `doc/requirements/REQ-008.md` `doc/requirements/REQ-012.md` `doc/requirements/REQ-013.md` `doc/tech/tikhub.md` `doc/tech/api.md` `doc/tech/overview.md` `doc/tech/reuse.md` `doc/structure/backend.md` `doc/structure/_index.md` | 更新恢复状态、实测结构、分页约定与文件符号；保留历史验收证据 | REQ-014 |
| 2026-12-15 | 状态 | `doc/requirements/REQ-014.md` | 全量 234 passed、原始响应离线回放与文档一致性检查通过，状态由已确认改为已验证；密钥与地址未改 | REQ-014 |
| 2026-12-15 | 修改 | `doc/requirements/REQ-014.md`；`tikhub-retest-evidence/` | 补 ego 浏览器实测请求标识与截图、西瓜 403 原因、后端真实请求与重载后测试连接结果；登记旧日志唯一键冲突待排查 | REQ-014 |
| 2026-12-15 | 新增 | `doc/requirements/REQ-015.md` | 用户要求全局移除西瓜视频，登记种子、搜索目录、分页、测试、文档及生产备份事务清理范围；保留通用能力，不加代码注释 | REQ-015 |
| 2026-12-15 | 修改 | `backend/app/seeds/platforms.py` `backend/app/seeds/tools.py` `backend/app/core/search_catalog.py` `backend/app/core/collector.py` | 移除西瓜视频渠道种子、工具种子、搜索目录与专属分页；保留通用数值区间与未知解析器处理 | REQ-015 |
| 2026-12-15 | 修改 | `backend/tests/test_meta.py` `backend/tests/test_tools.py` `backend/tests/test_collect.py` `backend/tests/test_worker.py` | 更新九渠道、六工具与六搜索渠道断言，补移除渠道拒绝用例，数值区间改用合成目录并新增 11 个测试实例，未知解析器改用 unknown | REQ-015 |
| 2026-12-15 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/tech/tikhub.md` `doc/tech/overview.md` `doc/tech/reuse.md` `doc/structure/backend.md` `doc/structure/_index.md` | 同步当前渠道范围、通用能力、初始化边界与测试数量；生产备份事务清理及重启验证结果见 REQ-015 | REQ-015 |
| 2026-12-15 | 修改 | `doc/requirements/REQ-001.md` `doc/requirements/REQ-007.md` `doc/requirements/REQ-008.md` `doc/requirements/REQ-012.md` `doc/requirements/REQ-013.md` `doc/requirements/REQ-014.md` | 历史验收注明西瓜视频已移除，不再列为待恢复渠道；原始证据保留 | REQ-015 |
| 2026-12-15 | 状态 | `doc/requirements/REQ-015.md` | 代码回归记录为全量测试 245 passed、2 warnings、94.78s，文档一致性检查通过、编辑器诊断为空；生产清理与 ego 界面验证现已完成，状态为已验证；未新增代码注释 | REQ-015 |
| 2026-12-15 | 验收回写 | `doc/requirements/REQ-015.md` `doc/tech/database.md` `doc/tech/overview.md` | 本轮实际备份并事务删除 `platforms.id='xigua'` 与 `tools.id=3`，重启未补回，现为 9 渠道、6 工具，其他记录逐行未变；ego 实测采集、工具、预设、素材、审核、批次、概览均无西瓜视频；备份位置已登记 | REQ-015 |
| 2026-12-15 | 文档纠正 | `doc/requirements/REQ-001.md` `doc/requirements/REQ-007.md` `doc/requirements/REQ-008.md` `doc/requirements/REQ-012.md` `doc/requirements/REQ-013.md` `doc/requirements/REQ-014.md` `doc/INDEX.md` | 纠正 REQ-015 生产操作的过期表述，保留各轮历史验收事实；本次仅回写 doc，不重复执行生产操作 | REQ-015 |
| 2026-12-16 | 修复与自动验证 | `backend/app/core/collector.py` `backend/app/core/worker.py` `backend/app/core/config.py` `backend/app/models/job.py` `backend/app/routers/collect.py` `backend/tests/conftest.py` `backend/tests/test_worker.py` `backend/tests/test_collect.py` `assets/js/manage.js` | 记录已完成的抖音分页、游标/预算保护、诊断契约及批次展示修复；后端代理全量 296 passed、2 既有 warnings、124.45s，新增 51 实例；manage.js 语法与 18 项离线断言通过，合成浏览器不等同生产验收 | BUG-007 |
| 2026-12-16 | 主代理生产验收 | `collect_jobs.diagnostics`、端口 8000 服务、生产批次列表与详情 | 主代理已停服备份、执行 JSON NULL 列迁移、核对 4 条旧 jobs 除新增 NULL 外不变及批次 4 全字段不变，并重启、实测 104/500 与累计处理 139 次；未重跑批次 4、未提高默认 20 页预算、未调用收费上游/LLM，历史原因仍未知 | BUG-007 |
| 2026-12-16 | 实现与自动验证 | `assets/js/core.js` `assets/js/library.js` `assets/js/review.js` `assets/styles.css` | 记录已完成的安全原文链接、同步单次开窗/手动退路、事件隔离和互动指标复用；前端代理三个 JS 语法与 22 项 Node 测试通过 | REQ-016 |
| 2026-12-16 | 主代理额外 CSS 修正 | `assets/styles.css` `.url-box` `#rev-tabs .segmented` | 主代理将超大原文图标固定 16px 并让长链接换行，给审核分段栏补 max-width:100%/flex-wrap:wrap，修复 375px 视口撑至 684px；最终四档视口无整页横向溢出 | REQ-016 |
| 2026-12-16 | 主代理浏览器验收 | 审核列表/详情、素材网格/表格/详情 | 五视图真实抖音到达、Enter、opener=null、受控模拟 null 的手动退路、复选与收藏恢复、320/375/768/1440px 通过；未捕获首次请求头，不宣称逐请求 Referrer 验证；200% 缩放、真实拦截设置、修饰键与审核写入未全部逐项浏览器重测 | REQ-016 |
| 2026-12-16 | 状态与文档同步 | `doc/bugs/BUG-007.md` `doc/requirements/REQ-016.md` `doc/tech/database.md` `doc/tech/api.md` `doc/tech/overview.md` `doc/tech/reuse.md` `doc/structure/_index.md` `doc/structure/backend.md` `doc/structure/manage.md` `doc/structure/shell.md` `doc/structure/library.md` `doc/structure/review.md` `doc/INDEX.md` | 依据主代理实际工具核验记录将两项状态改为已验证，纠正待迁移/待浏览器验收，登记诊断与安全原文/指标复用及相关日期；严格区分自动、合成、真实生产验证与未测范围 | BUG-007、REQ-016 |
| 2026-12-16 | 需求登记、实现与验证 | `doc/requirements/REQ-017.md` `assets/js/collect.js` `backend/app/routers/collect.py` `backend/tests/test_collect.py` `backend/tests/test_presets.py` | 先读索引与相关文档后登记；每次采集条数默认/重置及后端缺省改为 100，右侧建议不超过 200 但无新增硬限制；全量 306 passed、2 既有 warnings、171.67s，12 项 Node 断言及三档合成浏览器通过；未调用收费请求、未改历史数据/预设语义、未新增注释 | REQ-017 |
| 2026-12-16 | 文档回写 | `doc/tech/api.md` `doc/tech/overview.md` `doc/structure/collect.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` | 同步缺省值、200 仅建议、测试与文件定位；REQ-017 已验证 | REQ-017 |
| 2026-12-16 | 运行服务与页面验证 | `doc/requirements/REQ-017.md` | 确认无运行中任务后重启，OpenAPI默认100；真实页面强刷后标签/右侧提示/默认100正确，输入201有效、重置100，无收费调用；旧静态缓存需强刷 | REQ-017 |
| 2026-12-16 | 已完成实现与自动验证登记 | REQ-018 前后端实现及隔离验证记录 | 完整 contain 封面/缩放、独立页内原文层、可见入库/提交锁，移除自动 window.open 及 sourcePopupFeatures；素材 coverUrl 与五类审核写入口有序锁；前端 104 项通过、后端定向 57 passed/全量 337 passed、2 既有 warnings、191.51s，新增 31 实例；不等同生产 MySQL 并发验证 | REQ-018 |
| 2026-12-16 | 已完成主流程验收登记 | 独立 SQLite 8139、生产 8000 只读联调及运行收尾 | 主流程实际完成草稿保留→保存复筛→真实入库，来源/封面/标签/备注/互动数保留，串行重复请求跳过且素材仍 1；此前确认无 running 批次后重启 8000，20 条审核行入口及真实封面只读验证，无迁移或生产审核/素材写入，无收费调用；抖音网站区域无可读正文，不误报嵌入成功；隔离服务与空间 31 已关闭 | REQ-018 |
| 2026-12-16 | 状态与文档同步 | `doc/requirements/REQ-018.md` `doc/requirements/REQ-016.md` `doc/INDEX.md` `doc/structure/_index.md` `doc/structure/shell.md` `doc/structure/library.md` `doc/structure/review.md` `doc/structure/backend.md` `doc/tech/reuse.md` `doc/tech/api.md` `doc/tech/overview.md` | 按系统 Temp 核验笔记将 REQ-018 改为已验证，旧开窗/未交付居中标为历史；纠正待真实联调表述，同步复用/接口/文件定位及第三方完整嵌入与并发边界；连带纠正总览旧默认开窗说明。本次仅改 doc，不操作代码/生产、不重跑收费请求 | REQ-018、REQ-016 |
| 2026-12-16 | 真实浏览器验收与状态回写 | `doc/requirements/REQ-019.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/INDEX.md` | ego 空间 36 验收独立窗口、opener null、iframe 0、草稿保留、图片缩放、Esc 分层与手动新标签退路；窗口几何被浏览器忽略记为第三方限制；状态由实施中改为已验证 | REQ-019 |
| 2026-12-16 | 修复后真实复测、端到端与回归 | `doc/requirements/REQ-020.md` `doc/tech/api.md` `doc/tech/tikhub.md` `doc/tech/overview.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/INDEX.md` | 六渠道真实复测 13 次 + 隔离端到端 5 次、真实 AI 6 次；修复 AI 截断与评论入口；全量 501 passed；小红书上游 400 未解决，自然耗尽与生产并发未验证；预算已用满 | REQ-020 |
| 2026-12-16 | 需求登记、实现与隔离验证 | `doc/requirements/REQ-021.md` `backend/app/routers/collect.py` `assets/js/manage.js` `assets/js/collect.js` `backend/tests/test_collect.py` | 失败批次可删除（批次 + 任务 + 全部审核项，素材保留，仅 failed，二次确认）；开始采集成功后跳转采集批次页；新增 7 个删除用例，定向 52 passed、全量 508 passed；隔离 SQLite + 本地假上游浏览器实测通过，未调用真实 TikHub/AI、未写生产数据 | REQ-021、BUG-005 |
| 2026-12-16 | 文档回写 | `doc/tech/api.md` `doc/tech/reuse.md` `doc/structure/backend.md` `doc/structure/manage.md` `doc/structure/collect.md` `doc/structure/_index.md` `doc/bugs/BUG-005.md` `doc/requirements/REQ-021.md` `doc/INDEX.md` | 同步 DELETE 接口、删除与跳转实现定位、隔离验证证据与未验证范围；BUG-005 记录原型期修复回退与再次修复；REQ-021 状态由实施中改为已验证 | REQ-021、BUG-005 |
| 2026-12-16 | 服务重载与只读核对 | 端口 8000 服务、生产批次/任务/审核项计数 | 确认无 running/paused 批次后重启加载新后端；首页 200、OpenAPI 含 `DELETE /collect/batches/{batch_id}`、无 token 调用 401，批次 10（done 3 + failed 7）、任务 10、审核项 116 不变；未做生产浏览器复测、未写生产数据 | REQ-021 |
| 2026-12-18 | 新增 | `doc/requirements/REQ-022.md` | 登记 AI 初筛系统提示词独立配置与五类筛选规则的范围、决策、验收与限制 | REQ-022 |
| 2026-12-18 | 修改 | `backend/app/models/screen_setting.py` `backend/app/models/__init__.py` `backend/app/core/screening.py` `backend/app/routers/models.py` `assets/js/models_apis.js` `assets/js/core.js` `backend/tests/test_models.py` `backend/tests/test_worker.py` | 提示词改存 `screen_settings` 单行表并新增 `GET/PUT /models/screen-prompt`；内置提示词改写为五类规则、命中任一即不通过；模型管理页新增独立提示词配置块并移除模型卡片与抽屉的 System Prompt；定向 142 passed、全量 509 passed、7 skipped | REQ-022 |
| 2026-12-18 | 隔离端到端与服务重载只读核对 | 隔离 SQLite 8139、端口 8000 服务、`screen_settings` 表 | 隔离环境验证保存提示词不影响启用状态、切换模型与改模型提示词都不改全局提示词、空白恢复默认；确认无 running/paused 批次后重启 8000，OpenAPI 含两个新接口、无 token 401、`screen_settings` 0 行、批次与审核项计数不变；未调用真实 TikHub/AI | REQ-022 |
| 2026-12-18 | 文档回写 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/models-apis.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/INDEX.md` | 同步 55/56 号接口、13 张表与 `screen_settings` 结构、提示词独立性实现定位与验证边界 | REQ-022 |
| 2026-12-22 | 新增 | `doc/requirements/REQ-023.md` `doc/bugs/BUG-008.md` | 登记去掉全部「通过」入口、人工审核直接入库的范围与规则，以及批量丢弃确认无效的定位与修法 | REQ-023、BUG-008 |
| 2026-12-22 | 修改 | `backend/app/routers/review.py` `assets/js/review.js` `backend/tests/test_review.py` | 入库不再校验人审状态，确认入库即记人工通过并写审核人与时间；补 `human_drop`、`dropped` 计数；前端去掉行内、工具栏与抽屉的「通过」入口，批量弹窗只丢弃并取焦点、提交锁、失败保留弹窗与输入、结果条常驻更新数与跳过原因；新增直接入库用例，删除旧前置用例 | REQ-023、BUG-008 |
| 2026-12-22 | 自动回归与隔离浏览器验收 | 隔离 SQLite 8139 | 定向 `tests/test_review.py` 39 passed、全量 509 passed、7 skipped、1 warning、210.18s；隔离实例验收直接入库、抽屉已标记项、批量丢弃提交锁与跳过原因、失败重试、结果条关闭、只选已入库项，无 JS 报错；未写生产数据、未调用真实 TikHub/AI，键盘激活确认按钮未验证 | REQ-023、BUG-008 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-023.md` `doc/bugs/BUG-008.md` `doc/requirements/REQ-013.md` `doc/requirements/REQ-018.md` `doc/tech/api.md` `doc/tech/reuse.md` `doc/tech/overview.md` `doc/structure/review.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` | 同步直接入库接口口径与计数、被 REQ-023 取代的历史前置表述、审核模块入口定位与验证边界；状态按实测口径回写 | REQ-023、BUG-008 |
| 2026-12-22 | 新增 | `doc/requirements/REQ-024.md` | 登记「丢弃」改为直接删除（硬删除、三处确认框）、列表只显示待审批入库项与四项计数的范围、规则与验收 | REQ-024 |
| 2026-12-22 | 修改 | `backend/app/routers/review.py` `assets/js/review.js` `backend/tests/test_review.py` | 新增 `DeleteIn` 与 `delete_items()` 硬删除并保护已入库项；`list_items()` 只返回待审批入库项，`STATUS_VALUES` 与 `COUNT_KEYS` 收敛为四项；前端行内、工具栏、抽屉三处「丢弃」改为「删除」加确认框，抽屉去掉复筛结论下拉；测试重写列表用例并新增三个删除用例 | REQ-024 |
| 2026-12-22 | 自动回归与隔离浏览器验收 | 隔离 SQLite 8139 | 定向 `tests/test_review.py` 43 passed、全量 513 passed、7 skipped、1 warning、222.20s；隔离实例验收行内、批量、抽屉三处确认框与取消路径、删除后刷新与计数、结果条、已入库 id 跳过且素材保留、批次 `collected` 不变、`status=library` 等取值 400，无 JS 报错；未写生产数据、未调用真实 TikHub/AI，键盘激活确认按钮未验证 | REQ-024 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-024.md` `doc/requirements/REQ-023.md` `doc/bugs/BUG-008.md` `doc/requirements/REQ-013.md` `doc/requirements/REQ-018.md` `doc/tech/api.md` `doc/tech/reuse.md` `doc/tech/overview.md` `doc/structure/review.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` | 同步 57 号删除接口、列表范围与四项计数口径、被 REQ-024 取代的丢弃表述、审核模块入口定位与验证边界；状态按实测口径回写 | REQ-024、REQ-023、BUG-008、REQ-013、REQ-018 |
| 2026-12-22 | 重启生产服务 | 端口 8000 `uvicorn app.main:app --host 127.0.0.1 --port 8000` | 旧进程缺少 `POST /review/items/delete`，页面删除落到 `/review/items/{item_id}` 返回 405，用户 4 次删除均因此失败；确认无 running/paused 批次后按原命令重启，重启后 openapi 含删除接口，列表 `total 111` 与库内待审批条数一致，不存在 id 与已入库 id 均跳过、素材与行不变、空 `ids` 400，审核项 166、素材 4、批次 9 前后一致；未在生产执行真实删除 | REQ-024 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-024.md` `doc/INDEX.md` | 登记删除失败根因（生产未重启导致 405）、重启与无损验证证据、仍未验证范围 | REQ-024 |
| 2026-12-22 | 生产数据操作 | 生产库 `review_items`（仅页面待审批项） | 按用户要求硬删除执行时全部 68 条待审批入库项（分 50 + 18 两批，均 200、无跳过），删除前先备份到系统 Temp；删除后审核列表 `total 0`、`counts` 全 0，库内剩 55 行（已入库 4 行 + 隐藏的历史人工已处理 51 行），素材 4 条与已入库行不变，批次 8 个、已采合计 166 不变，无 running/paused 批次 | REQ-024 |
| 2026-12-22 | 新增 | `doc/requirements/REQ-025.md` | 登记条件预设卡片紧凑化与「每次采集条数」的范围、规则与 9 条验收标准 | REQ-025 |
| 2026-12-22 | 修改 | `backend/app/routers/presets.py` `backend/tests/test_presets.py` | `FILTER_KEYS` 增至 8 键并新增 `limit`（1–200，新建缺省 20），`_limit_out`/`_stored_limit`/`_create_filters` 负责校验与回落，PUT 未传时保留已存条数，`run` 的 `limit` 改可选取预设条数且不写入批次 `filters`；新增 3 条用例 | REQ-025 |
| 2026-12-22 | 修改 | `assets/js/review.js` `assets/styles.css` | 新建/编辑弹窗必填条数、卡片追加「每次采集 N 条」chip、执行弹窗预填与校验；预设网格改 auto-fill 210px 紧凑卡片、add 卡片 min-height 120px 且 plus 图标 20×20px | REQ-025 |
| 2026-12-22 | 自动回归与隔离浏览器验收 | 隔离 SQLite 8139 | 定向 `tests/test_presets.py` 13 passed、全量 516 passed、7 skipped、1 warning、236.57s；隔离实例验收新建 120、编辑 60、0/201/1.5/空被前端拦截且不发请求、历史预设回填 20、执行预填与批次 `total`、批次 `filters` 不含 `limit`、卡片 221×207px 且无整页横向溢出；未写生产数据、未调用真实 TikHub/AI，760px 以下单列未实测 | REQ-025 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-025.md` `doc/requirements/REQ-013.md` `doc/tech/api.md` `doc/tech/database.md` `doc/tech/overview.md` `doc/structure/review.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` | 同步 8 键 filter（`collect_presets.filters` 新增 `limit`、批次 `filters` 不带入）、`run` 的 `limit` 可选来源、卡片尺寸与验证边界；状态按实测口径回写 | REQ-025、REQ-013 |
| 2026-12-22 | 生产服务重启 | 生产 `127.0.0.1:8000` | 用户确认后停掉旧 uvicorn（含 venv 启动器）并按原命令重启加载 REQ-025 后端；`/openapi.json` 核对 `PresetIn` 含 `limit`、`/api/v1/presets/{preset_id}/run` 的 `limit` 可选（1–200 或 null），`/api/v1/presets` 未带令牌返回 401；前端静态资源无版本号，浏览器需强刷；无表结构变更、未写生产数据 | REQ-025 |
| 2026-12-22 | 修改 | `assets/js/review.js` | 采集审核列表删除「人工复筛」「状态」两列，表头与行同步为 勾选/内容/渠道/AI 初筛/操作 五列，并清理行内不再使用的 `hu`、`huDef`、`finDef`；详情抽屉、状态筛选与接口不变 | REQ-013 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-013.md` `doc/structure/review.md` `doc/structure/_index.md` `doc/INDEX.md` | 记录列表列精简的现状与核对方式：`review.js` 语法通过、表头 5 个 `<th>`、行 5 个 `<td>`、无残留引用；未做带令牌的生产页面实操，浏览器需强刷 | REQ-013 |
| 2026-12-22 | 修改 | `assets/js/review.js` | 采集审核列表把「渠道」「AI 初筛」两列前移到「内容」之前，列顺序变为 勾选/渠道/AI 初筛/内容/操作，表头与行同步 | REQ-013 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-013.md` `doc/structure/review.md` `doc/structure/_index.md` `doc/INDEX.md` | 同步列顺序：核对 `review.js` 语法通过、表头 5 个 `<th>`、行 5 个 `<td>`、表头与行顺序一致（渠道 → AI 初筛 → 内容 → 操作）；未做带令牌的生产页面实操，浏览器需强刷 | REQ-013 |
| 2026-12-22 | 新建 | `doc/bugs/BUG-009.md` | 记录 AI 超时与模型返回结构异常：生产只读核对 5 条失败全为「模型返回结构异常」（批次 19，MiniMax M4，`maxTokens` 256）；补跑记录的原始返回证实推理把 256 预算用完、`content` 为 `null` 且 `finish_reason=length` | BUG-009 |
| 2026-12-22 | 修改 | `backend/app/core/screening.py` | 失败按类型分类，可重试的失败（调用超时、网络错误、408/429/5xx、响应体不是 JSON、结构异常、输出不是 JSON）最多共尝试 3 次；内容为空且被截断时同样在下一次加倍 `max_tokens`；接口地址无效与其余 4xx 不重试；三次都失败才标 timeout 并追加「（共尝试 3 次）」 | BUG-009 |
| 2026-12-22 | 修改 | `backend/tests/test_worker.py` | 更新超时断言，新增 4 例：三次后放弃、重试中成功、不可重试失败只请求一次、5xx 重试与空输出加倍 | BUG-009 |
| 2026-12-22 | 自动回归与生产补跑 | `backend/tests`、生产 MySQL `review_items` | 定向 13 passed，全量 520 passed、7 skipped、1 warning、214.01s；经用户确认补跑批次 19 待审批的 4 条（ID 168、171、176、184），共 8 次真实请求，每条都是第一次 256 被截断、第二次 512 成功，4 条均改为 AI 不通过；补跑后超时仅剩已入库的 ID 187 | BUG-009 |
| 2026-12-22 | 文档回写 | `doc/bugs/BUG-009.md` `doc/tech/reuse.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/INDEX.md` | 记录根因、修复规则与验收 | BUG-009 |
| 2026-12-22 | 生产配置 | 生产 MySQL `models`（id 10，MiniMax M4） | 经用户确认把 `params.maxTokens` 由 256 调为 1024（`temperature` 0.3 不变），用与接口相同的 `_apply_params` 写入 | BUG-009 |
| 2026-12-22 | 生产重启 | 端口 8000 服务 | 经用户确认停止旧进程后重新启动，`/openapi.json` 返回 200，监听进程启动时间晚于 `screening.py` 修改时间；重启后还没有新采集，新重试逻辑未在生产批次上实际触发 | BUG-009 |
| 2026-12-22 | 新增 | `doc/requirements/REQ-026.md` | 登记「采集内容比对素材库去重后才显示在采集审核列表」的范围、规则与验收标准；已与用户确认四条口径：判定沿用原判定（同渠道 + 同链接）、只比对素材库同渠道、重复项直接丢弃不写入审核项、存量待审批重复项一并清理 | REQ-026 |
| 2026-12-22 | 修改 | `backend/app/routers/review.py` `_not_in_materials()`、`list_items()` | 审核列表查询追加素材库同渠道同链接的 `NOT EXISTS` 过滤，显示前完成去重，`total`、`counts`、`modelDistribution` 与分页同步；采集端 `_insert_item()` 现有写入前去重不改 | REQ-026 |
| 2026-12-22 | 修改 | `backend/tests/test_review.py`、`backend/tests/test_worker.py` | 新增列表去重用例（同渠道隐藏、跨渠道不隐藏、无链接素材不隐藏、计数同步、隐藏项仍在库）与采集端跨渠道不判重用例；定向 9 passed、全量 522 passed、7 skipped、1 既有 warning、231.10s | REQ-026 |
| 2026-12-22 | 生产核对与重启 | 生产 MySQL、端口 8000 服务 | 只读核对 `review_items` 75 条、待审批 18 条、`materials` 6 条，待审批与素材库同渠道同链接 0 条，未做任何删除；按用户确认在无活跃批次（`done` 8、`failed` 2）时重启加载新版，`/openapi.json` 200，监听进程 25284 | REQ-026 |
| 2026-12-22 | 修改 | `doc/tech/api.md`、`doc/structure/review.md`、`doc/structure/backend.md`、`doc/structure/_index.md` | 回写列表去重口径、实现与验证边界 | REQ-026 |
| 2026-12-22 | 修改 | `assets/js/review.js` `revResultsHtml()`、`revRowHtml()` | 采集审核列表把「内容」列调到「AI 初筛」之前，列顺序变为 勾选/渠道/内容/AI 初筛/操作，表头与行同步；列内容、列数、交互与接口不变 | REQ-013 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-013.md`、`doc/structure/review.md`、`doc/structure/_index.md`、`doc/INDEX.md` | 同步列顺序并记录验证：`node --check assets/js/review.js` 通过，表头与行单元格顺序一致（勾选 → 渠道 → 内容 → AI 初筛 → 操作）；未做带登录令牌的浏览器验收，前端无版本号需强刷 | REQ-013 |
| 2026-12-22 | 修改 | `assets/js/review.js` `revResultsHtml()`、`revRowHtml()` | 按用户澄清保持列顺序不变（不把「AI 初筛」移到「内容」之前），只给「AI 初筛」列表头与行单元格加行内 `padding-right: 24px`，与右侧「操作」列拉开间距；`node --check` 通过，样式与接口未改 | REQ-013 |
| 2026-12-22 | 修改 | `assets/js/review.js` `revResultsHtml()`、`revRowHtml()` | 按用户「中间太空了，在不改页面布局的情况下改下元素间距」保持列顺序不变，四列表头指定像素宽度（渠道 140px、内容 520px、AI 初筛 700px 并保留 `padding-right: 24px`、操作 170px），渠道格批次信息不换行，让「AI 初筛」整体左移靠向内容；`node --check` 通过，接口与列内容未改 | REQ-013 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-013.md`、`doc/structure/review.md`、`doc/INDEX.md` | 记录列宽分配方案、取舍与验证边界（复刻页 + 无头 Edge 截图 2560/1440 定性核对，未做带令牌的浏览器验收，需强刷） | REQ-013 |
| 2026-12-22 | 新增 | `doc/requirements/REQ-027.md` | 登记「素材库卡片与表格紧凑化、每页 24 条」的范围、规则与 5 条验收标准；已与用户确认四条口径：卡片适中收紧、每页 24 条、表格视图一起收紧、卡片只保留渠道/类型与标签（去掉作者与采集日期、互动指标、批次与「详情」按钮） | REQ-027 |
| 2026-12-22 | 修改 | `assets/js/core.js` `assets/js/library.js` `assets/styles.css` | 素材库每页 9 → 24；网格卡片只保留渠道/类型/收藏、标签与标题；卡片封面 12:5 并裁切铺满、网格 4–6 列、表格在 `#mat-results` 内收紧（行高 57px、缩略图 48×42） | REQ-027 |
| 2026-12-22 | 文档回写 | `doc/requirements/REQ-027.md` `doc/structure/library.md` `doc/structure/_index.md` `doc/INDEX.md` | 回写紧凑化规则、八个视口实测数据与未验证边界；状态由开发中改为已验证 | REQ-027 |
| 2026-12-25 | 新增 | `doc/requirements/REQ-028.md` `doc/INDEX.md` | 登记全站换肤（浅灰底、白色卡片、红色强调、顶部导航、登录页改版）的范围、规则与验收标准；已与用户确认四条口径：全部页面、整体换肤加顶部导航、强调色用截图红色、密度保持现有紧凑 | REQ-028 |
| 2026-12-25 | 修改 | `assets/styles.css` `assets/js/core.js` `assets/js/library.js` `assets/js/review.js` `assets/js/models_apis.js` | 全站换肤：浅灰底 `#f5f5f7`、白色圆角卡片、强调红 `#ff2442`；左侧深色侧栏改为顶部白色导航（纯文字胶囊导航项、搜索与通知入口、账号弹层），窄窗口按 1400/1300/1240/980/760 逐级收窄；登录页改为居中白色卡片；徽标、表格、分页、进度条、提示等改中性色与红色系 | REQ-028 |
| 2026-12-25 | 验证 | `assets/js/core.js` `assets/js/library.js` `assets/js/review.js` `assets/js/models_apis.js` `assets/styles.css` | 四个脚本 `node --check` 通过；`assets/` 残留检索无侧栏与旧登录页类名；登录页真实截图；离线骨架夹具（真实脚本 + 固定夹具，无网络、无凭据）十一档窗口量测导航不裁切、无脚本错误、无整页横向溢出；静态复刻页三档截图 | REQ-028 |
| 2026-12-25 | 文档回写 | `doc/requirements/REQ-028.md` `doc/structure/shell.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/tech/glossary.md` `doc/tech/api.md` `doc/tech/overview.md` `doc/INDEX.md` | 回写换肤规则、顶部导航适配规则、验证证据与未验证边界（未做带登录令牌的各页面验收）；状态由开发中改为已验证 | REQ-028 |
| 2026-12-25 | 新增 | `doc/requirements/REQ-029.md` `doc/INDEX.md` | 登记「菜单还原为左侧栏、登录还原为左右结构、主配色不变」的范围、规则与 5 条验收标准；旧侧栏与登录页源码已随 REQ-028 删除且无可恢复快照，本轮按文档记录的类名与文案重建 | REQ-029 |
| 2026-12-25 | 修改 | `assets/js/core.js` `assets/styles.css` | 导航还原为左侧栏（`railHtml()`、`.rail`、`.rail-foot`、≤980px 抽屉与 `toggle-rail`），顶栏回到 `.main` 内并加面包屑与菜单按钮，登录页还原左右分栏（`.login-brand` / `.login-form-wrap`）；配色沿用 REQ-028，删除顶部横向导航规则与 1400/1300/1240 断点 | REQ-029 |
| 2026-12-25 | 验证 | `assets/js/core.js` `assets/styles.css` | `node --check` 通过；`assets/` 残留检索无顶部横向导航规则与 `nav-label`、`login-meta`；登录页真实截图 1440 / 800；离线骨架夹具（真实脚本 + 固定夹具，无网络、无凭据）在窗口 1440 / 1280 / 1180 / 1024 / 800 / 760 量测侧栏、顶栏、抽屉开合、账号弹层，无脚本错误、无整页横向溢出 | REQ-029 |
| 2026-12-25 | 文档回写 | `doc/requirements/REQ-029.md` `doc/structure/shell.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/tech/glossary.md` `doc/tech/api.md` `doc/tech/overview.md` `doc/INDEX.md` | 回写左侧栏与登录分栏规则、验证证据、未恢复细节与未验证边界；状态由开发中改为已验证 | REQ-029 |
| 2026-12-25 | 新增 | `doc/requirements/REQ-030.md`、素材模型、路由、测试与详情抽屉 | 评论指标展开分层评论，隔离测试 19 通过；经确认重启服务自动建空表 | REQ-030 |
| 2026-12-25 | 修改 | `assets/styles.css` | 去掉评论指标悬停及展开红框，保留整块点击与键盘焦点 | REQ-030 |
| 2026-12-28 | 新增 | `doc/structure/keywords.md` | 登记关键词库模块文件清单与行为约定 | REQ-033 |
| 2026-12-28 | 新增 | `backend/app/models/keyword.py` `backend/app/routers/keywords.py` `backend/tests/test_keywords.py` | 新增分类与关键词两张表模型、9 个接口与定向用例 | REQ-033 |
| 2026-12-28 | 修改 | `backend/app/models/__init__.py` `backend/app/main.py` `backend/app/core/match_rules.py` | 注册新表模型与关键词路由，匹配规则文本折叠函数改为公开 `fold_text` 供关键词查询共用 | REQ-033 |
| 2026-12-28 | 新增 | `assets/js/keywords.js` | 关键词库页面：两个页签、关键词与分类的增删改查、筛选与分页 | REQ-033 |
| 2026-12-28 | 修改 | `assets/js/core.js` `assets/js/collect.js` `assets/styles.css` `index.html` | 新增菜单、路由分支、状态切片与缓存重置；采集关键词输入框加联想下拉；补下拉浮层与分类缩进样式；引入 `keywords.js` | REQ-033 |
| 2026-12-28 | 文档回写 | `doc/INDEX.md` `doc/structure/_index.md` `doc/structure/backend.md` `doc/tech/api.md` `doc/tech/database.md` `doc/tech/glossary.md` `doc/tech/overview.md` `doc/tech/reuse.md` `doc/requirements/REQ-033.md` | 同步接口、表结构、文件清单、术语、复用项与验证边界 | REQ-033 |
| 2026-12-28 | 状态 | `doc/requirements/REQ-033.md` | 后端定向 14 passed、全量 611 passed、7 skipped，`node --check` 通过；生产 8000 未重启，浏览器验收未做，状态由已确认待开发改为已实现待生产重启验收 | REQ-033 |
| 2026-12-28 | 部署 | `backend/app/main.py` | 重启生产 8000，`create_all` 建出 `keyword_categories`、`keywords`，`/openapi.json` 含 9 个关键词库接口 | REQ-033 |
| 2026-12-28 | 核对 | `doc/tech/database.md` | 按生产 `SHOW CREATE TABLE` 复核两张新表字段、唯一键与索引名，去掉「待复核」标注 | REQ-033 |
| 2026-12-28 | 验收 | `doc/requirements/REQ-033.md` | 浏览器验收 13 项全部通过，验收数据已清理，状态改为已实现已验收 | REQ-033 |
| 2026-12-28 | 数据 | `keyword_categories` `keywords` | 一次性脚本导入「医美选题词库(1).xlsx」：方向 / 分类 /「·」子分类三级分类与关键词，幂等；词型与「查询条件&筛选方式」工作表未导入 | REQ-033 |
| 2026-12-28 | 验收 | `doc/requirements/REQ-033.md` | 导入后浏览器复验分页、末级与父分类筛选、关键词搜索、分类树三级路径、联想下拉；文档补「词库数据导入」段，`database.md` 第 15 节改为不参与启动初始化 | REQ-033 |
| 2026-12-28 | 修改 | `backend/app/core/config.py` `backend/app/seeds/users.py` | 初始超级管理员口令改为读环境变量 `SEED_ADMIN_PASSWORD`，代码不再写死口令；缺失且需要新建管理员时初始化报错 | REQ-002 |
| 2026-12-28 | 修改 | `backend/tests/conftest.py` `backend/tests/demo_data.py` `backend/tests/test_users.py` | 测试口令改为运行时随机生成并注入环境变量，仓库内不留口令值 | REQ-002 |
| 2026-12-28 | 修改 | `backend/.env.example` `doc/requirements/REQ-001.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/tech/decisions/ADR-001.md` | 模板新增 `SEED_ADMIN_PASSWORD`；文档不再回显口令并补该变量说明 | REQ-001 REQ-002 |
| 2026-12-28 | 修改 | `backend/app/core/config.py` `backend/app/core/security.py` | `JWT_SECRET` 去掉默认值，未配置时签发与校验登录令牌直接报错 | REQ-001 |
| 2026-12-28 | 修改 | `backend/tests/conftest.py` `backend/.env.example` | 测试 JWT 签名密钥改为运行时随机生成；模板不再提供占位密钥 | REQ-001 |
| 2026-12-28 | 运维 | 生产库 `users` 与 `backend/.env` | 更换超级管理员口令与 `JWT_SECRET`（新值只写入本机 `.env`，不入库、不回显）；重启 8000 后原登录会话失效 | REQ-001 REQ-002 |
| 2026-12-28 | 新增 | `doc/bugs/BUG-010.md` | 小红书自定义采集不可用的根因：本机 `xhs_im_console` 未运行 + 账号 cookie 已过期；TikHub 小红书工具另为上游 402 余额不足 | BUG-010 |
| 2026-12-28 | 新增 | `doc/requirements/REQ-034.md` | 登记「每 50 条重新获取 cookie」需求、已核对的实现事实与阻塞项（第三方 cookie 接口未提供） | REQ-034 |
| 2026-12-29 | 状态 | `doc/requirements/REQ-034.md` `doc/INDEX.md` | 用户改为直接调用第三方搜索接口、不再由本系统持有或轮换 cookie，REQ-034 改为已废弃并被 REQ-035 取代 | REQ-034 REQ-035 |
| 2026-12-29 | 新增 | `doc/requirements/REQ-035.md` | 登记自定义小红书工具改接第三方搜索与详情接口、测试连接新规则、网关契约、限频与错误码映射、验收标准 | REQ-035 |
| 2026-12-29 | 修改 | `backend/app/core/config.py` `backend/.env.example` | 新增环境变量 `XHS_API_KEY`（模板留空，仓库不写凭据） | REQ-035 |
| 2026-12-29 | 修改 | `backend/app/core/xhs_custom.py` | 全文改写：Bearer 鉴权、POST 搜索与详情、`search_id` 翻页、页上限 50、仅类型与点赞达标取详情、错误码映射、风控重试一次、`check_service` 改探测 `/api/xhs/home/channels` | REQ-035 |
| 2026-12-29 | 修改 | `backend/app/core/worker.py` `backend/app/routers/tools.py` `backend/app/routers/collect.py` `backend/app/seeds/tools.py` `assets/js/manage.js` | 调用签名去掉账号 ID；自定义工具配置只留 `baseUrl`、不再存密钥；批次 endpoint 文案与种子说明改为第三方网关；前端去掉账号 ID 与 API Key 输入 | REQ-035 |
| 2026-12-29 | 修改 | `backend/tests/test_xhs_custom.py` `backend/tests/test_tools.py` `backend/tests/test_worker.py` | 按新接口重写与同步自定义工具用例 | REQ-035 |
| 2026-12-29 | 验收 | `doc/requirements/REQ-035.md` `doc/bugs/BUG-010.md` | 全量 618 passed、7 skipped；真实网关 1 页搜索 20 条、1 条详情、`POST /api/v1/tools/12/test` 返回 ok；未建生产批次、未写审核数据；上游偶发 503/429 记录为未解决 | REQ-035 BUG-010 |
| 2026-12-29 | 新增 | `doc/bugs/BUG-011.md` | 新建采集「批次已创建」面板用创建时快照渲染、不刷新也不轮询，采集完成后仍显示进行中；自定义工具提示仍写本机采集服务 | BUG-011 |
| 2026-12-29 | 修改 | `assets/js/collect.js` | 进入页面静默刷新已创建批次、`running` 时每 5 秒轮询、面板补「已采集 / 上限」行并按状态区分文案、无 `batch.view` 权限或查询失败时不请求；修正自定义工具渠道提示 | BUG-011 |
| 2026-12-29 | 验收 | `doc/bugs/BUG-011.md` `doc/structure/collect.md` `doc/structure/_index.md` | `node --check` 通过；离线桩加载真实脚本 5 项通过（刷新、轮询与停止、无权限、失败不重试、面板文案）；未做带登录令牌的真实页面验收 | BUG-011 |
| 2026-12-30 | 修改 | `assets/js/collect.js` `doc/requirements/REQ-035.md` | 新增 R11 与 `collectDefaultToolId()`：小红书渠道的「采集工具」默认选中自定义工具，其他渠道仍取第一个可用工具，手动选择不被覆盖 | REQ-035 |
| 2026-12-30 | 验收 | `doc/requirements/REQ-035.md` `doc/structure/collect.md` | `node --check` 通过；离线桩加载真实脚本 5 项通过（默认自定义、其他渠道不变、回退与保留手动选择、无工具为空、下拉选中项）；未做带登录令牌的真实页面验收 | REQ-035 |
| 2026-12-30 | 新增 | `doc/requirements/REQ-036.md` | 登记工具管理「日志管理」页签需求：记录网关与 TikHub 每次接口调用返回情况、失败时记本系统日志信息与上游具体报错、只留最近 2000 条、不记凭据 | REQ-036 |
| 2026-12-30 | 新增 | `backend/app/models/tool_call_log.py` `backend/app/core/call_log.py` `backend/tests/test_call_log.py` | 新增工具接口调用日志表与写入器：独立会话、异常吞掉、只保留最近 2000 条、文本截断；新增写入、保留与查询接口用例 | REQ-036 |
| 2026-12-30 | 修改 | `backend/app/models/__init__.py` `backend/app/core/xhs_custom.py` `backend/app/core/tikhub.py` `backend/app/core/collector.py` `backend/app/routers/tools.py` | 登记新模型；三个调用点每次调用写一条日志（成功记结果摘要，失败记本系统原因 + 上游状态码/业务码/响应体片段，不记凭据与 token）；新增 `GET /tools/logs` | REQ-036 |
| 2026-12-30 | 修改 | `assets/js/manage.js` `assets/js/core.js` | 工具管理页新增「工具列表 / 日志管理」页签、仅看失败、来源筛选与刷新；页签与日志状态放进 `state.toolLogs` 并随切换账号重置 | REQ-036 |
| 2026-12-30 | 修改 | `doc/tech/database.md` `doc/tech/api.md` `doc/structure/backend.md` `doc/structure/manage.md` `doc/structure/_index.md` `doc/tech/reuse.md` | 登记 `tool_call_logs` 表、`GET /tools/logs` 接口、新文件与日志页签 | REQ-036 |
| 2026-12-30 | 验收 | `doc/requirements/REQ-036.md` | 全量 629 passed、7 skipped；`node --check` 与离线桩校验通过；生产 8000 已重启，`POST /api/v1/tools/12/test` 真实写入 1 条日志，`GET /tools/logs` 筛选与 401 正常；未建批次、未写审核数据；未做带登录令牌的浏览器页面验收 | REQ-036 |
| 2026-12-31 | 新增 | `doc/requirements/REQ-037.md` | 登记视频爆款拆解需求：爆款库与素材库共用现有拆解入口、后端自动判断图文/视频；视频走 parse-video 解析、带 Referer/UA 下载、本地 ffprobe/切点/音量分析、抽帧拼图 + 多模态视觉；异步任务 + 轮询；临时视频单一 `finally` 清理出口、启动扫描与 TTL 兜底 | REQ-037 |
| 2026-12-31 | 新增 | `backend/app/core/video_parse.py` `backend/app/core/video_temp.py` `backend/app/core/video_fetch.py` `backend/app/core/video_analyze.py` `backend/tests/test_video_breakdown.py` | 新增视频解析（串行排队 + 错误码映射）、临时目录生命周期（唯一清理出口、启动扫描、TTL、容量上限）、带 Referer/UA 的下载、本地分析与抽帧拼图；新增解析映射、排队、下载约束、抽帧预算、清理矩阵、视觉回退用例 | REQ-037 |
| 2026-12-31 | 修改 | `backend/app/core/breakdown.py` `backend/app/core/config.py` `backend/app/routers/materials.py` `backend/app/main.py` `backend/tests/test_breakdown.py` `backend/tests/conftest.py` | 视频素材自动走视频管线、多模态 content 与纯文本回退、阶段进度与失败阶段前缀、先落库再删视频；新增 parse-video 与视频设置项；任务按需返回 `stage`；启动扫描清空视频临时根目录；两个视频用例固定走纯文本拆解、测试用独立临时根目录 | REQ-037 |
| 2026-12-31 | 修改 | `assets/js/breakdown.js` `assets/js/library.js` | 拆解中显示当前阶段、列表徽标带阶段、结果页展示本地分析证据与「未做画面分析」提示 | REQ-037 |
| 2026-12-31 | 修改 | `doc/tech/api.md` `doc/tech/database.md` `doc/structure/backend.md` `doc/structure/_index.md` `doc/tech/reuse.md` `doc/requirements/REQ-037.md` | 登记 `stage` 字段、`clips` 的 `visual` / `analysis`、四个新模块与设置项、页面改动、验收结果与未验证项 | REQ-037 |
| 2026-12-31 | 修改 | `doc/requirements/REQ-037.md` | 补充 R14：图文与视频共用「模型管理」里的爆款拆解模型与系统提示词，不新增视频专用模型或提示词 | REQ-037 |
| 2026-12-31 | 修改 | `backend/app/core/video_parse.py` `backend/app/core/breakdown.py` `backend/tests/test_video_breakdown.py` `backend/tests/conftest.py` | 拆解前按内容判定图文还是视频：素材已存直链按视频，否则调 parse-video，解析出视频直链按视频、只解析出图集按图文；解析不了时已有视频记录的按解析阶段失败，否则回退文本拆解；新增 `probe()` 探测与判定用例，测试不连本机 parse-video | REQ-037 |
| 2026-12-31 | 修改 | `doc/tech/api.md` `doc/structure/backend.md` `doc/tech/reuse.md` `doc/requirements/REQ-037.md` | 登记 R15 内容类型判定、`probe()`、判定顺序与验收 A8 | REQ-037 |
| 2026-12-31 | 验收 | `doc/requirements/REQ-037.md` | 内容类型判定：定向 42 passed、全量 656 passed、7 skipped；`check-docs.ps1` 通过；真实探测 2 条链接（库内 1 条没有视频记录的抖音素材判定为视频、1 条 B 站链接判定为视频）；生产 8000 已重启，临时根目录为空；未写库、未建批次、未做浏览器页面验收 | REQ-037 |
| 2026-12-31 | 验收 | `doc/requirements/REQ-037.md` | 定向 38 passed、全量 652 passed、7 skipped；`node --check` 两个脚本与 `check-docs.ps1` 通过；1 条真实链接完成解析、下载、分析、抽帧并清空临时目录，1 次多模态调用确认模型接受图片输入；生产 8000 已重启，只读冒烟正常，服务日志无 `upsig` / `deadline`；未建批次、未写审核数据、未做浏览器页面验收 | REQ-037 |
| 2026-12-31 | 新增 | `doc/bugs/BUG-012.md` | 登记「类型只在拆解时临时判定、不落库，审核入库的 B 站、抖音视频与小红书视频在素材库和拆解页都显示图文」；核对 parse-video 对 B 站、抖音、微博可判定，小红书一律 `PARSE_FAILED` | BUG-012 |
| 2026-12-31 | 修改 | `backend/app/core/video_parse.py` `backend/app/routers/review.py` `backend/app/core/breakdown.py` | 新增 `is_video_link`；审核入库时 B 站、抖音视频页写视频记录；拆解判定为视频后补写视频记录；小红书 parse-video 判不出时改用笔记详情接口判定；`_video_job` 增加 `db` 参数 | BUG-012 |
| 2026-12-31 | 修改 | `backend/tests/test_video_breakdown.py` `backend/tests/test_review.py` `backend/tests/test_breakdown.py` | 新增入库打视频标记、判定落库、小红书笔记接口判定视频与图文的用例，适配 `_video_job` 新签名 | BUG-012 |
| 2026-12-31 | 验收 | `doc/bugs/BUG-012.md` | 全量 665 passed、7 skipped；`check-docs.ps1` 通过；生产库补记 B 站 3 条、抖音 2 条视频记录，重启 8000 后接口返回这 5 条 `isVideo=true`、`videoUrl` 为空，微博与小红书保持 `false`；未建批次、未写审核数据、未对小红书做真实 TikHub 调用 | BUG-012 |
| 2026-12-31 | 修改 | `doc/requirements/REQ-037.md` `doc/structure/backend.md` `doc/bugs/BUG-012.md` | R15 补充判定落库，新增 R16；登记 `is_video_link`；补验收结果 | BUG-012 REQ-037 |
| 2027-01-01 | 新增 | `doc/requirements/REQ-038.md` | 登记「拆解结果删除」：结果列表与结果详情提供删除入口，只删拆解结果、用时与失败任务记录，素材、模板、总结与视频记录保留 | REQ-038 |
| 2027-01-01 | 修改 | `backend/app/routers/materials.py` | 新增 `DELETE /materials/{id}/breakdown`（`delete_breakdown`）：running 任务 409、无结果 404，否则删除结果、用时与失败任务记录 | REQ-038 |
| 2027-01-01 | 修改 | `assets/js/breakdown.js` | 结果列表行与结果详情来源卡新增「删除」按钮，`bd-delete` 打开确认框，`bd-delete-confirm` 删除后从列表移除该行或返回所属页签列表 | REQ-038 |
| 2027-01-01 | 修改 | `backend/tests/test_breakdown.py` | 新增 `test_delete_breakdown`：权限、404、409、删除范围、删除后重新拆解 | REQ-038 |
| 2027-01-01 | 修改 | `doc/tech/api.md` `doc/structure/backend.md` `doc/structure/library.md` `doc/structure/_index.md` | 登记删除接口、页面入口与反向索引 | REQ-038 |
| 2027-01-01 | 验收 | `doc/requirements/REQ-038.md` | 定向 47 passed、全量 666 passed、7 skipped；`node --check` 通过；等价文档自检通过（`check-docs.ps1` 已不在仓库）；生产 8000 已重启并核对删除接口已注册、无令牌调用 401；未在生产删除任何拆解结果、未做浏览器页面验收 | REQ-038 |
| 2027-01-01 | 新增 | `doc/requirements/REQ-039.md` | 登记「拆解片段真实截取与播放」：拆解时用 ffmpeg 截取片段并保存，页面播放真实片段文件 | REQ-039 |
| 2027-01-01 | 新增 | `backend/app/core/video_clips.py` | 片段截取、持久化目录、按登记路径读取、删除与启动清理 | REQ-039 |
| 2027-01-01 | 修改 | `backend/app/core/video_analyze.py` | `_run` 改名 `run`，供片段截取复用子进程登记与超时 | REQ-039 |
| 2027-01-01 | 修改 | `backend/app/core/breakdown.py` | `_VideoJob` 增加片段目录与 `released`；抽帧后截取片段（新增 `clips` 阶段）；结果写入 `files`、`clipNote`，提交后才保留片段 | REQ-039 |
| 2027-01-01 | 修改 | `backend/app/core/config.py` | 新增 `VIDEO_CLIP_ROOT`、`VIDEO_CLIP_TIMEOUT`、`VIDEO_CLIP_MAX_COUNT` | REQ-039 |
| 2027-01-01 | 修改 | `backend/app/routers/materials.py` | 新增 `GET /materials/{id}/breakdown/clips/{key}`；`delete_breakdown` 一并删除片段目录 | REQ-039 |
| 2027-01-01 | 修改 | `backend/app/main.py` | 启动时 `sweep_orphans()` 清理没有拆解结果引用的片段目录 | REQ-039 |
| 2027-01-01 | 修改 | `assets/js/breakdown.js` | 片段卡片区分可播放与未截取；`bd-clip` 带令牌取片段文件后播放，去掉模拟时间轴 | REQ-039 |
| 2027-01-01 | 修改 | `backend/tests/test_video_breakdown.py` `backend/tests/conftest.py` | 片段截取桩与片段目录隔离；新增截取、读取、失败清理、删除联动、启动清理与上限用例 | REQ-039 |
| 2027-01-01 | 修改 | `.gitignore` | 忽略 `var/`（片段等运行产物） | REQ-039 |
| 2027-01-01 | 修改 | `doc/tech/api.md` `doc/structure/backend.md` `doc/structure/library.md` `doc/structure/_index.md` | 登记片段读取接口、截取模块、页面入口与反向索引 | REQ-039 |
| 2027-01-01 | 验收 | `doc/requirements/REQ-039.md` | 定向 53 passed、全量 672 passed、7 skipped；`node --check` 通过；合成测试视频实测截出可播放的 mp4；生产 8000 已重启并核对片段接口已注册、无令牌调用 401；未在生产重新拆解、未做浏览器页面验收 | REQ-039 |
| 2027-01-02 | 验收 | `doc/requirements/REQ-039.md` | 生产实测：素材 19 重新拆解后截出 13 个片段共约 2 MB，片段接口返回 200 `video/mp4`；浏览器硬刷新后片段真实播放（360×480、3 秒，3.00 秒正常结束，页面无「模拟时间轴」）；改动前已打开的标签页需刷新 | REQ-039 |
