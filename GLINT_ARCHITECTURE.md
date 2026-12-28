# GLINT · 拾光采集台 — 架构 / 开发规范 / 业务流程

> 本文档为原型实现配套的落地蓝图。原型使用纯 HTML + CSS + 原生 JS（`window.DB` 内存数据 + hash 路由），
> 生产环境目标技术栈为 **Python 3.11+ · FastAPI · SQLAlchemy · Alembic · MySQL 8.0 · Celery + Redis · pgvector**。
> 前端推荐 **Vue 3 + Vite + Pinia + Vue Router + Element Plus / 自研设计系统**。

---

## 一、系统架构

### 1.1 分层总览

```
┌─────────────────────────────────────────────────────────────┐
│                     前端（Vue 3 + Vite）                       │
│  登录鉴权 · RBAC 展示 · 素材库 · 采集向导 · 预设 · 审核       │
│  模型管理 · API Key 管理 · 批次 / 工具 / 用户                │
└────────────────────────────┬────────────────────────────────┘
                             │ HTTPS + JWT (cookie + Bearer)
┌────────────────────────────▼────────────────────────────────┐
│                  API Gateway（FastAPI）                        │
│  路由层 · DTO 校验 · 权限守卫 · 限流 · 审计日志中间件        │
└──────────┬───────────────────────┬───────────────────────────┘
           │                       │
┌──────────▼──────────┐  ┌────────▼─────────────────────────────┐
│  核心业务模块        │  │         Celery / Redis 队列            │
│  · auth             │  │  · 采集任务执行（爬虫 / 外接 API）      │
│  · materials        │  │  · AI 初筛                            │
│  · collect          │  │  · 人工复筛异步建议                    │
│  · presets          │  │  · 向量化写入                         │
│  · review           │  │  · 失败重试                           │
│  · batches          │  └───────────────────────────────────────┘
│  · llm_providers    │
│  · open_api_keys    │  ┌───────────────────────────────────────┐
│  · audit            │  │         MySQL 8.0（Alembic 迁移）       │
│  · admin            │  │  materials · tags · review_items       │
└──────────┬──────────┘  │  presets · batches · llm_models        │
           │             │  api_keys · users · permissions · audit│
           └─────────────┤                                       │
                         │  扩展：pgvector（同实例或独立库）       │
                         │  —— 存储 material 的向量嵌入            │
                         └───────────────────────────────────────┘
                                 │
┌────────────────────────────────▼──────────────────────────────┐
│                     外部依赖                                    │
│  采集工具 · 大模型厂商（OpenAI/Anthropic/本地 Ollama）· S3/OSS  │
│  对象存储（素材封面、爬虫中间缓存）                              │
│  KMS / Vault（加密密钥注入，绝不进前端）                         │
└───────────────────────────────────────────────────────────────┘
```

### 1.2 模块职责

| 模块 | 核心职责 | 关键接口 |
|------|----------|----------|
| `glint.auth` | 登录、JWT 签发、权限校验装饰器 | `POST /auth/login` `GET /auth/me` |
| `glint.materials` | 素材库 CRUD + 向量化 + 开放 API 查询 | `GET /materials` `POST /materials` |
| `glint.collect` | 采集向导配置、调度入口、结果回流 | `POST /collect/run` `POST /collect/presets/{id}/run` |
| `glint.presets` | 预设方案 CRUD、运行次数、最近执行时间 | `CRUD /presets` |
| `glint.review` | 审核队列查询、AI 结果读取、人工复筛状态机驱动 | `GET /review` `PATCH /review/{id}` `POST /review/{id}/inok` |
| `glint.batches` | 采集批次状态进度、历史记录、定时调度入口 | `GET /batches` `POST /batches/{id}/retry` |
| `glint.llm_providers` | 模型提供商配置、连接测试、Key 加密存取、System Prompt 管理 | `CRUD /models` `POST /models/{id}/test` |
| `glint.open_api` | 对外开放的 `/v1/materials*` 接口、API Key 生命周期、Scope 权限、限流、配额 | `POST /internal/apikeys` `GET /v1/materials` |
| `glint.audit` | 全链路审计日志：采集源 / 批次 / AI 版本 / 操作人 / 入库时间 | `GET /audit` |
| `glint.admin` | 角色 RBAC、权限矩阵、用户管理 | `CRUD /users` `CRUD /roles` |

