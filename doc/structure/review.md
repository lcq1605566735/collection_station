# GLINT 拾光采集台 模块文件清单

模块：采集审核与条件预设（review）
最后核对时间：2026-12-28

REQ-032：`presetModal()` 在关键词下方插入 `matchRulesHtml('preset')` 并用 `matchRulesSet('preset', filter.rules)` 回填；`presetSave()` 先 `matchRulesCheck()` 再带 `payload.rules`；`presetCardHtml()` 在有规则时追加「匹配规则 N 条」chip；`presetRunModal()` 只读展示规则条数与名称。规则区块与校验复用 `assets/js/rules.js`。

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/review.js` | 条件预设与采集审核走真实接口；只显示待审批入库项；行内、工具栏批量与抽屉三处「删除」共用确认框硬删除、打开即把焦点移到确认按钮；封面完整查看、标题/原文复用 core 独立开窗、保留人审草稿及统计；行/详情/常驻批量区域入库入口、未入库即可入库及提交锁、失败保留选择、成功刷新审核与素材；无「通过」与「丢弃」入口，抽屉只留标签与备注，结果条常驻更新数与跳过原因；条件预设卡片紧凑展示「每次采集 N 条」（标题、说明、条件行悬停显示全文），新建/编辑弹窗必填每次采集条数（1–200，新建缺省 20），执行弹窗预填预设条数并可临时修改；REQ-026 起与素材库同渠道同链接的去重由服务端完成，前端无改动 | `presetsView()` `loadPresets()` `presetCardHtml()` `presetLimitOf()` `PRESET_LIMIT_DEFAULT` `PRESET_LIMIT_MAX` `presetModal()` `presetSave()` `presetRunModal()` `presetRun()` `reviewView()` `loadReview()` `fetchReviewItems()` `revPatch()` `revReplace()` `revCover()` `revRowHtml()` `revOpenDrawer()` `revDrawerHtml()` `revToolbarHtml()` `revIngestButton()` `revIngestable()` `revDeletable()` `revDeleteModal()` `revIngestModal()` `revOverrideModal()` `revNoticeHtml()` `revPatchNotice()` `revSetNotice()` `revSkipLines()` `revFocusConfirm()`；`H['rev-ingest']` `H['rev-human-save']` `H['rev-delete-open']` `H['rev-delete-submit']` `H['rev-notice-clear']` | 条件预设、每次采集条数、待审批入库、直接删除、AI、直接入库、提交锁、结果条、图片、独立开窗、素材库去重 | REQ-013、REQ-016、REQ-018、REQ-019、REQ-023、REQ-024、REQ-025、REQ-026、BUG-008 |

## REQ-023 与 BUG-008 当前入口与验证

- 行内只有「详情」「丢弃」与入库入口；工具栏只有「批量丢弃」「入素材库」「取消选择」；抽屉「复筛结论」只有「待审核」「丢弃」，历史上已人工通过但未入库的项显示禁用且选中的「通过（已标记）」，保存不降级。
- `revIngestable()` 改为凡 `finalStatus !== 'library'` 都可入库；`revIngestButton()` 只在已入库、提交中时禁用。入库弹窗提示「确认入库即记为人工通过（写审核人与时间），沿用已保存的标签与备注」，并提示已入库项不提交、已人工丢弃项改记为人工通过。
- `revBatchModal()` 只提交丢弃：无可丢弃项时不弹窗，改在顶部结果条写「所选 N 条均已入库，不能再丢弃」；弹窗预列将被跳过的已入库条数，打开后 `revFocusConfirm()` 把焦点移到确认按钮；`H['rev-batch-submit']` 提交期间禁用按钮并显示「提交中…」，失败保留弹窗与输入。
- `revSetNotice()/revSkipLines()` 把入库与批量丢弃的更新条数、跳过条数与原因常驻在 `#rev-notice`，点「知道了」清空。
- 后端 `backend/app/routers/review.py` 的 `ingest()` 不再校验人审状态，确认入库即 `_apply_human(item, "ok", …)` 并置 `final_status="library"`；`COUNT_KEYS` 与 `list_items()` 补 `human_drop`、`dropped` 计数。
- 2026-12-22：定向 `tests/test_review.py` 39 passed，全量 509 passed、7 skipped、210.18s；隔离实例 8139（独立 SQLite）浏览器验收通过，无 JS 报错。键盘激活确认按钮未用 CDP 验证，生产未写入、未复测，详见 `doc/requirements/REQ-023.md` 与 `doc/bugs/BUG-008.md`。
- 上列行内与工具栏「丢弃」、抽屉「复筛结论」下拉、`revBatchModal()`、`H['rev-batch-submit']` 与 `human_drop`/`dropped` 计数已由 REQ-024 取代，当前实现见下节。

