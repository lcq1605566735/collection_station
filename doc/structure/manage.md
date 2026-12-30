# GLINT 拾光采集台 模块文件清单

REQ-035：`assets/js/manage.js` 的 toolConfigDrawer、tool-save 对 xhs_custom 只保留网关地址输入，去掉账号 ID 与 API Key 输入，卡片文案改为第三方网关；测试连接提示仍以服务端探测结果为准。

REQ-036：`assets/js/manage.js` 工具管理页新增「工具列表 / 日志管理」页签（`TOOL_TABS`、`H['tool-tab']`），日志页签调 `GET /tools/logs`（`loadToolLogs()`、`toolLogsReload()`），列表按时间倒序展示来源、动作、接口、请求摘要、结果、HTTP 状态、上游 code、日志信息、上游报错与耗时（`toolLogRowHtml()`、`toolLogsHtml()`），支持仅看失败、来源筛选与刷新（`CHANGE_HANDLERS['tool-log-failed']`、`CHANGE_HANDLERS['tool-log-source']`、`H['tool-log-refresh']`）；页签与日志状态放在 `assets/js/core.js` 的 `state.toolLogs`，切换账号时随 `resetCaches()` 重置。

模块：批次、工具、用户（manage）
最后核对时间：2026-12-30

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/manage.js` | 工具管理（绑定渠道与采集内容类型、只读接口地址、测试连接按服务端探测结果提示、工具列表与日志管理两个页签）、用户与权限，数据读接口；采集批次页（列表、状态筛选、分页、汇总、详情抽屉、暂停与继续、失败批次二次确认删除、跳转审核） | `loadTools()` `loadToolLogs()` `toolLogsReload()` `toolLogRowHtml()` `toolLogsHtml()` `mergeTool()` `toolsChannelCatalog()` `toolChannelOptions()` `toolTypeOptions()` `toolEndpoint()` `syncToolBinding()` `toolsView()` `toolConfigDrawer()` `newToolModal()` `loadUsers()` `mergeUser()` `usersView()` `userModal()` `batchesView()` `loadBatches()` `batchReload()` `batchMerge()` `batchDuration()` `batchNoticeHtml()` `batchOpenDrawer()` `batchDrawerHtml()` `batchSchedulePoll()` `H['tool-tab']` `H['tool-log-refresh']` `H['batch-delete']` `H['confirm-delete-batch']` | 工具、渠道绑定、内容类型、调用日志、用户、权限矩阵、采集批次、批次详情、暂停与继续、失败批次删除 | REQ-001 REQ-002 REQ-008 REQ-012 REQ-013 REQ-021 REQ-036 |

## REQ-021 失败批次删除补充

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/manage.js` | 失败批次行显示「删除」按钮（`canRun` 且 `status === 'failed'`），点击弹二次确认弹窗，确认后调 `DELETE /collect/batches/{id}` 并重载列表 | `batchRowHtml()` `H['batch-delete']` `H['confirm-delete-batch']` | 失败批次 删除 二次确认 连带删除 | REQ-021 |

- 确认弹窗复用 `modalShell()` / `openModal()` / `closeModal()` 与现有 `trash` 图标，文案写明「批次 #ID 的采集任务与全部审核项会一并删除，且不可恢复；素材库中已入库的素材保留」；取消不产生任何请求。
- 删除成功后 `closeModal()` → 当前页仅剩一条且 `page > 1` 时页码回退 1 → `batchReload()` → `toast('批次已删除')`；其他状态（running/paused/done/partial_done）行不显示删除按钮。
- 2026-12-16 隔离浏览器验证（系统 Temp 独立 SQLite + 本地假上游，未调用真实 TikHub/AI、未写生产数据）：失败行显示「详情 / 删除」，运行中行显示「详情 / 暂停」，已完成行仅「详情」；取消后批次与计数不变，确认后批次行消失、计数由 2 变 1、提示「批次已删除」；接口侧 `DELETE` 返回 200，`GET /collect/batches/{id}` 返回 404，隔离库内该批次 1 条任务与 3 条审核项清零、已入库素材保留。生产未验证项见 `doc/requirements/REQ-021.md`。

## BUG-007 批次展示补充

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/manage.js` | 列表/详情展示已采与上限、7 类停止原因、总计与关键词级计数，区分上游耗尽和达到上限；子任务 total 明确为累计处理条目次数；旧诊断兼容 null | `BATCH_STOP_REASON` `BATCH_JOB_STATUS` `batchCountsText()` `batchDiagnosticsHtml()` `batchRowHtml()` `batchDrawerHtml()` `batchesView()` | 停止原因 诊断 历史兼容 累计处理 采集上限 | BUG-007 |

- 使用现有 `sec-hint`、`t-meta`、`rev-block` 等样式，不改 core.js、review.js、library.js 或 styles.css；新动态文本均经现有 esc 转义。
- 历史完成记录 diagnostics 为 null 时显示「历史记录未保存停止原因」；运行中/暂停未保存诊断分别提示未保存采集诊断/停止原因，不把旧记录标成耗尽或达标。
- 批次上限不保证上游返回足量唯一结果；列表与详情均强调已采/上限。子任务不再展示 collected/total 的伪目标比例；显示「累计处理条目 N 次（非目标数）」。
- 诊断 `completeHistory=false` 的关键词详情提示统计只包含启用诊断后部分；暂停后继续不重置页预算。空关键词原因显示「未执行或执行中」。
- 2026-12-16：manage.js 语法及 18 项离线断言通过，ego 合成夹具仅作合成验证。主代理完成诊断列迁移和端口 8000 服务重启后，实测生产 `#/batches` 列表与批次 4 详情正常：已采 104/上限 500、历史记录未保存停止原因、累计处理条目 139 次（非目标数）、AI 104 条（1 通过、99 不通过、4 超时）。未重跑批次 4；新任务诊断写入及分页继续仅由隔离自动测试验证，详见 BUG-007。