### 1.3 关键数据流

```
用户新建采集 / 触发预设
        │
        ▼
  FastAPI 路由层 ── 校验 RBAC ── 落库 collect_batches + collect_jobs
        │
        ▼  Celery 任务（可并行）
  采集适配器层（BaseCrawler / BaseApiAdapter 抽象）
        │  爬取 / 拉取
        ▼
  原始结果临时表（review_items 原始态）
        │  去重：与已入库 materials + 历史 review_items 比对
        │        —— 规则：① 同平台 URL 完全相同（唯一索引命中）
        │                  ② 同平台 标题相似度 ≥ 0.9（MinHash / 向量近邻）
        ▼  命中已入库 → 标记 final_status=skipped，不进入 AI / 人工环节
  去重后的审核队列（review_items，仅保留新增/未入库内容）
        │  调度 AI 初筛
        ▼  Celery 任务（超时降级：超时 → status=ai_fail + reason=timeout）
  LLM 提供商（3 类角色：ai-screen / human-assist / vector）
        │  输出必须为 JSON schema（见 §2.4）
        ▼
  review_items 更新 ai.status / ai.score / ai.reason / ai.suggested_tags
        │
        ▼  前端渲染 Review 队列
  人工复筛（标记 OK / 放弃 / Override AI）
        │  状态变为 human_ok
        ▼
  入库：写入 materials + material_tags + pgvector embedding
        │
        ▼
  素材库可查 + 开放 API 可对外服务
```

---

## 二、数据库设计建议

### 2.1 表清单

| 表名 | 说明 | 关键索引 |
|------|------|----------|
| `users` | 用户 | `username` 唯一 |
| `roles` | 角色 | |
| `permissions` | 权限（7 项，见 §2.2） | `codename` 唯一 |
| `role_permissions` | 角色 ↔ 权限 多对多 | `(role_id, permission_id)` 联合唯一 |
| `materials` | 已入库素材（核心） | `created_at`、`(platform, type)`、采集批次外键 |
| `tags` | 标签（全局字典） | `name` 唯一 |
| `material_tags` | 素材 ↔ 标签 多对多 | `(material_id, tag_id)` 联合唯一 |
| `collect_presets` | 条件预设 | `created_at`、`created_by` |
| `collect_batches` | 采集批次（一次执行 = 一个批次） | `status`、`preset_id`、`ai_model_id`、`prompt_version`、`created_at` |
| `collect_jobs` | 批次下的子任务（每个渠道一个） | `(batch_id, channel)` |
| `review_items` | 审核队列（未入库） | `batch_id`、`ai_status`、`human_status`、`created_at` |
| `llm_models` | 模型提供商配置 | `status`、`enabled` |
| `open_api_keys` | 对外开放 API Key | `hash` 唯一 |
| `open_api_scopes` | Key ↔ 权限 Scope | `(key_id, scope)` |
| `audit_logs` | 全链路审计 | `actor`、`resource_type`、`resource_id`、`created_at` |

### 2.2 权限矩阵（permissions.codename）

```
library.view      — 查看素材库 + 审核队列（只读）
library.write     — 入库 / 编辑 / 删除素材
collect.view      — 查看采集页 + 预设（只读）
collect.run       — 触发采集 / 保存预设 / 执行预设
batch.view        — 查看批次历史
tools.manage      — 模型管理 / API Key 管理 / 采集工具配置
users.manage      — 用户与角色权限矩阵
```

角色建议：**admin（全部）/ editor（library + collect）/ operator（collect + batch.view）/ viewer（library.view + collect.view）**。

### 2.3 review_items 表字段设计（审核队列）