## REQ-024 当前入口与验证

- 列表范围：只显示待审批入库项，即 `finalStatus !== 'library'` 且人审状态不是 `ok`、不是 `drop`；人工已通过、人工已丢弃、已入库的项都不显示，AI 未通过与超时的项仍显示。`REV_TABS` 收敛为 4 项，提示条写明「删除后不可恢复」。
- 行内只有「详情」「删除」与入库入口；工具栏只有「批量删除」「入素材库」「取消选择」；抽屉去掉「复筛结论」下拉，只留标签与备注，保存固定提交 `status: 'pending'`。
- `revDeletable()` 判 `finalStatus !== 'library'`；`revDeleteModal(ids)` 三处共用：无可删项时不弹窗、改写结果条，预列前 8 条，提示删除后不可恢复、已入库素材不受影响、批次「已采」条数不变、同一链接之后可再次采集，打开后 `revFocusConfirm('rev-delete-submit')` 把焦点移到确认按钮。
- `H['rev-delete-open']` 行内取 `el.dataset.id`、工具栏与抽屉取 `state.review.selected`；`H['rev-delete-submit']` 调 `POST /review/items/delete`，提交期间禁用按钮并显示「提交中…」，失败保留弹窗与选择，成功后关闭弹窗、关闭被删项抽屉、清理选择并刷新列表与计数，结果条常驻「已删除 N 条」与跳过原因。
- 后端 `backend/app/routers/review.py`：新增 `DeleteIn` 与 `delete_items()`（权限 `library.write`，硬删除，已入库或已有素材指向的项跳过并写原因，不改 `collect_batches.collected`）；新增 `_awaiting_approval()`，`list_items()` 只返回待审批入库项，`STATUS_VALUES` 与 `COUNT_KEYS` 收敛为 `all`、`ai_pass`、`ai_fail`、`ai_timeout`。
- 2026-12-22：定向 `tests/test_review.py` 43 passed，全量 513 passed、7 skipped、222.20s；隔离实例 8139（独立 SQLite）浏览器验收通过，行内、批量、抽屉三处删除各发 1 次请求、取消不发请求、已入库 id 跳过且素材保留、批次 `collected` 仍为 24，无 JS 报错。键盘激活确认按钮未用 CDP 验证，生产未写入、未复测，详见 `doc/requirements/REQ-024.md`。

## REQ-025 当前入口与验证

