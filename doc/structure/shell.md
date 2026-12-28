# GLINT 拾光采集台 模块文件清单

REQ-031：`assets/js/core.js` 增加 viral、breakdown、templates 路由，loadOverview 读取待拆解数并跳转状态筛选，resetCaches 清理环节配置与模板，materialList 独立缓存与 mediaUrl 下载路径校验，coverImage 的 toDetail 用于两库列表。

模块：骨架与数据（shell）
最后核对时间：2026-12-25

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `index.html` | 入口页，按顺序引入脚本，`api.js` 在 `core.js` 之前；REQ-032 起在 `collect.js` 之前引入 `assets/js/rules.js` | - | 入口、脚本引入 | REQ-001、REQ-032 |
| `assets/styles.css` | 全部样式：骨架、组件、响应式；弹窗高于详情抽屉，图片层高于弹窗；完整图片 contain、双向滚动缩放、可关闭原文轻提示与可见入库说明；移除无引用原文 iframe 样式，保留链接/统计/审核分段栏防溢出；REQ-028 起为浅灰底白色卡片与红色强调主题；REQ-029 起导航为左侧栏、登录页为左右分栏 | `.page` `.main` `.rail` `.rail-foot` `.rail-version` `.rail-scrim` `.topbar` `.crumb` `.menu-btn` `.nav` `.nav-item` `.login-brand` `.login-copy` `.login-covers` `.login-form-wrap` `.login-card` `.table-wrap` `.wizard` `.rev-table` `.modal-wrap` `.source-link` `.source-feedback` `.media-cover` `.reading-layer` `.image-viewer` `.image-canvas` `.ingest-action` `.engagement` `.url-box` | 样式、主题、左侧栏导航、完整图片、轻提示、缩放、入库说明、等宽数字 | BUG-001、REQ-013、REQ-016、REQ-018、REQ-019、REQ-028、REQ-029 |
| `assets/data.js` | `window.DB` 模拟数据与 `AI_PROMPTS`；已实现菜单不再以它为数据源 | `DB.*` `AI_PROMPTS` | 数据、演示数据 | REQ-001 |
| `assets/js/api.js` | 内部接口请求、token、统一错误提示 | `API.get` `API.post` `API.patch` `API.put` `API.del` `apiQuery()` | 接口层、token、401 | REQ-001 |
| `assets/js/core.js` | 登录、RBAC、路由、弹层、概览、左侧栏导航、顶栏与账号弹层；安全同步独立开窗、父窗居中与多屏边界参数、原文轻提示及手动新页入口；独立图片栈、焦点/滚动锁/路由清理、事件隔离和统计 | `render()` `renderPage()` `railHtml()` `topbarHtml()` `pageFor()` `currentRoute()` `loginView()` `doLogin()` `setSession()` `dashboardView()` `can()` `toast()` `ensureMeta()` `loadRoute()` `sourceUrl()` `sourceLink()` `sourcePopupFeatures()` `openSource()` `sourceFeedback()` `sourceLinkEvent()` `coverImage()` `openImage()` `imageScale()` `coverImageState()` `openReading()` `closeReading()` `closeTopOverlay()` `syncOverlayState()` `restoreOverlayFocus()` `engagementHtml()` | 骨架、左侧栏导航、URL 校验、独立开窗、负坐标、图片、草稿保护、分层关闭 | REQ-001、REQ-013、REQ-016、REQ-018、REQ-019、REQ-028、REQ-029 |

## REQ-029 当前约定与验证

- 骨架为 `.shell > aside.rail + .rail-scrim + .main >（header.topbar）+ main.page`；`render()` 首次渲染整页，`renderPage()` 替换 `.rail`、`.topbar` 与 `main.page`，并保留 `.shell.rail-open`。
- 左侧栏：品牌标识、`nav.nav` 纵向导航项（`a.nav-item`，图标 + 文字，当前项 `.active` 红色底白字，运行中批次数 `.nav-badge`）、底部 `.rail-foot > .rail-version`（`v0.3 原型 · MYSQL LOCAL`，按 BUG-004 不恢复配额卡片）；导航项取自 `NAV`，按 `can(n.perm)` 过滤，无分组标签。
- 顶栏在 `.main` 内：窄屏菜单按钮 `.menu-btn`（`data-act="toggle-rail"`）、面包屑 `.crumb`（`GLINT / 当前页面名`）、搜索入口 `data-act="jump-search"`、通知 `data-act="notice"`、账号胶囊 `data-act="user-menu"`（弹层 `popoverHtml()`）。
- 窄屏 ≤980px：侧栏 `position: fixed` 收成抽屉，`.shell.rail-open` 展开，`.rail-scrim` 遮罩可点关闭，切换路由后 `render()` 重建即关闭；登录页改单列并隐藏封面拼贴。≤760px 隐藏搜索入口。
- 登录页左右分栏：左栏 `.login-brand`（品牌标识、`.login-copy > .lede`、`.login-covers` 用 `coverGradient()`），右栏 `.login-form-wrap > form.login-card`。
- 配色沿用 REQ-028：主题变量名沿用旧命名（`--paper` `--terra` 等），取值为浅灰底 `#f5f5f7`、卡片 `#ffffff`、描边 `#e7e7ea`、强调红 `#ff2442`；侧栏与登录左栏为白底、灰字、红色强调，不再用旧的深色面板。REQ-028 的顶部横向导航与居中卡片登录页已由本需求取代，控件与配色规则继续生效。
- 2026-12-25：登录页真实截图（1440 / 800）；离线骨架夹具（真实脚本 + 固定夹具，无网络、无凭据）在窗口 1440 / 1280 / 1180 / 1024 / 800 / 760 量测侧栏、顶栏、抽屉开合、账号弹层，无脚本错误、无整页横向溢出。旧侧栏与登录页源码不可恢复，本轮按文档记录的类名与文案重建；带登录令牌的各页面未验收，详见 `doc/requirements/REQ-029.md`。