```sql
CREATE TABLE review_items (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  batch_id        BIGINT NOT NULL REFERENCES collect_batches(id),
  preset_id       BIGINT REFERENCES collect_presets(id),
  platform        VARCHAR(16) NOT NULL,   -- xhs/douyin/b站/微博/zhihu/wechat/yt/ins
  content_type    VARCHAR(8)  NOT NULL,   -- article / comment

  title           VARCHAR(512),
  author          VARCHAR(256),
  cover_url       VARCHAR(512),
  content         MEDIUMTEXT,
  url             VARCHAR(1024) NOT NULL,

  stats_likes     INT DEFAULT 0,
  stats_comments  INT DEFAULT 0,
  stats_shares    INT DEFAULT 0,

  -- AI 初筛
  ai_status       VARCHAR(8)  NOT NULL DEFAULT 'pending',  -- pending/pass/fail/timeout
  ai_score        DECIMAL(4,3),                             -- 0.000 ~ 1.000
  ai_reason       TEXT,
  ai_suggested_tags JSON,                                    -- ["医美", "真实体验"]
  ai_model_id     BIGINT REFERENCES llm_models(id),
  ai_model_snap   JSON,                                      -- 不可变快照：{"model","provider","model_version","prompt_version","prompt_snapshot","params"}
  ai_run_at       DATETIME,                                  -- AI 调用时间（用于按时间对比模型/Prompt 效果）

  -- 人工复筛
  human_status    VARCHAR(8)  NOT NULL DEFAULT 'pending',  -- pending/ok/drop
  human_tags      JSON,
  human_note      TEXT,
  human_actor_id  BIGINT REFERENCES users(id),
  human_run_at    DATETIME,
  human_ai_override TINYINT DEFAULT 0,                       -- 是否人工强制覆盖了 AI 结果

  -- 状态机终态
  final_status    VARCHAR(16) NOT NULL DEFAULT 'queued',     -- queued/in_review/library/dropped/skipped

  -- 去重追踪
  dedup_hit_id    BIGINT,                                    -- 命中已入库/历史的目标 id（便于回溯"被哪条去重了"）
  dedup_hit_type  VARCHAR(16),                               -- material / review_item

  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY url_unique (platform, url(500))                -- 同平台同链接去重
);
```

> **去重策略**（在 AI 初筛之前执行，节省 AI 调用成本）：
> 1. **精确去重**：`(platform, url)` 命中 `materials.url_unique` 或 `review_items.url_unique` → 直接标记 `final_status=skipped`，写入 `dedup_hit_id`；
> 2. **模糊去重**：同平台下标题 MinHash 相似度 ≥ 0.9，或向量近邻距离 < 阈值（内容已向量化时）→ 标记 `skipped`；
> 3. 去重发生在采集结果落库后的 **Celery 去重任务**，在派 AI 任务之前；批次进度条把 skipped 计入"已处理"但不计入"待审核"。
> 4. 去重是 **幂等且可恢复** 的：同一 URL 重复采集不会产生新的 review_item，只会更新 `updated_at`。

> **模型与 Prompt 快照（用于 AI 初筛准确率调优）**：
> 1. 每条 `review_item` 的 `ai_model_snap` 是**不可变快照**——记录当时调用的 `model / provider / model_version / prompt_version / prompt_snapshot / params`；即使后续在「模型管理」改了 Key 或 System Prompt，历史记录不受影响；
> 2. 批次级 `collect_batches.ai_model_id / prompt_version` 记录本批次统一使用的模型与提示词版本；同一批次内所有条目使用相同模型与 Prompt，`review_item` 的快照与批次记录保持一致；
> 3. 前端在「采集审核」页顶部和「采集批次」详情聚合展示：按 `model + prompt_version` 分组，统计**通过率 / fail 数**，并可逐条点开查看当时的 Prompt 快照；
> 4. 调优闭环：观察某模型 / Prompt 组合的通过率与人工 override 率 → 在「模型管理」调整 System Prompt → 新建批次重跑 → 回到批次详情对比新旧组合的准确率。

### 2.4 materials 表（入库后）

```sql
CREATE TABLE materials (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  review_item_id  BIGINT REFERENCES review_items(id) UNIQUE,
  platform        VARCHAR(16) NOT NULL,
  content_type    VARCHAR(8)  NOT NULL,
  title           VARCHAR(512) NOT NULL,
  author          VARCHAR(256),
  cover_url       VARCHAR(512),
  content         MEDIUMTEXT,
  url             VARCHAR(1024) NOT NULL,
  stats_likes     INT DEFAULT 0,
  stats_comments  INT DEFAULT 0,
  stats_shares    INT DEFAULT 0,
  note            TEXT,
  starred         TINYINT DEFAULT 0,

  source_batch_id BIGINT REFERENCES collect_batches(id),
  source_preset_id BIGINT REFERENCES collect_presets(id),
  ai_model_id     BIGINT,                                   -- 入库的那次 AI 快照
  ai_score        DECIMAL(4,3),
  inok_actor_id   BIGINT REFERENCES users(id),              -- 谁点的入库

  collected_at    DATETIME NOT NULL,
  inok_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_created (collected_at DESC),
  INDEX idx_plat_type (platform, content_type),
  UNIQUE KEY url_unique (platform, url(500))
);
```