- 卡片：`presetCardHtml()` 在渠道 chip 后追加灰色「每次采集 N 条」，N 取 `presetLimitOf(filter)`（非整数或越界回落 `PRESET_LIMIT_DEFAULT = 20`）；标题、说明与条件行都带 `title` 悬停全文。`assets/styles.css` 的 `.preset-grid` 改为 `repeat(auto-fill, minmax(210px, 1fr))`、gap 10px，`.preset-card` 内边距 `12px 12px 10px`、gap 4px，`.pc-icon` 24px（svg 12px），`.pc-t` 12.5px 两行 clamp，`.pc-s` 11px 单行 clamp，`.pc-foot` 上内边距 8px，`.pc-actions` 距右上 8px；`.preset-card.add` `min-height: 120px`，plus 图标固定 20×20px；只保留 `max-width: 760px` 单列。
- 弹窗：`presetModal()` 新增必填 `#pm-limit`（number，min 1，max 200，step 1），新建缺省 20、编辑回填 `presetLimitOf(filter)`，提示「1–200，每个渠道一个批次；执行预设时默认带出，可临时修改」；`presetSave()` 提交前校验空值、非整数与越界，提示「每次采集条数需为 1–200 的整数」，不通过不发请求，通过后带 `payload.limit`。
- 执行：`presetRunModal()` 标签「每次采集条数（每个渠道）」，值取 `presetLimitOf(filter)`，提示「1–200，来自预设，可临时修改」；`presetRun()` 校验 1–`PRESET_LIMIT_MAX` 后把条数作为 `limit` 查询参数提交。
- 后端 `backend/app/routers/presets.py`：`FILTER_KEYS` 增至 8 键并新增 `PresetIn.limit`；`_limit_out()` 出参与入参共用 1–200 校验（400「每次采集条数必须为 1–200 的整数」），`_stored_limit()` 把缺失或越界值回落 `DEFAULT_LIMIT = 20`，`_create_filters()` 新建落条数，`update_preset()` 在 `filter` 整体替换时保留未传的已存条数，`run_preset()` 的 `limit` 改为可选且不写入批次 `filters`。
- 2026-12-22：定向 `tests/test_presets.py` 13 passed，全量 516 passed、7 skipped、236.57s；隔离实例 8139 浏览器验收通过（新建 120、编辑 60、0/201/1.5/空被前端拦截且不发请求、历史预设回填 20、执行预填与批次 `total`、卡片 221×207px），无整页横向溢出；未写生产数据、未调用真实 TikHub/AI，生产 8000 已于 2026-12-22 重启加载后端（`/openapi.json` 核对 `PresetIn` 含 `limit`、`run` 的 `limit` 可选），只实测 1440 与 2560 视口，详见 `doc/requirements/REQ-025.md`。

## 采集审核列表列精简（2026-12-22）

- `revRowHtml()` 与 `revResultsHtml()` 表头：删除「人工复筛」「状态」两列，并把「渠道」「AI 初筛」前移到「内容」之前，表头与行同步为 5 列（勾选、渠道、AI 初筛、内容、操作），同时去掉行内不再使用的 `hu`、`huDef`、`finDef`；列顺序已于 2026-12-22 按用户要求再调整为 勾选、渠道、内容、AI 初筛、操作（见下节）。
- 不变：详情抽屉仍显示人工复筛与状态徽标，状态筛选、分页、行内操作（详情、删除、入库）与接口字段都不动。

## 采集审核列表列顺序调整（2026-12-22）

- 用户要求「内容」列排在「AI 初筛」之前：`revResultsHtml()` 表头与 `revRowHtml()` 行单元格的顺序同为 勾选、渠道、内容、AI 初筛、操作；内容单元格（`revCover()` 封面、标题原文链接、作者与发布时间、互动指标、正文摘要）在 AI 初筛单元格（`revBadge()`、匹配分数、理由、建议标签、模型与提示词版本）之前。
- 同日用户澄清：不是要把「AI 初筛」移到「内容」之前，列顺序保持不变；并指出宽屏（2560）下「内容」与「AI 初筛」之间空白过大，要求不改页面布局、只收紧间距。实现：四列表头指定像素宽度——渠道 `width:140px`、内容 `width:520px`、AI 初筛 `padding-right:24px;width:700px`、操作 `width:170px`；表格仍是 `width:100%` 的自动布局，余量按指定宽度分摊，「AI 初筛」因此整体左移靠向内容、「操作」仍贴右边缘；渠道格「类型 · 批次 #N」的 `t-meta` 加 `white-space:nowrap`，避免窄屏被压缩时折行；AI 初筛表头与单元格保留 `padding-right: 24px`。
- 不改页面布局、列数、列顺序、行内内容、交互与接口；详情抽屉、状态筛选、分页、入库与删除入口都不动；`assets/styles.css` 没有按列序号（`nth-child`）的样式依赖，未改样式。
- 取舍：只给「AI 初筛」列表头设百分比宽度、给内容列 `.t-main` 设 `max-width`、改 `table-layout: fixed` 都无效；只指定部分列会让渠道列被撑宽或挤窄（1440 下批次行折成多行），所以四列都指定宽度。
- 验证：`node --check assets/js/review.js` 通过；一次残留检索确认表头顺序与行单元格顺序一致（勾选 → 渠道 → 内容 → AI 初筛 → 操作，行内仍是 5 个 `<td>`）、表头宽度与 `white-space:nowrap` 已生效。间距效果用静态复刻页（项目 `assets/styles.css` + 仿真实数据 5 行）配合无头 Edge 在 2560×900 与 1440×900 截图定性核对：2560 下内容与 AI 初筛间距明显变小、按钮仍贴右边缘，1440 下无横向溢出、渠道列不折行；复刻页不等同真实页面，未做带登录令牌的浏览器验收，前端静态资源无版本号需强刷。

