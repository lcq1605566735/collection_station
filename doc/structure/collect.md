# GLINT 拾光采集台 模块文件清单

REQ-014：`assets/js/collect.js` 的 collectView、collectPayload 仅为 xhs_custom 增加互动下限 filters。

REQ-035：自定义小红书工具的互动下限 filters 不变（点赞、评论、转发）；搜索层只有点赞数，评论与转发阈值由后端在详情返回后判定，前端无需改动。

REQ-035 R11：`collectDefaultToolId()` 让「采集工具」下拉在切换渠道与工具回退时默认选中自定义小红书工具（`kind=xhs_custom`），其他渠道仍取第一个可用工具，用户手动选过的工具不被覆盖。

BUG-011：`loadCollect()` 进入页面时用 `GET /collect/batches/{id}` 静默刷新 `state.collect.created`，`running` 时由 `collectSchedulePoll()` 每 5 秒轮询并重绘；面板补「已采集 / 上限」行并按状态区分提示文案；无 `batch.view` 权限或查询失败时不发请求、不轮询。

模块：新建采集（collect）
最后核对时间：2026-12-29

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/rules.js` | 匹配规则区块（新建采集与条件预设共用）：规则列表、词条 chips、增删规则与词条、前端上限校验、提交前规范化 | `MATCH_RULE_LIMITS` `matchRulesSet()` `matchRulesGet()` `matchRulesCheck()` `matchRulesPayload()` `matchRulesHtml()` `matchRulesRefresh()` `H['rules-add']` `H['rules-del']` `H['rules-term-add']` `H['rules-term-del']` `INPUT_HANDLERS['rules-name']` | 匹配规则、词条、核心词、同义变体 | REQ-032 |
| `assets/js/collect.js` | 新建采集向导：渠道卡片、工具选择、只读采集内容类型、6 项统一查询条件（渠道接口不支持的置灰禁用）、匹配规则区块、发起批次；提交成功后跳转到采集批次页并写入页面提示（无 `batch.view` 权限时保留原提示不跳转）；渠道目录与工具列表读接口 | `collectState()` `loadCollectSchema()` `loadCollect()` `collectChannelTools()` `collectCondDefault()` `collectApplyDefaults()` `collectPayload()` `collectCondRow()` `collectView()` `H['collect-submit']` | 向导、渠道、工具、查询条件、匹配规则、批次、后台采集、跳转采集批次 | REQ-008、REQ-013、REQ-021、REQ-032 |

向导复用 `assets/js/core.js` 的路由与缓存（`state.collect`、`state.collectSchema`、`ROUTE_LOADERS.collect`），渠道目录接口 `GET /collect/schema` 与工具管理页共用（`assets/js/manage.js` 的 `toolsChannelCatalog()`）。

REQ-017：`collectState()` 初始 `limit=100`，`H['collect-reset']` 重置为 100；`collectView()` 标签为「每次采集条数」，输入框右侧复用 `.hint` 展示「上限建议不超过200条」，保留渠道接口提示，未新增 CSS 文件或通用能力。`INPUT_HANDLERS['collect-limit']` 与 `collectPayload()` 不截断 201/500；后端 `BatchIn.limit` 缺省同为 100，预设默认 20/上限 200 不变。12 项 Node 离线断言与 375/768/1440px 合成浏览器验证通过，证据及生产未测边界见 `doc/requirements/REQ-017.md`。

REQ-021：`H['collect-submit']` 在 `API.post('/collect/batches')` 成功后把 `state.batches.status` 置 `all`、`state.batches.page` 置 1、写入 `state.batches.notice = { title: '批次「名称」已创建，正在后台采集', lines: [] }`，随后在 `can('batch.view')` 时跳转 `#/batches`（已在该路由则 `loadRoute('batches')`）；创建失败或无权限时不跳转，保留原提示与重绘。跳转范式与 `assets/js/review.js` 的 `presetRun` 一致，`hashchange` 只在离开 batches 路由时清空提示。2026-12-16 隔离浏览器验证（系统 Temp 独立 SQLite + 本地假上游，未调用真实 TikHub/AI、未写生产数据）：点击「开始采集」后路由为 `#/batches`，页面顶部提示与新批次行同时出现；注入创建失败（合成 500）时仍停留 `#/collect` 且未产生批次。该行为由 BUG-005 在原型期实现，REQ-013 落地真实向导后回退，本次重新修复。