向量存储：用 `pgvector`（推荐，和 MySQL 迁移成本最低）或独立 Milvus。写入 materials 的同时异步触发 embedding 计算。

---

## 三、开发规范

### 3.1 密钥与凭证

- **所有密钥**（LLM API Key、采集 Cookie、S3 凭证、MySQL 密码、JWT 签名密钥）一律通过 **环境变量** 或 **HashiCorp Vault / 云厂商 KMS** 注入；Docker Compose `.env` 只放开发值，严禁入库。
- **API Key** 落库时只存 **SHA-256 哈希**（字段 `open_api_keys.hash`），明文只在生成瞬间返回一次（`POST /apikeys` 的响应 body），之后永远不回显。原型演示页面的掩码 `****abcd` 是 mock，生产不允许任何形式的明文残留。
- **前端永远拿不到明文 Key**：无论是模型 Key 还是开放 API Key，前端只拿到脱敏后的展示或完全不展示；后端在请求发起时用 vault 拉取。

### 3.2 AI 输出契约

所有 AI 调用必须带：`model name` / `model version` / `system prompt 版本号` / `temperature`，**一起写进 `ai_model_snap` JSON**，可追溯。

**AI 输出必须是结构化 JSON，不接受自由文本**：

```jsonc
// ai-screen 的输出 schema
{
  "status": "pass | fail",
  "score": 0.0 ~ 1.0,
  "reason": "一句话说明理由，≤ 80 字",
  "suggested_tags": ["tag1", "tag2", "tag3"]
}
```

调用失败 / 超时 / 输出不符合 schema 时：

1. 标记 `ai_status = 'timeout'` 或 `ai_status = 'fail'`，`ai_score = NULL`；
2. `ai_reason` 写入异常摘要（`reason = 'LLM 超时（60s）'` 或 `reason = '输出不符合 schema：缺少字段 reason'`）；
3. `ai_suggested_tags = []`；
4. 人工仍然可以介入，不能让整条卡在队列。

### 3.3 向量入库（异步任务）

- 入库 materials 成功后 **立即投递一个 Celery 任务**：用 embedding 模型（`kind='vector'`）对 `content + title` 生成向量；
- embedding 失败不影响 materials 主表写入，但要在 `audit_logs` 里落一条，前端展示"向量化延迟"标签；
- 重新入库或内容更新时要触发向量重建，支持幂等（`DELETE WHERE material_id = ?` 后 INSERT）。

### 3.4 审计日志（全链路）

每一条以下操作必须落 `audit_logs`：

| actor（操作人） | resource_type | action | payload（JSON） |
|-----------------|---------------|--------|------------------|
| user_id / api_key_id | collect_job | trigger | `{batch_id, preset_id, channels}` |
| Celery worker | review_item | ai_screen | `{model, score, status}` |
| user_id | review_item | human_review | `{status, tags, override_ai}` |
| user_id | review_item | inok | `{target_material_id}` |
| Celery worker | material | vectorize | `{embedding_model, latency_ms}` |
| api_key_id | material | read | `{path, query, ip, ua}` |

中间件层统一注入 `trace_id`（从前端 header 或 nginx 传入），整条链路可串。

### 3.5 开放 API 三层防御

1. **认证层**：`Authorization: Bearer <API Key>`；后端查 `open_api_keys.hash` 匹配 → 取出 `id / scope / quota`；
2. **签名层**（可选）：时间戳 + HMAC-SHA256 防止 Key 被盗刷（`X-Glint-Signature: sha256(timestamp + method + path + body, key_secret)`）；
3. **限流 + 配额层**：
   - 每 Key 独立的 **滑动窗口限流**（60 req/min 可配置）；
   - **月度配额**（quota.total），用尽返回 429；
   - 超额的 Key 立即停用，管理员手动恢复。

响应里每次都返回：

```jsonc
"rate_limit": {
  "limit": 60,
  "remaining": 42,
  "reset": 1733760000,
  "quota_used": 12480,
  "quota_total": 18000
}
```

### 3.6 RBAC 统一在后端校验

