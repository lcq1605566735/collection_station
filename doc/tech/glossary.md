# GLINT 拾光采集台 术语与命名对照

REQ-031：爆款库 = 链接导入或关联的素材子集，不按热度自动入选。collects 表示平台收藏数，starred 为系统内收藏标记。爆款拆解 = 「一键爆款拆解」所打开的原型页面。

最后更新：2026-12-28

检索是字面匹配，别名必须登记，否则定位不到。

| 业务词 | 代码标识符 | 中文别名 | 位置 |
|--------|------------|----------|------|
| 素材 | `materials` `material` | 灵感素材 | `assets/data.js` `assets/js/library.js` |
| 素材评论区 | `material_comments` `MaterialComment` `parent_id` | 楼层、楼中楼、回复 | `backend/app/models/material.py` `assets/js/library.js` |
| 平台 | `platforms` `platform` | 渠道 | `assets/data.js` |
| 标签 | `tags` `tag` | - | `assets/data.js` |
| 采集批次 | `batches` `batch` | 批次 | `assets/data.js` `assets/js/manage.js` |
| 条件预设 | `presets` `preset` | 预设方案 | `assets/data.js` `assets/js/review.js` |
| 关键词库 | `keywords` `keyword_categories` `Keyword` `KeywordCategory` | 关键词、关键词库列表 | `assets/js/keywords.js` `backend/app/routers/keywords.py` `backend/app/models/keyword.py` |
| 关键词分类 | `categoryId` `parentId` `categoryPath` `depth` `childCount` | 分类、分类列表、分类树、层级 | `assets/js/keywords.js` `backend/app/routers/keywords.py` |
| 采集关键词联想 | `/keywords/suggest` `kwSuggestQuery()` `kw-pick` `.kw-sug` | 关键词下拉、匹配建议 | `assets/js/collect.js` `assets/styles.css` |
| 采集审核队列 | `reviewQueue` `review_items` | 审核队列 | `assets/data.js` `assets/js/review.js` |
| AI 初筛 | `ai.status` `ai-screen` | AI 筛选 | `assets/data.js` `assets/js/review.js` |
| 人工复筛 | `human.status` | 人工审核 | `assets/js/review.js` |
| 批量人工审核 | `batchReviewModal()` `review-batch` | 批量审核 | `assets/js/review.js` |
| 入库 | `inok` `library.write` | 保存到素材库 | `assets/js/review.js` |
| 数据去重 | `dedup_hit_id` `skipped` | 去重 | `GLINT_ARCHITECTURE.md` |
| Prompt 版本 | `promptVersion` `promptSnapshot` | 提示词版本 | `assets/data.js` |
| 模型快照 | `ai_model_snap` | - | `GLINT_ARCHITECTURE.md` |
| 模型管理 | `models` `llm_models` | 模型配置 | `assets/js/models_apis.js` |
| 开放 API | `apis` `apiEndpoints` `apiKeys` | API 管理 | `assets/js/models_apis.js` |
| 采集工具 | `tools` | 工具管理 | `assets/js/manage.js` |
| 权限 | `perm` `permDefs` `can()` | RBAC | `assets/js/core.js` `assets/data.js` |
| 内容预览列 | `.rev-content` | 审核页预览 | `assets/js/review.js` `assets/styles.css` |
| 页面容器 | `.page` `.main` | 内容区 | `assets/styles.css` |
| 左侧栏导航 | `.rail` `.nav` `.nav-item` `.rail-foot` `.rail-version` `.rail-scrim` | 侧栏、导航项、菜单 | `assets/styles.css` `assets/js/core.js` |
| 顶栏与面包屑 | `.topbar` `.crumb` `.menu-btn` | 顶栏、面包屑、窄屏菜单按钮、顶部导航（历史） | `assets/styles.css` `assets/js/core.js` |
| 内部接口前缀 | `/api/v1` `API_BASE` | 内部接口 | `backend/app/main.py` `assets/js/api.js` |
| 对外接口前缀 | `/open/v1` `open_api` | 开放接口 | `backend/app/routers/open_api.py` |
| 接口层 | `API.get` `API.post` `API.patch` `API.put` `API.del` | 请求封装 | `assets/js/api.js` |
| 登录令牌 | `glint_token` `create_token` `decode_token` | token、会话 | `assets/js/api.js` `backend/app/core/security.py` |
| 接口权限范围 | `scope` `materials.read` `materials.count` | Scope | `backend/app/routers/api_keys.py` `backend/app/routers/open_api.py` |
| TikHub | `TIKHUB_API_KEY` `https://api.tikhub.io` | 采集数据源 | `backend/app/seeds/tools.py` `doc/tech/tikhub.md` |
| 待接入渠道 | `status: reserved` | 渠道占位（百度、谷歌） | `backend/app/models/platform.py` `backend/app/seeds/platforms.py` |
| 未实现菜单 | `notImplementedView()` | 未实现占位页 | `assets/js/core.js` |