## REQ-019 当前约定与验证

- `sourceLink` 默认 popup，安全链接均带 `_blank/noopener/noreferrer/no-referrer`；普通点击/Enter 同步只开一次，修饰键/中键及显式 tab 走原生行为。`openSource(value, trigger)` 不再接收预览对象、不创建 iframe。
- `sourcePopupFeatures` 最大 1100×800，按父窗与有效可用屏幕缩小；已知 `availLeft/availTop` 时按原点加尺寸限位，支持负坐标；原点未知不假设零边界，位置也未知时省略坐标。浏览器可修正实际窗口，参数验证不保证像素级实际定位。
- `sourceFeedback` 单条可关闭轻提示保留手动新页；null 不判定失败、不重试、不弹 modal。提示不抢焦点；有详情时参与焦点循环，无覆盖层时不锁焦点；图片/模态层打开时提示 inert，路由清理移除提示。
- 原文 iframe、预览属性、计时器与专属样式已删除；图片 readingLayers、适应/原比例/缩放、Esc、焦点与滚动锁继续保留，不重建审核草稿。
- 2026-12-16：三 JS 语法、23 组离线（含 1000 个坐标样本）与 74 项 ego 本地合成 API 检查通过；默认/手动本地新页 opener=null、referrer 空串、四档布局与草稿图片保护通过。
- 2026-12-16 主流程真实站点验收（ego 空间 36，生产 8000 只读浏览）：默认点击同步开窗、`window.opener === null`、父页草稿保留、图片缩放、Esc 分层关闭、手动新标签退路、iframe 数 0 与真实抖音页面显示均通过；ego 忽略 `window.open` 尺寸/位置参数并全屏打开，真实多屏、200% 缩放与真实拦截设置仍未验收，证据及限制见 REQ-019。

## REQ-018 历史约定与验证

以下原文 iframe 契约已由 REQ-019 取代；图片能力继续保留，历史验收事实不变。

- 默认原文入口使用 reader 模式，`sourceLink` 接受 URL 或素材/审核对象；body 仍须受信任模板或 esc。移除 `sourcePopupFeatures` 与自动开窗；仅显式 tab 备用入口保留新标签行为。
- 图片与原文共用动态 `reading-root` 栈，不覆盖底层详情 DOM；关闭恢复焦点、Esc 只关顶层，最后释放滚动锁；路由切换清理 iframe 和 12 秒计时器。图片缩放采用实际宽高及双向滚动，上限 400%、下限 min(10%, 适应比例)，默认适应。
- iframe 只收安全 HTTP/HTTPS，sandbox 仅 allow-scripts，no-referrer；常驻限制说明，load/error/超时均不能证明第三方正文或视频可用，不自动开备用页面。第三方完整网站嵌入不可保证，当前只有已有封面/摘要，不是完整图集/全文，不绕过站点限制。
- 2026-12-16：前端三脚本语法、104 项合成 API 浏览器检查及四档视口通过；主流程另在 8139 独立 SQLite 真实后端完成草稿经原文/图片层保留、46%→57.4% 缩放、两次 Esc 返回及保存后真实入库。最后阅读层关闭移除 reading-root，不能假定节点仍存在。
- 主流程生产只读联调已执行：真实抖音标题开抽屉后标签数仍 1，已有封面/摘要可读，但 iframe 网站区域未展示可读正文，不能唯一归因为 CSP 或登录。真实图片 contain/缩放通过；无生产审核/素材写入。主流程已关闭浏览器空间 31 与 8139，收尾保留 8000；本次仅回写 doc，详细证据见 REQ-018。

## REQ-016 历史约定与验证

以下为历史交付事实，默认开窗及封面原文入口已由 REQ-018 取代；居中方案未交付且已撤销，不属于历史已验证结果。

- `sourceLink(value, body, cls, label, mode)` 的 body 必须由受信任模板或 `esc` 生成；默认 popup，tab 模式保留原生新标签行为。原文链接先于祖先 `data-act` 处理，无效地址不生成 href。
- `openSource` 仅同步发起一次带 noopener/noreferrer 的请求。null 句柄不判为确定失败、不重试，复用 modalShell/openModal 给出可见且安全的手动入口。
- `engagementHtml(stats, detail)` 供素材库和审核复用；0 不丢失，未知值用「—」，完整数字复用 fmt；字体和配色不更换。
- 2026-12-16：前端代理完成三个脚本语法检查与 22 项 Node 测试；主代理在 ego 浏览器完成五视图真实原文到达、Enter、复选及收藏隔离、模拟 null 返回后的手动退路验证，并实测 320/375/768/1440px 无整页横向溢出。观察到 `window.opener === null`；未捕获首次请求网络头，不宣称逐请求验证 Referrer。200% 真实缩放、真实拦截设置及修饰键等未全部逐项重测，边界见 REQ-016。