- 前端只做展示控制（nav 隐藏、按钮禁用），**所有写操作后端必须再次校验权限**；
- 装饰器示例：`@require_perm('collect.run')` → 中间件查当前用户 / API Key 对应的权限集合；
- **前后端权限字段必须一致**：codename 就是 `library.write`、`tools.manage` 这种字符串，统一枚举。

### 3.7 新增筛选 / 条件的原则

- 新筛选条件一律用 **可选参数 + 默认 None** 加入，不要改变已有函数签名；
- 系统性检索所有调用方（API / SQL 模板 / 单元测试）；
- 日期口径冻结：**Asia/Shanghai 时区**、明确包含当天、起点是 00:00 还是当前时刻；
- 后端返回空就是空，**不要生成模拟数据兜底**，前端用 empty-state 承接；
- 筛选结果为空 **不自动放宽**，如需放宽必须显式加开关 + 在页面提示当前放宽策略。

---

## 四、业务流程

### 4.1 端到端流程图

```
┌──────────────┐   新建/执行    ┌──────────────┐   调度    ┌──────────────────┐
│ 条件预设     │───────────────▶│ 采集批次     │────────▶│ 采集适配器        │
│ presets      │                │ batches      │          │（爬虫 / 外接 API）│
└──────────────┘                └──────┬───────┘          └────────┬─────────┘
                                       │ 原始结果                    │ 写入
                                       ▼                           ▼
                                ┌──────────────┐           ┌───────────────┐
                                │ 批次详情     │           │ review_items   │
                                │ progress     │◀──────────│ (原始结果)      │
                                └──────────────┘           └───────┬───────┘
                                                                    │ 数据去重：对比已入库 materials
                                                                    │        + 历史 review_items
                                                                    ▼
                                                           ┌───────────────────────┐
                                                           │ 去重判定               │
                                                           │ ① URL 完全相同          │
                                                           │ ② 标题相似度 ≥ 0.9      │
                                                           └───────────┬───────────┘
                                                             命中 ──┐  └── 未命中
                                                                  ▼         ▼
                                                     ┌───────────────┐ ┌─────────────────────┐
                                                     │ 标记 skipped   │ │ 触发 AI 初筛          │
                                                     │ 不计入审核队列 │ │ (Celery 异步任务)     │
                                                     │ 批次进度+1     │ └──────────┬──────────┘
                                                     └───────────────┘            ▼
                                                                  ┌───────────────────────┐
                                                                  │ AI 提供商（3 类角色）   │
                                                           │ ai-screen · human-assist│
                                                           │ vector                 │
                                                           └───────────┬───────────┘
                                                                       │ 结构化 JSON
                                                                       ▼
                                                                ┌───────────────┐
                                                                │ review_items   │
                                                                │ (ai=pass/fail) │
                                                                └───────┬───────┘
                                                                        │ 进入审核队列
                                                                        ▼
                                                           ┌───────────────────────┐
                                                           │ 人工复筛               │
                                                           │ 打标签 · 写备注 · OK   │
                                                           │ 或 放弃 / Override AI  │
                                                           └───────┬───────────────┘
                                                                   │ human_status=ok
                                                                   ▼
                                                           ┌───────────────────────┐
                                                           │ 点击入库               │
                                                           │ → 写 materials         │
                                                           │ → 写 material_tags      │
                                                           │ → pgvector 异步写入      │
                                                           │ → audit_logs 落全链路   │
                                                           └───────────┬───────────┘
                                                                       ▼
                                                           ┌───────────────────────┐
                                                           │ 素材库可查 + 开放 API   │
                                                           └───────────────────────┘
```

### 4.2 Review 状态机

```
                 ┌──────────────┐
    采集结果 ──▶ │   queued     │
                 └──────┬───────┘
                        │ Celery 派 AI
                        ▼
                 ┌──────────────┐
          ┌────▶│  ai_pass     │◀──── 强制 Override（人工）
          │     └──────┬───────┘
          │            │ 进入人工复筛
          │            ▼
          │     ┌──────────────┐
          │     │  in_review   │
          │     └──────┬───────┘
          │            │
          │            ├──▶ human_ok ──▶ 入库（materials + 向量）
          │            │
          │            └──▶ dropped   ──▶ final_status = dropped（可清理）
          │
          │     ┌──────────────┐
          └────▶│  ai_fail     │──▶ 人工可决定 drop 或 Override
                │  / timeout   │
                └──────────────┘
```