## REQ-026 列表与素材库去重（2026-12-22）

- 采集端不变：`backend/app/core/worker.py` 的 `_insert_item()` 写入前比对 `review_items` 的 `platform + url_hash` 与 `materials` 同 `platform` 同 `url`，命中即丢弃并计入诊断 `deduplicated`，不触发 AI 初筛。
- 审核列表：新增 `backend/app/routers/review.py` 的 `_not_in_materials()`，`list_items()` 在查询里追加「素材库不存在同渠道同链接」的 `NOT EXISTS` 过滤，`items`、`total`、`counts`、`modelDistribution` 与分页都基于去重后的集合；其他渠道的同链接素材、`materials.url` 为空的素材不隐藏任何项。
- 口径：同渠道 + 同链接，沿用原判定，不做标题或正文相似度，不做 URL 规范化；重复内容直接丢弃、不写入审核项，列表只隐藏不删数据，按 id 取详情不受影响。
- 存量：2026-12-22 生产只读核对 `review_items` 75 条、待审批入库项 18 条、`materials` 6 条，待审批项中与素材库同渠道同链接 0 条，无需清理，未做任何删除。
- 验证：定向 `-k "review_list or duplicat or other_channel"` 9 passed；全量 522 passed、7 skipped、1 既有 warning、231.10s；生产 MySQL 直接执行过滤语句待审批 18 → 18；生产 8000 按用户确认重启（监听进程 25284，`/openapi.json` 200）。未做浏览器验收（前端无改动），未写生产数据、未调用真实 TikHub/AI，详见 `doc/requirements/REQ-026.md`。
- 核对：`review.js` 语法通过，表头 5 个 `<th>`、行 5 个 `<td>`，表头与行的列顺序一致（当时为 渠道 → AI 初筛 → 内容 → 操作，现已改为 渠道 → 内容 → AI 初筛，见上节），行内无 `hu`/`huDef`/`finDef` 残留引用；前端静态资源无版本号，浏览器需强刷。未做带令牌的生产页面实操核对。

## REQ-019 当前入口与验证

- 审核列表标题、详情标题与打开原文默认同步安全独立开窗，轻提示/手动新页不重建底层人审表单；封面仍只进入完整图片层，不自动打开网站。
- 2026-12-16：本地合成 API 验证点击/Enter 单次开窗，原文操作保留未保存结论、标签、备注原节点、复选及非零滚动；图片适应/缩放、Esc 恢复图片触发焦点和最后释放滚动锁通过；审核两视图在 320/375/768/1440px 无整页横向溢出。
- 当时口径为未保存人工通过仍禁用入库、已保存人工通过不受 AI fail 阻止（入库前置条件已由 REQ-023 取代）。合成回归覆盖权限、混选过滤、重复触发仅一次 POST、失败保留选择并解锁、重试刷新审核/素材及封面/备注保留。本轮未执行生产审核或真实数据库写入，不改变原提交锁与入库语义。
- REQ-019 当轮 review.js 和后端均未改（之后由 REQ-023 修改）；总体 23 组离线、74 项隔离浏览器检查及后续真实站点验收边界见 REQ-019。

