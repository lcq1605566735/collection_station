# GLINT 拾光采集台 关键词库模块文件清单

模块：关键词库（keywords）
最后核对时间：2026-12-28

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/keywords.js` | 关键词库页面：两个页签、关键词与分类的增删改查、关键词模糊筛选与分类筛选（含下级）、分页、删除二次确认 | `KW_TABS` `KW_LIMITS` `loadKeywords()` `kwReload()` `kwUpdateResults()` `kwKeywordRowHtml()` `kwPagerHtml()` `kwKeywordPaneHtml()` `kwCategoryRowHtml()` `kwCategoryPaneHtml()` `kwResultsHtml()` `kwFilterHtml()` `keywordsView()` `keywordModal()` `categoryModal()` `H['kw-tab']` `H['kw-page']` `H['kw-filter-clear']` `H['kw-new']` `H['kw-edit']` `H['kw-delete']` `H['kw-delete-confirm']` `H['kw-save']` `H['kw-cat-new']` `H['kw-cat-edit']` `H['kw-cat-delete']` `H['kw-cat-delete-confirm']` `H['kw-cat-save']` `INPUT_HANDLERS['kw-q']` `CHANGE_HANDLERS['kw-cat-filter']` `ROUTE_LOADERS.keywords` | 关键词库、分类列表、页签、筛选、分页、弹窗 | REQ-033 |
| `assets/js/core.js` | 左侧栏菜单项、路由分支、状态切片与切账号缓存重置 | `NAV`（`keywords`） `pageFor()` `state.keywords` `resetCaches()` | 菜单、路由、状态 | REQ-033 |
| `assets/js/collect.js` | 新建采集关键词输入框的联想下拉：输入防抖 200ms 请求、渲染建议、点选替换输入框内容、点击外部与 Esc 关闭、失败静默 | `kwSuggestInput()` `kwSuggestQuery()` `kwSuggestRender()` `kwSuggestClose()` `H['kw-pick']` `INPUT_HANDLERS['collect-cond']` `collectCondRow()` | 联想下拉、模糊查询、替换输入框 | REQ-033 |
| `assets/styles.css` | 联想下拉浮层与分类层级缩进 | `.kw-wrap` `.kw-sug` `.kw-item` `.kw-word` `.kw-path` `.cat-indent` | 样式、下拉浮层、缩进 | REQ-033 |
| `index.html` | 脚本引入顺序：`keywords.js` 在 `rules.js` 之后、`collect.js` 之前 | - | 引入顺序 | REQ-033 |
| `backend/app/models/keyword.py` | 分类与关键词两张新表模型 | `KeywordCategory` `Keyword` | 分类树、关键词、唯一约束 | REQ-033 |
| `backend/app/routers/keywords.py` | 关键词与分类的增删改查、列表分页、应用层模糊筛选、分类树排序与完整路径、成环与删除引用校验、采集关键词联想 | `KeywordIn` `CategoryIn` `KEYWORD_MAX_LEN` `CATEGORY_MAX_LEN` `SUGGEST_LIMIT` `_tree()` `_descendants()` `_category_items()` `_keyword_out()` `_matches()` `suggest_keywords` `list_keywords` `create_keyword` `update_keyword` `delete_keyword` `list_categories` `create_category` `update_category` `delete_category` | 关键词、分类、模糊查询、路径、成环校验、联想 | REQ-033 |
| `backend/tests/test_keywords.py` | 权限、分类树与统计、校验与成环、删除引用、关键词 CRUD 与唯一、列表筛选分页、联想 | `test_*` | 测试、回归 | REQ-033 |

页面复用 `assets/js/core.js` 的路由、弹窗与轻提示（`modalShell()` `openModal()` `closeModal()` `toast()` `loadingHtml()` `errorHtml()` `fmtFull()`），复用 `assets/styles.css` 的 `.page-head` `.library-bar` `.segmented` `.search` `.table-wrap` `table.tbl` `.pager` `.results-meta` `.empty` `.form-grid`；未新增同类实现。

行为约定（REQ-033）：

- 页签切换只改 `state.keywords.tab` 并整页重绘，关键词筛选条件 `q` 与 `categoryId` 保留。
- 关键词搜索框防抖 300ms、分类筛选与翻页只重绘 `#kw-results`，不整页重绘，避免丢输入焦点；改库（新建/修改/删除）后整页重绘，让分类下拉与列表同步。
- 写操作按钮与「新建」入口只在 `can('collect.run')` 时显示，读用 `collect.view`，不新增权限点。
- 分类弹窗的父分类下拉列出全部分类（含自身与下级），成环由后端返回 400，前端按接口层提示展示。
- 采集联想只挂在 `cond.key === 'keyword'` 的输入框外层 `.kw-wrap`；点选把输入框内容整体替换为所选关键词并同步写 `state.collect.conds.keyword`，不改其他条件与匹配规则。
- 关键词库数据靠人工维护或一次性脚本写入，启动链路不导入也不清空两张表；页面不提供导入导出（映射与复验见 `doc/requirements/REQ-033.md` 的「词库数据导入」与 `doc/tech/database.md` 第 15 节）。