**硬规则**：
- 入库前置条件 `human.status === 'ok'`，否则 toast 提示；
- AI fail / timeout 不阻塞人工，人工可以 override；
- 强制 override 必须在 `human.ai_override = 1` 留痕。

### 4.3 批次状态机

```
pending ─▶ running ───▶ done
   │         │
   │         └──▶ partial_done（部分渠道成功、部分失败）
   │
   └──▶ failed        启动阶段就报错
   └──▶ paused        手动暂停（定时批次）
   └──▶ canceling     手动取消 → cancelled
```

进度条 `success / total`，失败要在 `collect_jobs` 里写失败原因和重试次数，前端展示。

### 4.4 错误处理策略

| 阶段 | 错误类型 | 处理 |
|------|----------|------|
| 采集 | 网络失败 / 反爬 / Cookie 过期 | 每个 channel 最多 **3 次指数退避重试**；仍失败 → 批次标 `partial_done`，写入 collect_jobs.fail_reason |
| AI 初筛 | 超时 / Provider 不可用 / 输出不符合 schema | 降级为 `ai_status=timeout/fail`；reason 写明摘要；**不阻塞人工**；保留重跑按钮 |
| 入库 | URL 唯一冲突（同平台同 URL） | 幂等 upsert（ON DUPLICATE KEY UPDATE）；合并 tags；保留最早采集时间 |
| 向量 | embedding 服务不可用 | 不阻塞主表入库；写 audit；前端素材详情显示"向量化延迟"标签 |
| 开放 API | Key 被吊销 / 配额用尽 / Scope 不匹配 | 明确的 4xx 错误码 + 机器可读 code（`INVALID_KEY` / `QUOTA_EXCEEDED` / `SCOPE_DENIED`） |

### 4.5 定时调度（生产落地）

- 在批次里存 `schedule = '0 9 * * *'`（cron），用 **APScheduler** 或 **Celery Beat** 触发；
- 定时任务每次生成新的 `collect_batches` 记录（不是复用旧批次），便于追溯；
- 定时触发前检查：预设是否仍启用、AI 模型是否 `enabled=true`、Key 是否有效；
- 避免重复触发：用 **分布式锁**（Redis SETNX，key = `preset:{id}:{yyyymmddhh}`）保证同一预设同一时间只有一个运行中。

---

## 五、生产落地建议（后续迭代）

| 方向 | 建议 |
|------|------|
| 采集工具 | 注册成插件：`BaseCrawler / BaseApiAdapter` 抽象基类，各平台独立实现；插件注册表 + 健康检查 |
| 调度 | 迁移到 **Dagster** 或 **Argo Workflows**，可视化 DAG、重试策略、运行时变量 |
| 监控 | **Prometheus + Grafana**：采集成功率、AI 延迟分布、API Key QPS/错误率、入库量 |
| 可观测性 | 全链路 **OpenTelemetry**：FastAPI + Celery + 外部 HTTP 调用都打点，统一 trace_id |
| 向量存储 | 先用 pgvector，规模上去后迁 Milvus / Qdrant；预留 adapter |
| 对象存储 | 封面图、爬虫缓存用 S3 / 七牛，缩略图单独生成 |
| 备份 | 每日全量 MySQL dump + WAL 归档；向量库每日快照 |
| 国际化 | 中文为主，UI 文案走 i18n，预留 EN / ZH-TW |

---

## 六、原型与生产的差异点

| 原型行为 | 生产实现 |
|----------|----------|
| 内存 `window.DB` 数据，刷新重置 | MySQL + Alembic 持久化 |
| 采集直接 `setTimeout` 模拟 1.4s | Celery 真正执行爬虫 / API 拉取 |
| AI 初筛随机 pass/fail + 固定模型名 | 走真实 LLM，带结构化 schema 校验 |
| API Key 明文显示 + 复制 | 仅首次生成回明文，之后哈希存储 |
| 前端直接改 reviewQueue 数组入库 | 后端事务写入 materials + material_tags + pgvector |
| 单用户 session（localStorage） | JWT + 后端 RBAC 装饰器 |
| 纯 hash 路由，无鉴权守卫 | 后端 `/auth/me` + 前端路由守卫 + 后端二次校验 |
| 无审计 | 全链路 audit_logs 中间件自动落库 |

这份文档与原型的交互设计保持一致：**原型的每一个按钮、状态、数据结构都能在生产代码中找到落点**，便于按图施工。