## REQ-018 历史入口与验证

以下原文 iframe 交互已由 REQ-019 取代，图片与入库提交锁继续保留；入库入口的人审前置条件已由 REQ-023 取代。旧真实入库和生产只读证据仅属 REQ-018 历史。

- `revCover` 复用 core 的 `coverImage`：审核行/详情只显示已采集封面，contain，不生成渐变替代图。封面进入图片层，标题与打开原文进入独立页内原文层，底层人工结论/标签/备注及滚动位置不被重建。
- `revIngestButton` 在行和详情共用；仅 library.write 可见，未保存人工通过禁用并说明，已入库显示禁用状态，AI 不通过不影响已保存人工通过项。`revToolbarHtml` 常驻，未选择或无合格项时禁用入库并说明。
- `revIngestModal/revIngestable` 仍仅收集未入库且 human.status=ok 的项；`H['rev-ingest']` 同步 ingesting 锁、按钮忙碌和权限守卫避免重复请求，失败解锁并保留选择/确认 ID；成功刷新审核与素材，失效详情/概览/元数据缓存，仅清除已提交选择。不改变后端整体校验、幂等或人审规则。
- 2026-12-16：隔离浏览器权限/状态矩阵、混选过滤、重复触发仅 1 次 POST、失败保留选择与重试、保存人审后解锁、合成成功刷新及封面/备注/标签保留通过；草稿/选择/非零滚动保留、分层关闭、四档布局通过。没有向生产审核项写入，不把合成 API 当数据库端到端证明，104 项检查证据见 REQ-018。
- 主流程另在 8139 独立 SQLite 真实后端执行：18001 待审入口可见但禁用，18002 合成 AI fail/人审 ok 入口可用；18001 未保存的 ok/标签/备注经原文→图片→两次 Esc 返回后保留，仍须保存复筛才解锁。确认入库后真实 POST 落库、行变已入库并关闭详情；素材来源/封面/标签/备注/互动数保留，串行重复提交跳过且总数仍 1，不是生产 MySQL 并发证明。
- 8000 生产只读联调实际观察 20 条审核行入库按钮可见，待审项 disabled 且解释「须先保存人工通过」，未点击通过或入库。首三张真实封面 786×1046、1080×1920、1920×1080 均 contain，首图在 1440×1000 视口适应约 73.8%。
- 真实抖音标题打开页内抽屉后标签数仍 1，已有封面/摘要可读，但 iframe 网站区域没有可读正文，不能唯一归因为 CSP 或登录；常驻说明与手动退路可见，不自动开页、不绕过限制。第三方完整网站嵌入不可保证，已有内容不是完整图集/全文。主流程证据及收尾见 REQ-018，本次仅回写 doc。

## REQ-016 历史入口与验证

以下为历史交付事实，封面原文链接与独立弹窗已由 REQ-018 取代，入库入口和提交锁也已更新。

- `revRowHtml/revDrawerHtml` 复用 core 的 `sourceLink/engagementHtml`；行封面和标题为原文链接，详情增加复用 `revCover` 的封面入口。行/详情分别有 2/3 个原文入口，详情按钮和非链接内容仍打开审核详情。
- 行作者/发布时间与互动统计分开排版，点赞/评论/转发独立标注；原审核、预设、AI 与入库逻辑不变。全局 core 委托放行 checkbox/label 默认行为并隔离原文链接，不再由行详情的 preventDefault 吞掉复选切换。
- 2026-12-16：Node 验证两视图链接、三项统计、复选 change 处理和审核按钮/详情分派通过；主代理在真实浏览器点击审核封面、在详情原文按 Enter 均到达抖音，未误开详情。复选框真实勾选后取消，选中数量恢复 0；没有改人工审核或 AI 状态。主代理补 `#rev-tabs .segmented` 的 `max-width:100%` 与 `flex-wrap:wrap`，修复 375px 视口被撑至 684px 的问题；修复后 320/375/768/1440px 审核列表和详情无整页横向溢出。审核写入动作未在本轮浏览器逐项重测，详见 REQ-016。
