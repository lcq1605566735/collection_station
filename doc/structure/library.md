# GLINT 拾光采集台 模块文件清单

REQ-039：`assets/js/breakdown.js` 的片段卡片区分「原视频片段」与「片段未截取」，`bd-clip` 带登录令牌取 `GET /materials/{id}/breakdown/clips/{key}` 的文件后播放，没有文件时只说明原因，不再播放模拟时间轴；片段由 `backend/app/core/video_clips.py` 在拆解时截取；回归 `backend/tests/test_video_breakdown.py`。

REQ-038：`assets/js/breakdown.js` 的结果列表行与结果详情来源卡新增「删除」按钮（需 `library.write`），`bd-delete` 打开确认框、`bd-delete-confirm` 调 `DELETE /materials/{id}/breakdown`，成功后列表移除该行并把总数减一，详情则回到所属页签列表并保持原页码；`backend/app/routers/materials.py` 新增 `delete_breakdown`；回归 `backend/tests/test_breakdown.py`。

REQ-031 五期：models/material.py 的 BreakdownTiming 与拆解结果一对一保存起止时间；routers/materials.py 的 _timing_out 返回 UTC 时间及秒数；bdTiming、bdElapsed 在列表和详情展示本地时间及用时。

REQ-031 四期：拆解为后台任务（material_breakdown_tasks，running/failed），任务页签读 decomposition=running，bdPoll 每 3 秒刷新，完成后进 results，详情页返回原列表页码。core/breakdown.py 的 start_task/run_task 登记与执行，main.py 启动时 recover_tasks 标记中断，routers/materials.py 的 delete_template 只删除模板，模板卡片有删除确认（tpl-delete-confirm）。

REQ-031 三期：`assets/js/breakdown.js` 由 `index.html` 加载，bdRoute 和 breakdownView 处理 tasks、results、templates 三页签及详情，bdRange 定位前三秒和每五秒片段；core.js 统一归入 breakdown 导航，library.js 按状态跳转。

REQ-031 详情更新：showMaterial 调用 drawerHtml 渲染 material-dialog 居中弹窗并加载首屏评论；detailMedia 组合视频、封面回退、正文多图。旧右侧抽屉和点击才加载主评论区的交互由此替代。

REQ-031 覆盖旧列表图片缩放：`assets/js/library.js` 两库列表点封面进详情，详情内仍可查看原图；viralModal/importViral 按行批量导入，去重、逐条提交、失败项保留重试，materialImages 渲染正文图，breakdownView 展示拆解原型。`assets/styles.css` 包含 mat-tools、material-images、breakdown-layout。

模块：素材库（library）
最后核对时间：2027-01-01

REQ-030：`assets/js/library.js` 的 drawerHtml、loadComments、commentHtml 与 `assets/js/core.js` 的 engagementHtml、`assets/styles.css` 的 .comment-toggle 共同实现详情评论区。`backend/app/models/material.py` 定义 MaterialComment，`backend/app/routers/materials.py` 中 list_material_comments 分层查询，`backend/tests/test_materials.py` 覆盖读取。

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/library.js` | 素材筛选、网格/表格、分页、详情（含审核入库来源）、新增，数据读接口；coverUrl 完整封面点击打开图片查看器，标题/原文通过 core 默认安全独立开窗；渠道/类型/收藏移到封面外，表格与详情保留三项统计及独立复制；REQ-019 未修改本 JS 文件；REQ-027 起网格卡片只保留渠道/类型/收藏、标签与标题，每页 24 条 | `libraryView()` `fetchMaterials()` `loadLibrary()` `reloadLibrary()` `updateMaterialResults()` `gridHtml()` `tableHtml()` `pagerHtml()` `drawerHtml()` `openMaterial()` `newMaterialModal()` `platformChip()` `coverBg()` `batchOptions()`；复用 core 的 `coverImage()` `sourceLink()` | 素材库、完整图片、缩放、独立开窗、审核入库来源、点赞评论转发 | REQ-001、REQ-013、REQ-016、REQ-018、REQ-019、REQ-027 |

## REQ-027 当前入口与验证

- 卡片精简：`gridHtml()` 只保留 渠道徽标 + 类型 + 收藏按钮、标签（最多 3 个）、标题原文链接；作者与采集日期、互动指标、批次名与「详情」按钮已删除，整张卡片仍带 `data-act="open-material"`（点击整卡打开详情，键盘用户改用表格视图的「查看」按钮）。
- 每页 24 条：`state.materials.size`（`assets/js/core.js` 初始化与重置两处）9 → 24，网格与表格共用；后端 `backend/app/routers/materials.py` 的 `DEFAULT_SIZE = 9` 与接口未改。
- 样式（`assets/styles.css`）：`.mat-grid` 默认 4 列、≥1900px 5 列、≥2300px 6 列、≤1360px 3 列、≤760px 单列；`.mat-cover` 12:5，`.mat-cover .media-card img` 用 `object-fit: cover` 裁切铺满；`.mat-body`、`.mat-title`、`.mat-tags .tag`、`.mat-star`、`.mat-cover-meta` 收紧；`.mat-author`、`.mat-foot` 样式已移除。
- 表格紧凑只在 `#mat-results` 内覆盖：表头 8px 12px、单元格 7px 12px / 12px、缩略图 48×42、互动块去边距与内边距和分隔线、`.num` 不换行、≤1560px 标题单行上限 250px；全局 `.tbl`、`.media-thumb`、`.engagement` 规则与其它页面不动。
- 2026-12-22：`node --check` 两个 JS 通过；静态复刻页（引用项目样式）在 2560 / 1700 / 1600 / 1560 / 1520 / 1440 / 1280 / 800 量测——2560 六列卡片 365×256，1440 四列 273×218，1280 与 800 三列，表格行高统一 57px、缩略图 48×42，1440 及以上表格无横向滚动，整页无横向溢出。未做带令牌的真实页面验收，`size=24` 未在真实服务上验证，详见 REQ-027。

## REQ-019 当前入口与验证

- 网格标题、表格标题、详情标题/打开原文直接复用 core 默认 popup；仅图片进入 readingLayers。链接保留原生新页属性、修饰键与手动退路，不创建 iframe、不改变父页路由或详情 DOM。
- 2026-12-16：本地合成 API 浏览器实际点击三视图入口及详情 Enter，单次开窗、不误开详情、四档无整页横向溢出通过；默认本地目标页实测 opener=null、referrer 为空。三视图图片按钮与统计结构保留，收藏/复制业务未修改；本轮没有逐项重测收藏写入。
- 本轮仅修改 core.js 与必要样式，未修改 library.js、后端或生产数据；23 组离线与 74 项浏览器检查的总体证据及真实站点验收边界见 REQ-019。
- 2026-12-16 主流程真实站点验收（ego 空间 36，生产 8000 只读浏览）：素材库默认入口同步开窗、`window.opener === null`、iframe 数 0、父页详情与草稿保留、完整图片缩放与 Esc 分层关闭均通过；ego 忽略 `window.open` 尺寸/位置参数并全屏打开，属第三方限制。

## REQ-018 历史入口与验证

以下页内原文交互已由 REQ-019 取代，完整图片及来源展示继续保留；历史验证不代表本轮重复执行。

- 三视图统一使用安全 coverUrl 图片，contain 完整显示，无图/坏图明确反馈，不再用 coverBg 构造假封面；保留已有函数定义但本三视图不调用。图片只打开独立查看器，网格/表格标题与详情标题/打开原文只开页内阅读。
- 图片不覆盖收藏/渠道/类型标记，卡片标记置于图片区之外；收藏、复制、详情按钮继续独立处理。原文预览传入已有标题、内容摘要和封面，不发起额外详情采集，不是完整图集/全文；第三方完整网站嵌入不可保证。
- 2026-12-16：实际前端文件配合隔离合成 API 验证三视图安全输出、图片及标题事件隔离、Enter 原文入口、收藏隔离、手动新标签 opener/referrer，以及 320/375/768/1440px 无整页横向溢出。此为 104 项前端检查的一部分，不等同数据库写入。
- 主流程已在 8139 独立 SQLite 用真实接口保存人审并入库：素材列表新增 1 条，600×2400 本地长图以 contain 显示，标签「REQ018实际接口验收」、备注、来源 reviewItemId=18001/batchId=18000 和互动数 180/18/9 保留；重复 POST 返回 ingested=0、已入库跳过，总数仍 1。这是合成数据的真实后端串行验证，不是生产写入或并发证明。
- 8000 生产只读联调：现有 1 条素材的 755×1006 真实封面加载成功，不再是渐变色块；查看器 100%→125%。主流程已查看隔离 ingested-library.png 与生产截图，详细证据见 REQ-018；本次只同步文档，不访问生产或重新验收。

## REQ-016 历史入口与验证

以下为历史交付事实，封面开原网站与默认独立弹窗已由 REQ-018 取代。

- `gridHtml/tableHtml/drawerHtml` 复用 core 的 `sourceLink/engagementHtml`；保留现有 `coverBg`，不生成图片。卡片封面覆盖链接与收藏按钮是兄弟节点，标题为原生安全链接，明确详情按钮与非链接区域继续打开详情。
- 详情「打开原文」不再绑定 copy-link；独立复制按钮和收藏处理不变。卡片/表格/详情分别有 2/2/3 个原文入口。
- 2026-12-16：Node 验证三视图链接安全属性、危险地址不生成 href、三项统计及收藏/复制处理通过；主代理真实点击素材网格封面、详情打开原文、表格标题到达抖音，源页保持原路由；收藏切换后恢复原值，两次均不误开详情。320/375/768/1440px 网格、表格、详情无整页横向溢出，窄屏表格保留容器内滚动；`.url-box` 图标限为 16px 并让长链接换行。复制等自动测试与浏览器未逐项重测范围见 REQ-016。
