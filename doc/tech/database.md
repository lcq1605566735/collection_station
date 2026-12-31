# GLINT 拾光采集台 数据库表结构（首期落地）

REQ-031 二期：启动 create_all 增加 breakdown_settings（单行，模型外键限制删除，提示词独立）、material_breakdowns（素材主键，fields/clips JSON）、material_summaries（独立一句话）、material_templates（素材唯一，名称/公式/标签快照、状态与复用次数）。两种生成记录都保存模型 ID、名称、系统提示词和时间，不修改原初筛表和旧素材。

REQ-036：启动 create_all 增加 `tool_call_logs`（工具接口调用日志，字段级见第 20 节）；写入时自动清理，只保留最近 2000 条，不提供手动清空。

REQ-037：无新表、无新列。视频拆解证据写在既有 `material_breakdowns.clips` JSON 里（新增 `visual`、`analysis` 两个键）；阶段进度只在进程内维护、不落库，失败原因带阶段前缀写进既有 `material_breakdown_tasks.error`。

| 项 | 内容 |
|----|------|
| 状态 | 已确认 |
| 来源 | MySQL 8.0 库 `glint` 的 `SHOW CREATE TABLE` 实测结果；语义补充取自 `backend/app/models/`、`backend/app/seeds/`、`doc/tech/api.md` 第 1 节 |
| 最后更新 | 2026-12-31 |
| 关联 | `GLINT_ARCHITECTURE.md`（第二章生产蓝图）、`doc/tech/api.md`、`doc/tech/decisions/ADR-001.md`、`doc/requirements/REQ-001.md`、`doc/requirements/REQ-008.md`、`doc/requirements/REQ-013.md`、`doc/requirements/REQ-022.md`、`doc/requirements/REQ-033.md`、`doc/tech/overview.md` |

本文件登记首期落地的 13 张表，粒度到字段。字段类型、可空性、默认值、约束与索引一律以 DDL 为准；模型只用于补充字段语义与取值。DDL 里没有的约束、索引或枚举取值不写进本文件。REQ-033 新增的 `keyword_categories`、`keywords` 两张表见第 18、19 节：2026-12-28 重启生产 8000 后由 `create_all` 建表，已按 `SHOW CREATE TABLE` 复核字段、约束与索引。REQ-036 新增的 `tool_call_logs` 见第 20 节：2026-12-30 重启生产 8000 后由 `create_all` 建表，已按运行库反射复核字段与索引（未单独执行 `SHOW CREATE TABLE`）。

## 1. 概览

### 1.1 表清单

| 表名 | 职责 | 主键 | 唯一约束 | 索引 |
|------|------|------|----------|------|
| `users` | 账号、口令哈希、角色、状态、最后登录 | `id`（int 自增） | `email`（`ix_users_email`） | `ix_users_role` |
| `roles` | 角色、名称、描述、权限点数组 | `role`（varchar(32)） | 无 | 无 |
| `platforms` | 渠道字典，区分已接入与待接入 | `id`（varchar(32)） | 无 | 无 |
| `tags` | 标签字典 | `name`（varchar(64)） | 无 | 无 |
| `materials` | 已入库素材（REQ-013 补审核入库来源列） | `id`（int 自增） | `review_item_id`（`uq_materials_review_item_id`） | `ix_materials_platform`、`ix_materials_batch`、`ix_materials_collected_at`、`ix_materials_source_batch_id` |
| `tools` | 采集工具与连接配置 | `id`（int 自增） | 无 | `ix_tools_platform` |
| `models` | 模型配置 | `id`（int 自增） | 无 | 无 |
| `api_keys` | 对外开放 API Key | `id`（int 自增） | `key_hash`（`ix_api_keys_key_hash`） | 无 |
| `collect_batches` | 采集批次（REQ-008 新建，REQ-013 补执行字段） | `id`（int 自增） | 无 | `ix_collect_batches_preset_id` |
| `collect_presets` | 条件预设（REQ-013 新建） | `id`（int 自增） | 无 | `ix_collect_presets_created_at`、`ix_collect_presets_created_by` |
| `collect_jobs` | 批次按渠道拆出的执行子任务（REQ-013 新建） | `id`（int 自增） | `batch_id + channel`（`uq_collect_jobs_batch_channel`） | `ix_collect_jobs_batch_id` |
| `review_items` | 采集结果审核项（REQ-013 新建） | `id`（int 自增） | `platform + url_hash`（`uq_review_platform_url`） | `ix_review_items_batch_id`、`ix_review_items_preset_id`、`ix_review_items_ai_status`、`ix_review_items_human_status`、`ix_review_items_created_at` |
| `screen_settings` | AI 初筛全局系统提示词，全表只保留一行（REQ-022 新建） | `id`（int 自增） | 无 | 无 |
| `keyword_categories` | 关键词分类树（REQ-033 新建） | `id`（int 自增） | `parent_id + name`（`uq_keyword_categories_parent_name`） | `ix_keyword_categories_parent_id`（`parent_id`） |
| `keywords` | 关键词条目（REQ-033 新建） | `id`（int 自增） | `category_id + keyword`（`uq_keywords_category_keyword`） | `ix_keywords_category_id`（`category_id`） |
| `tool_call_logs` | 工具接口调用日志（REQ-036 新建） | `id`（int 自增） | 无 | `ix_tool_call_logs_source`（`source`） |

### 1.2 存储约定

| 项 | 约定 |
|----|------|
| 引擎与字符集 | 13 张表均为 `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci`；REQ-033 的两张新表同样是 InnoDB、`utf8mb4` / `utf8mb4_0900_ai_ci`（2026-12-28 已复核） |
| 主键 | 业务表用 `int(11) AUTO_INCREMENT`；字典表（`roles`、`platforms`、`tags`）用字符串主键 |
| JSON 列 | `roles.perms`、`platforms.kinds`、`materials.tags`、`tools.config`、`models.params`、`api_keys.scope`、`collect_batches.conds`、`collect_batches.filters`、`collect_presets.channels`、`collect_presets.filters`、`review_items.ai_suggested_tags`、`review_items.human_tags`，均为 `json NOT NULL`；`review_items.ai_model_snap` 是可空 `json` |
| 计数与数值 | 用 `INT`：`sort_order`、`cover`、`stats_likes`、`stats_comments`、`stats_shares`、`stats_views`、`stats_upvotes`、`success`、`rate_limit`、`requests`、`errors`、`quota_total`、`quota_used`、`total`、`collected`、`runs`、`duration`、`human_ai_override` |
| 展示串 | `tools.calls`、`models.calls` 保留原型展示串，用 `varchar(32)`，不做数值运算 |
| 布尔 | 用 `TINYINT(1)`：`materials.starred`、`tools.enabled`、`models.enabled` |
| 时间 | 全部 `datetime`，统一落 naive UTC（`backend/app/core/db.py` 的 `utcnow()`）；DDL 不带 `DEFAULT CURRENT_TIMESTAMP`，也不带 `ON UPDATE` |
| 默认值 | DDL 中没有任何显式列默认值（可空列隐式为 `NULL`，TEXT 列不能设默认值）；模型里的 `default=` 只在 ORM 写入时生效，直连 SQL 插入必须显式给值 |
| 引用完整性 | DDL 中没有任何 `FOREIGN KEY`，由应用层保证：素材写入校验 `platforms.id` 存在，用户角色校验 `roles.role` 存在，批次写入校验渠道在接口目录内且工具已绑定该渠道，预设写入校验 `channels` 里的渠道存在于 `platforms.id`。审核项与素材的来源列（批次、预设、模型、审核项、操作人 id）都是普通整数列，不是外键；预设删除只把 `collect_batches.preset_id` 置空，批次与审核项保留 |
| 建表方式 | 启动时 `Base.metadata.create_all`，不引入 Alembic，无迁移脚本 |

## 2. users

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(64)` | 否 | 无 | 姓名 |
| `email` | `varchar(128)` | 否 | 无 | 登录标识，唯一 |
| `password_hash` | `varchar(255)` | 否 | 无 | 口令只存 `pbkdf2_sha256$迭代次数$salt$digest` 形态哈希（`backend/app/core/security.py`），不落明文 |
| `role` | `varchar(32)` | 否 | 无 | 角色标识，取值见下；应用层校验 `roles.role` 存在 |
| `status` | `varchar(16)` | 否 | 无 | 账号状态；模型默认 `active` |
| `last_login` | `datetime` | 是 | `NULL` | 最后登录时间，naive UTC；15 分钟内视为在线 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |

### 约束与索引

- `PRIMARY KEY (id)`
- `UNIQUE KEY ix_users_email (email)`
- `KEY ix_users_role (role)`
- 无外键、无列默认值。

### 枚举取值

- `status`：`active`、`disabled`（`backend/app/routers/users.py` 的 `STATUS_VALUES`；非 `active` 账号鉴权返回 403）
- `role`：`admin`、`operator`、`editor`、`viewer`（对应 `roles.role`；邀请用户不允许使用 `admin`）

### 初始化数据

`backend/app/seeds/users.py` 幂等写入 1 个超级管理员（`lin.mo@glint.studio`，邮箱域名 `@glint.studio`），初始口令取自环境变量 `SEED_ADMIN_PASSWORD`（代码与文档不写死口令；管理员已存在时不读取该变量，缺失且需要新建管理员时初始化直接报错），库内只存 pbkdf2 哈希；按 `email` 判断是否已存在。其余成员由「添加用户」写入，不在初始化范围内（REQ-002）。口令明文与哈希值不在本文档回显。

## 3. roles

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `role` | `varchar(32)` | 否 | 无 | 主键即角色标识，对应 `/roles/{role}` |
| `label` | `varchar(64)` | 否 | 无 | 角色中文名 |
| `description` | `varchar(255)` | 否 | 无 | 角色说明；`desc` 是 MySQL 保留字，列名用 `description`，出参字段仍为 `desc` |
| `perms` | `json` | 否 | 无 | 权限点字符串数组；模型默认为空数组 |
| `sort_order` | `int(11)` | 否 | 无 | 列表排序；模型默认 0 |

### 约束与索引

- `PRIMARY KEY (role)`
- 无其他索引、无外键、无列默认值。

### 枚举取值

- `role`：`admin`、`operator`、`editor`、`viewer`
- `perms` 元素（7 个权限点，定义在 `backend/app/core/deps.py` 的 `PERM_DEFS`）：`library.view`、`library.write`、`collect.view`、`collect.run`、`batch.view`、`tools.manage`、`users.manage`
- 初始化权限矩阵：`admin` 全部 7 项；`operator` 为 `library.view`、`collect.view`、`collect.run`、`batch.view`、`tools.manage`；`editor` 为 `library.view`、`library.write`、`batch.view`；`viewer` 为 `library.view`、`batch.view`。`admin` 行权限只读，改权限接口返回 403。

### 初始化数据

`backend/app/seeds/users.py` 写入 4 个角色，`sort_order` 依次为 1 至 4，按主键判断是否已存在。

## 4. platforms

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `varchar(32)` | 否 | 无 | 主键，渠道英文标识 |
| `name` | `varchar(64)` | 否 | 无 | 渠道名 |
| `short` | `varchar(8)` | 否 | 无 | 徽标缩写 |
| `color` | `varchar(16)` | 否 | 无 | 主色，形如 `#1b1a22` |
| `tint` | `varchar(16)` | 否 | 无 | 浅底色，形如 `#ececef` |
| `kinds` | `json` | 否 | 无 | 该渠道可采内容类型数组；模型默认为空数组 |
| `status` | `varchar(16)` | 否 | 无 | 接入状态；模型默认 `active` |
| `sort_order` | `int(11)` | 否 | 无 | 列表排序；模型默认 0 |

### 约束与索引

- `PRIMARY KEY (id)`
- 无其他索引、无外键、无列默认值。

### 枚举取值

- `status`：`active`（已接入）、`reserved`（待接入，只保留渠道入口）
- `kinds` 元素：`文章`、`评论`；`reserved` 渠道为空数组
- `id` 初始化取值：`douyin`、`xhs`、`bili`、`weibo`、`wx`、`toutiao`、`zhihu`、`baidu`、`google`

### 初始化数据

`backend/app/seeds/platforms.py` 写入 9 个渠道（抖音、小红书、B 站、微博、公众号、今日头条、知乎、百度、谷歌），`sort_order` 按初始化顺序取 1 至 9，按主键判断是否已存在。`baidu` 与 `google` 为 `status=reserved`、`kinds` 为空数组且不建工具，其余 7 个为 `active`。原型既有的 `youtube`、`ins` 已由 REQ-007 移除；西瓜视频种子已由 REQ-015 移除。

REQ-015 已完成生产清理：备份后事务删除 `platforms.id='xigua'` 与 `tools.id=3`，渠道 10 → 9、工具 7 → 6，服务重启后未补回，其他记录逐行未变。种子初始化本身不会删除已有记录，也不会重排存量 `sort_order`；本次删除由独立事务完成。备份位于 `C:/Users/admin/AppData/Local/Temp/glint-remove-xigua-1215/removed-records.json`；生产清理与 ego 界面实测由本轮执行流程完成，详见 REQ-015。

## 5. tags

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `name` | `varchar(64)` | 否 | 无 | 主键，标签名 |

### 约束与索引

- `PRIMARY KEY (name)`
- 无其他索引、无外键、无列默认值。

### 枚举取值

无枚举，标签名为自由文本。出参 `count` 不落列，由 `/meta/tags` 按 `materials.tags` 实时统计。

### 初始化数据

只建表，不初始化任何数据。库内为空时 `/meta/tags` 只返回素材实际用到的标签。

## 6. materials

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `platform` | `varchar(32)` | 否 | 无 | 渠道标识，取 `platforms.id`；写入时校验渠道存在 |
| `content_type` | `varchar(16)` | 否 | 无 | 内容类型；`type` 是 MySQL 保留字，列名沿用 `content_type`，出参字段仍为 `type` |
| `cover` | `int(11)` | 否 | 无 | 原型封面色块序号，不是图片地址；模型默认 0 |
| `title` | `varchar(512)` | 否 | 无 | 标题 |
| `author` | `varchar(256)` | 是 | `NULL` | 作者 |
| `tags` | `json` | 否 | 无 | 标签字符串数组；模型默认为空数组 |
| `content` | `text` | 是 | 无 | 正文摘录；TEXT 列不能设默认值 |
| `url` | `varchar(1024)` | 是 | `NULL` | 原文链接 |
| `note` | `text` | 是 | 无 | 编辑备注；TEXT 列不能设默认值 |
| `batch` | `varchar(64)` | 是 | `NULL` | 字符串批次号，不是外键 |
| `stats_likes` | `int(11)` | 否 | 无 | 点赞数；模型默认 0 |
| `stats_comments` | `int(11)` | 否 | 无 | 评论数；模型默认 0 |
| `stats_shares` | `int(11)` | 否 | 无 | 转发数；模型默认 0 |
| `collected_at` | `datetime` | 否 | 无 | 采集时间，naive UTC；模型默认当前时间 |
| `starred` | `tinyint(1)` | 否 | 无 | 是否收藏；模型默认 0 |
| `created_at` | `datetime` | 否 | 无 | 入库时间，naive UTC；模型默认当前时间 |
| `review_item_id` | `int(11)` | 是 | `NULL` | 来源审核项 id，唯一（一条素材只来自一个审核项）；手动补录与种子素材为 `NULL`（REQ-013 新增列） |
| `source_batch_id` | `int(11)` | 是 | `NULL` | 来源采集批次 id，不是外键（REQ-013 新增列） |
| `source_preset_id` | `int(11)` | 是 | `NULL` | 来源条件预设 id，不是外键（REQ-013 新增列） |
| `ai_model_id` | `int(11)` | 是 | `NULL` | 初筛模型 id，不是外键（REQ-013 新增列） |
| `ai_model` | `varchar(128)` | 是 | `NULL` | 初筛模型名快照（REQ-013 新增列） |
| `ai_score` | `decimal(4,3)` | 是 | `NULL` | 初筛分数，0 至 1（REQ-013 新增列） |
| `cover_url` | `varchar(512)` | 是 | `NULL` | 封面图地址；与原型色块序号 `cover` 并存（REQ-013 新增列） |
| `ingest_actor_id` | `int(11)` | 是 | `NULL` | 入库操作人 id，不是外键（REQ-013 新增列） |
| `ingest_at` | `datetime` | 是 | `NULL` | 入库时间，naive UTC（REQ-013 新增列） |

### 约束与索引

- `PRIMARY KEY (id)`
- `UNIQUE KEY uq_materials_review_item_id (review_item_id)`
- `KEY ix_materials_platform (platform)`
- `KEY ix_materials_batch (batch)`
- `KEY ix_materials_collected_at (collected_at)`
- `KEY ix_materials_source_batch_id (source_batch_id)`
- 无外键、无列默认值。

### 枚举取值

- `content_type`：`article`、`comment`（`backend/app/routers/materials.py` 的 `TYPE_VALUES`）
- `platform`：`platforms.id`
- `batch`：自由字符串；审核入库写来源批次 id 的字符串形式，测试夹具 `backend/tests/demo_data.py` 里出现过 `b1` 至 `b5` 形态的批次号
- `tags`：字符串数组；关键词与标签筛选在应用层比对，不走 SQL
- 来源列取值：审核入库（`POST /review/items/ingest`）写入 `review_item_id`、`source_batch_id`、`source_preset_id`、`ai_model_id`、`ai_model`、`ai_score`、`ingest_actor_id`、`ingest_at`；手动补录（`POST /materials`）与测试夹具这些列全为 `NULL`，出参 `source` 六个字段对应为 `null`

### 初始化数据

只建表，不初始化任何数据。库内为空时 `/materials` 返回空列表。审核入库的素材由审核流程写入，来源列为空即表示手动补录或测试夹具数据。

### 6.1 material_comments（REQ-030）

启动时由 ORM 新建空表，不改变 `materials.stats_comments`（平台统计）。`id` 自增整数主键，`material_id` 必填外键指向 `materials.id`；`parent_id` 可空整数，空为根楼，非空和 material_id 组成复合外键指向同表 `(material_id,id)` 唯一键。索引 `(material_id,parent_id,id)` 用于按层读取，楼号按根评论的 id 顺序动态计算。未来采集需先写父再写子，禁止循环引用。

`external_id` varchar(128) 平台评论标识，与 material_id 联合唯一；`author` varchar(256)、`likes` int、`published_at` datetime 与 external_id 均可空。`content` text 必填，`collected_at` datetime 默认 UTC 当前时间。无初始数据或采集写入接口。

## 7. tools

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(128)` | 否 | 无 | 工具名；初始化按 `name` 去重，DDL 未建唯一索引 |
| `vendor` | `varchar(128)` | 是 | `NULL` | 供应方 |
| `kind` | `varchar(16)` | 否 | 无 | 工具类型；模型默认 `api`，REQ-008 起固定 `api` |
| `platform` | `varchar(32)` | 是 | `NULL` | 绑定渠道标识；REQ-008 起必须是接口目录内的渠道，不再有 `all` |
| `content_type` | `varchar(16)` | 是 | `NULL` | 采集内容类型；REQ-008 新增列（生产库手工 `ALTER TABLE`），取值见下 |
| `status` | `varchar(16)` | 否 | 无 | 工具状态；模型默认 `ok` |
| `success` | `int(11)` | 否 | 无 | 成功率，整数百分比 0 至 100；模型默认 0 |
| `calls` | `varchar(32)` | 否 | 无 | 调用量展示串；模型默认 `0` |
| `last_run` | `datetime` | 是 | `NULL` | 最近一次运行时间，naive UTC |
| `enabled` | `tinyint(1)` | 否 | 无 | 是否启用；模型默认 1 |
| `note` | `text` | 是 | 无 | 备注；TEXT 列不能设默认值 |
| `config` | `json` | 否 | 无 | 连接配置对象；模型默认为空对象 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |

### 约束与索引

- `PRIMARY KEY (id)`
- `KEY ix_tools_platform (platform)`
- 无唯一约束、无外键、无列默认值。

### 枚举取值

- `kind`：固定 `api`（REQ-008 起工具管理只接关键词列表查询接口，`POST /tools` 传其他值返回 400）
- `status`：`ok`、`warn`、`down`（测试连接时未配置 `TIKHUB_API_KEY` 写 `down`，Key 补齐后恢复 `ok`）
- `platform`：`backend/app/core/search_catalog.py` 的 `CHANNELS` 内的 6 个渠道（抖音、小红书、B 站、微博、公众号、知乎）；绑定时渠道记录不存在返回 404，渠道不在目录内返回 400
- `content_type`：`article`、`comment`，且必须落在该渠道 `platforms.kinds` 映射出的取值内（`search_catalog.CONTENT_TYPES`），否则返回 400
- `config` 键：`baseUrl`、`key`、`keyEnv`、`auth`、`endpoints`、`limit`、`concurrency`、`proxy`。新增或改绑渠道的工具 `endpoints` 只有 `search`，取自接口目录；存量 6 条渠道工具的 `endpoints` 仍带 `detail`、`comment`，改绑渠道后重写为只有 `search` 并丢弃 `searchParams`。渠道工具的 `config.key` 存 `env:TIKHUB_API_KEY` 引用，不落明文。

### 初始化数据

`backend/app/seeds/tools.py` 幂等写入 6 条渠道 TikHub 工具（抖音、小红书、B 站、微博、公众号、知乎；`vendor=TikHub`、`kind=api`、`content_type=article`、`status=ok`、`success=0`、`calls` 为 `0`、`enabled=1`），按 `name` 判断是否已存在；已存在且 `content_type` 为空时补 `article`，不覆盖工具管理里改过的取值。住宅代理池、通用正文抽取器与今日头条工具已由 REQ-008 移除；西瓜视频工具种子已由 REQ-015 移除，不删除生产存量记录。接口地址取自 `backend/app/core/search_catalog.py`，端点事实取自 `doc/tech/tikhub.md`。

## 8. models

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(128)` | 否 | 无 | 模型显示名 |
| `vendor` | `varchar(128)` | 是 | `NULL` | 供应方 |
| `kind` | `varchar(16)` | 否 | 无 | 模型角色；模型默认 `ai-screen` |
| `base_url` | `varchar(255)` | 是 | `NULL` | 接口地址 |
| `api_key` | `text` | 是 | `NULL` | 模型密钥；`key` 是 MySQL 保留字，列名用 `api_key`，出参字段仍为 `key` 并由路由掩码。REQ-005 起存 Fernet 密文（密钥取 `MODEL_KEY_SECRET`），列类型由 `varchar(255)` 改为 `text` |
| `model_name` | `varchar(128)` | 是 | `NULL` | 上游模型名 |
| `status` | `varchar(16)` | 否 | 无 | 模型状态；模型默认 `ok` |
| `success` | `int(11)` | 否 | 无 | 成功率，整数百分比；模型默认 0 |
| `calls` | `varchar(32)` | 否 | 无 | 调用量展示串；模型默认 `0` |
| `last_run` | `datetime` | 是 | `NULL` | 最近一次运行时间，naive UTC |
| `enabled` | `tinyint(1)` | 否 | 无 | 是否为唯一启用模型；模型默认 0 |
| `purpose` | `varchar(255)` | 是 | `NULL` | 用途说明 |
| `system_prompt` | `text` | 是 | 无 | 模型上的历史系统提示词；REQ-022 起不再参与 AI 初筛，字段与出入参保留；TEXT 列不能设默认值 |
| `params` | `json` | 否 | 无 | 调用参数对象；模型默认为空对象 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |

### 约束与索引

- `PRIMARY KEY (id)`
- 无其他索引、无唯一约束、无外键、无列默认值。
- `enabled` 全局唯一由服务端事务保证，不建唯一索引（BUG-006）；停用最后一个启用模型返回 409。
- REQ-010 起删除受限：只剩一个模型或删除的是启用中的模型时返回 409；`cost` 列已从生产库删除（`ALTER TABLE models DROP COLUMN cost`），ORM 不再映射。

### 枚举取值

- `kind`：`ai-screen`、`human-assist`（`backend/app/routers/models.py` 的 `KIND_VALUES`；REQ-006 起不再有 `vector`）
- `status`：`ok`、`offline`、`warn`（`doc/tech/api.md` 第 1 节；REQ-009 起由 `POST /models/{id}/test` 按探测结果回写）
- `params` 键：`temperature`、`maxTokens`（REQ-006 起不再写入 `dimensions`）

### 初始化数据

不参与启动初始化（`backend/app/seeds/` 没有 `models` 模块）。REQ-009 手工写入 1 条记录：`name='MiniMax M4'`、`vendor='OpenRouter'`、`kind='ai-screen'`、`base_url='https://openrouter.ai/api/v1'`、`model_name='minimax/minimax-m4'`、`status='offline'`、`enabled=1`，`api_key` 为 `NULL`，密钥由用户在模型配置抽屉填写后加密落库。REQ-011 再手工写入 2 条记录：`openai/gpt-6.2-astra`（`name='GPT-6.2 Astra'`）与 `deepseek/deepseek-v4-pro-0813`（`name='DeepSeek V4 Pro 0813'`），`vendor='OpenRouter'`、`kind='ai-screen'`、`base_url='https://openrouter.ai/api/v1'`、`purpose='AI 初筛'`、`enabled=0`，`api_key` 密文与 `minimax/minimax-m4` 记录一致；库内已无 `openai/gpt-5.2` 记录。

## 9. api_keys

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(128)` | 否 | 无 | Key 名称 |
| `key_prefix` | `varchar(32)` | 否 | 无 | 明文前缀加 4 位，用于列表掩码展示；模型默认空串 |
| `key_hash` | `varchar(64)` | 否 | 无 | 明文的 SHA-256 十六进制摘要，唯一；明文不落库 |
| `owner` | `varchar(64)` | 是 | `NULL` | 归属人 |
| `status` | `varchar(16)` | 否 | 无 | Key 状态；模型默认 `active` |
| `rate_limit` | `int(11)` | 否 | 无 | 限流，单位次每分钟；模型默认 60 |
| `scope` | `json` | 否 | 无 | 授权 scope 字符串数组；模型默认为空数组 |
| `requests` | `int(11)` | 否 | 无 | 累计请求数；模型默认 0 |
| `errors` | `int(11)` | 否 | 无 | 累计错误数；模型默认 0 |
| `quota_total` | `int(11)` | 否 | 无 | 配额总量；模型默认 0 |
| `quota_used` | `int(11)` | 否 | 无 | 已用配额；模型默认 0 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |
| `last_used` | `datetime` | 是 | `NULL` | 最近一次调用时间，naive UTC |

### 约束与索引

- `PRIMARY KEY (id)`
- `UNIQUE KEY ix_api_keys_key_hash (key_hash)`
- 无其他索引、无外键、无列默认值。

### 枚举取值

- `status`：`active`、`revoked`（`doc/tech/api.md` 第 1 节；鉴权只放行 `active`）
- `scope` 元素：`materials.read`、`materials.count`、`materials.write`、`batches.read`（`backend/app/routers/api_keys.py` 的 `SCOPES`）

### 初始化数据

只建表，不初始化任何数据。库内为空时 `/api-keys` 返回空列表。明文 Key 只在创建与轮换时返回一次，库内只存前缀与 SHA-256 摘要。

## 10. collect_batches

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(128)` | 否 | 无 | 批次名；未传时按 `{渠道名} · {关键词}` 生成，截断到 128 |
| `platform` | `varchar(32)` | 否 | 无 | 渠道标识，取接口目录 `CHANNELS` 内的 6 个渠道之一 |
| `content_type` | `varchar(16)` | 否 | 无 | 采集内容类型，取自所选工具的 `tools.content_type`；接口不接受客户端传入（REQ-008 R8） |
| `tool_id` | `int(11)` | 是 | `NULL` | 所选工具 id，不是外键 |
| `tool_name` | `varchar(128)` | 否 | 无 | 下单时的工具名快照 |
| `endpoint` | `varchar(255)` | 否 | 无 | 下单时的关键词列表查询接口地址快照，取自接口目录 |
| `mode` | `varchar(16)` | 否 | 无 | 采集方式；模型默认 `api` |
| `status` | `varchar(16)` | 否 | 无 | 批次状态；模型默认 `running`（REQ-013 起建好即在后台线程采集） |
| `total` | `int(11)` | 否 | 无 | 计划采集条数，对应入参 `limit`；模型默认 0 |
| `collected` | `int(11)` | 否 | 无 | 已落库审核项条数，由采集线程回写；模型默认 0 |
| `conds` | `json` | 否 | 无 | 校验规范化后的查询条件对象；模型默认为空对象 |
| `ai_model` | `varchar(128)` | 是 | `NULL` | 下单时全局唯一启用模型的显示名；无启用模型为 `NULL` |
| `owner` | `varchar(64)` | 否 | 无 | 创建人姓名 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |
| `preset_id` | `int(11)` | 是 | `NULL` | 来源条件预设 id，不是外键；预设删除后置空（REQ-013 新增列） |
| `filters` | `json` | 否 | 无 | 预设带入的后置筛选条件（点赞、播放、赞同下限与「近 N 天」），采集端过滤；模型默认为空对象（REQ-013 新增列） |
| `prompt_version` | `varchar(32)` | 是 | `NULL` | 本批次初筛提示词版本 `p-` 加 8 位摘要，采集开始时写入（REQ-013 新增列） |
| `ai_model_id` | `int(11)` | 是 | `NULL` | 初筛模型 id，不是外键（REQ-013 新增列） |
| `started_at` | `datetime` | 是 | `NULL` | 开始采集时间，naive UTC；落库即写（REQ-013 新增列） |
| `finished_at` | `datetime` | 是 | `NULL` | 结单时间，naive UTC；暂停不结单（REQ-013 新增列） |
| `duration` | `int(11)` | 是 | `NULL` | 耗时，单位秒；结单时回写（REQ-013 新增列） |
| `error` | `varchar(255)` | 是 | `NULL` | 失败或中断原因（REQ-013 新增列） |

### 约束与索引

- `PRIMARY KEY (id)`
- `KEY ix_collect_batches_preset_id (preset_id)`
- 无唯一约束、无外键、无列默认值。

### 枚举取值

- `content_type`：`article`、`comment`
- `mode`：只允许 `api`，其他值返回 400
- `status`：`running`、`paused`、`done`、`partial_done`、`failed`；新建即 `running`，暂停为 `paused`，正常采完为 `done`，采集中断但已有审核项为 `partial_done`，一条没采到为 `failed`（REQ-013）
- `conds` 键：统一条件 `keyword`、`sort`、`publishTime`、`contentType`、`duration`、`pageSize`；渠道接口不支持的条件不入库，传入即报错
- `filters` 键：预设 `filters` 的键 `keyword`、`publish`、`likes`、`views`、`upvotes`、`zone`、`notes` 原样带入；其中 `likes`、`views`、`upvotes` 与「近 N 天」在采集端过滤，关键词同时写入 `conds.keyword`；REQ-025 起预设的第 8 键 `limit` 不带入本列，只作为批次 `total` 上限

### 初始化数据

只建表，不初始化任何数据。批次由 `POST /collect/batches` 与 `POST /presets/{id}/run` 写入，采集线程在批次启动时补写子任务与审核项。

## 11. collect_presets

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(64)` | 否 | 无 | 预设名称，去空格后 1–64 字 |
| `icon` | `varchar(32)` | 否 | 无 | 图标名；模型默认 `filter` |
| `color` | `varchar(16)` | 否 | 无 | 主题色，形如 `#3b82f6`；模型默认 `#3b82f6` |
| `scope` | `varchar(16)` | 否 | 无 | 采集范围；模型默认 `article` |
| `channels` | `json` | 否 | 无 | 渠道 id 数组，元素必须存在于 `platforms.id`，接口写入时去重；模型默认为空数组 |
| `description` | `varchar(255)` | 是 | `NULL` | 预设说明；`desc` 是 MySQL 保留字，列名用 `description`，出参字段仍为 `desc` |
| `filters` | `json` | 否 | 无 | 筛选条件对象，只存保存时显式传入的键；出参字段仍为 `filter`；模型默认为空对象；REQ-025 起增加第 8 键 `limit`（每次采集条数），不改列类型、不迁移历史数据 |
| `author` | `varchar(64)` | 否 | 无 | 创建人姓名 |
| `runs` | `int(11)` | 否 | 无 | 执行次数；模型默认 0，只有成功启动至少一个批次才 +1 |
| `created_by` | `int(11)` | 是 | `NULL` | 创建人用户 id，不是外键 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |

### 约束与索引

- `PRIMARY KEY (id)`
- `KEY ix_collect_presets_created_at (created_at)`
- `KEY ix_collect_presets_created_by (created_by)`
- 无唯一约束、无外键、无列默认值。

### 枚举取值

- `scope`：`article`、`comment`
- `channels` 元素：`platforms.id`；接口校验必须存在，不存在返回 400
- `filters` 键：`keyword`、`publish`、`zone`、`notes`（文本，去空格后为空不落库）与 `likes`、`views`、`upvotes`（非负整数，非法值返回 400）；REQ-025 起另有 `limit`（每次采集条数，1–200 的整数，新建落 20，非法值返回 400，历史预设可没有该键）
- `icon`、`color`：前端在预设页的可选图标与色值里选，后端不限制取值

### 初始化数据

只建表，不初始化任何数据。预设由条件预设页新建或修改。

## 12. collect_jobs

BUG-007（2026-12-16）：主代理已执行生产 DDL，新增可空 diagnostics JSON 列；历史记录保持 SQL NULL，其余既有列不变。执行事实依据主执行流程 `Temp/glint-bug007-1216/verification-notes.md` 中主代理的实际工具输出。

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `batch_id` | `int(11)` | 否 | 无 | 所属批次 id，不是外键 |
| `channel` | `varchar(32)` | 否 | 无 | 渠道标识 |
| `status` | `varchar(16)` | 否 | 无 | 子任务状态；模型默认 `pending` |
| `total` | `int(11)` | 否 | 无 | 累计进入过滤/去重/新增处理的条目次数，不是批次上限，也不是整页解析数；模型默认 0 |
| `collected` | `int(11)` | 否 | 无 | 已落库审核项条数；模型默认 0 |
| `error` | `varchar(255)` | 是 | `NULL` | 失败或中断原因 |
| `diagnostics` | `json` | 是 | `NULL` | BUG-007 已迁移：版本、预算快照、原因、累计计数、关键词明细与续采检查点；旧行保持 SQL NULL，不补写历史原因 |
| `started_at` | `datetime` | 是 | `NULL` | 开始时间，naive UTC |
| `finished_at` | `datetime` | 是 | `NULL` | 结束时间，naive UTC |
| `created_at` | `datetime` | 否 | 无 | 创建时间，naive UTC；模型默认当前时间 |

### 约束与索引

- `PRIMARY KEY (id)`
- `UNIQUE KEY uq_collect_jobs_batch_channel (batch_id, channel)`
- `KEY ix_collect_jobs_batch_id (batch_id)`
- 无外键、无列默认值。

### 枚举取值

- `status`：`pending`（落库初始）、`running`、`done`、`partial_done`、`failed`、`paused`；BUG-007 起结单与批次状态一致，暂停子任务为 paused，不写 `finished_at`。存量状态不回填。
- `diagnostics` 顶层：`version`、`pageLimit`、`completeHistory`、`stopReason`、`targetReached`、`counts`、`keywords`；counts 为请求页数、解析数、处理数、过滤数、去重数、新增数，具体字段与口径见 `doc/tech/api.md`「采集诊断」。
- `keywords[]` 额外存内部 `state`（关键词及下一次请求分页参数）、`seenCursors`（已完成页的分页位置）及失败时的截断 `error`；这些内部字段不进入 API 诊断出参。不保存上游原始响应或鉴权头。
- ORM 使用通用 `JSON(none_as_null=True)`；旧记录为 SQL NULL，不自动设空对象，不推算历史原因。每次更新替换 JSON 对象，保证 SQLAlchemy 检测到嵌套计数变化。

### BUG-007 迁移记录（已执行，2026-12-16）

```sql
ALTER TABLE `collect_jobs` ADD COLUMN `diagnostics` JSON NULL;
```

- 主代理先只读核对生产无 running 批次、批次 4 为 done/500/104/error=NULL，且 diagnostics 列不存在；停止旧服务后，将 collect_jobs 全部 4 条记录、旧 DDL 与批次 4 备份至 `C:/Users/admin/AppData/Local/Temp/glint-bug007-1216/jobs-before-migration.json`，完成备份可读校验后执行所列 DDL。此处只登记既有执行事实，不读取备份正文或重复迁移。
- 迁移成功，4 条旧 jobs 除新增 diagnostics=NULL 外逐行不变，批次 4 全字段不变；没有历史数据回填。MySQL 8.0.17 不使用 `ADD COLUMN IF NOT EXISTS`；`Base.metadata.create_all` 不会为既有表补列。
- 主代理重启端口 8000 成功，当时新服务命令标识 `vhwjxbdlei`、进程 15440；生产批次列表与批次 4 详情正常显示 104/500、历史无停止原因及累计处理 139 次（非目标数）。未重跑批次 4、未提高默认 20 页预算、未调用收费上游或 LLM；新任务诊断写入与分页继续由隔离自动测试验证，未新建生产验证批次。
- 不执行自动回滚或删除列。若上线回退，先回退代码，可保留此可空列，避免丢失已积累的新诊断。

### 初始化数据

只建表，不初始化任何数据。子任务由采集线程在批次启动时写入，每批次每渠道一条。

## 13. review_items

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `batch_id` | `int(11)` | 否 | 无 | 来源批次 id，不是外键 |
| `preset_id` | `int(11)` | 是 | `NULL` | 来源预设 id，不是外键；预设删除后保留 |
| `platform` | `varchar(32)` | 否 | 无 | 渠道标识 |
| `content_type` | `varchar(16)` | 否 | 无 | 采集内容类型，取自批次的 `content_type` |
| `title` | `varchar(512)` | 否 | 无 | 标题 |
| `author` | `varchar(256)` | 是 | `NULL` | 作者 |
| `cover_url` | `varchar(512)` | 是 | `NULL` | 封面图地址 |
| `content` | `text` | 是 | 无 | 正文摘录；TEXT 列不能设默认值 |
| `url` | `varchar(1024)` | 否 | 无 | 原文链接 |
| `url_hash` | `varchar(40)` | 否 | 无 | 链接的 SHA-1 摘要，同平台去重用（`backend/app/core/collector.py`） |
| `stats_likes` | `int(11)` | 否 | 无 | 点赞数；模型默认 0 |
| `stats_comments` | `int(11)` | 否 | 无 | 评论数；模型默认 0 |
| `stats_shares` | `int(11)` | 否 | 无 | 转发数；模型默认 0 |
| `stats_views` | `int(11)` | 否 | 无 | 播放数；模型默认 0 |
| `stats_upvotes` | `int(11)` | 否 | 无 | 赞同数；模型默认 0 |
| `publish_at` | `datetime` | 是 | `NULL` | 发布时间，naive UTC |
| `ai_status` | `varchar(16)` | 否 | 无 | AI 初筛结论；模型默认 `pending` |
| `ai_score` | `decimal(4,3)` | 是 | `NULL` | 初筛分数，0 至 1 |
| `ai_reason` | `text` | 是 | 无 | 初筛理由或失败原因；TEXT 列不能设默认值 |
| `ai_suggested_tags` | `json` | 否 | 无 | AI 建议标签数组；模型默认为空数组 |
| `ai_model_id` | `int(11)` | 是 | `NULL` | 初筛模型 id，不是外键 |
| `ai_model_snap` | `json` | 是 | `NULL` | 初筛时的模型与提示词快照；模型不可用时为 `NULL` |
| `ai_run_at` | `datetime` | 是 | `NULL` | 初筛或重跑时间，naive UTC |
| `ai_override_reason` | `text` | 是 | 无 | 人工改判 AI 结论的原因；TEXT 列不能设默认值 |
| `ai_override_at` | `datetime` | 是 | `NULL` | 人工改判时间，naive UTC |
| `human_status` | `varchar(16)` | 否 | 无 | 人工复筛结论；模型默认 `pending` |
| `human_tags` | `json` | 否 | 无 | 人工标签数组；模型默认为空数组 |
| `human_note` | `text` | 是 | 无 | 人工备注；TEXT 列不能设默认值 |
| `human_actor_id` | `int(11)` | 是 | `NULL` | 复筛操作人 id，不是外键 |
| `human_run_at` | `datetime` | 是 | `NULL` | 复筛时间，naive UTC |
| `human_ai_override` | `int(11)` | 否 | 无 | 是否覆盖了 AI 结论，0 否 1 是；模型默认 0 |
| `final_status` | `varchar(16)` | 否 | 无 | 最终状态；模型默认 `queued` |
| `dedup_hit_id` | `int(11)` | 是 | `NULL` | 去重命中的记录 id；当前采集端命中去重直接跳过，不写此列 |
| `dedup_hit_type` | `varchar(16)` | 是 | `NULL` | 去重命中的记录类型；当前不写 |
| `created_at` | `datetime` | 否 | 无 | 落库时间，naive UTC；模型默认当前时间 |
| `updated_at` | `datetime` | 否 | 无 | 更新时间，naive UTC；模型默认当前时间，ORM 写入时刷新 |

### 约束与索引

- `PRIMARY KEY (id)`
- `UNIQUE KEY uq_review_platform_url (platform, url_hash)`
- `KEY ix_review_items_batch_id (batch_id)`
- `KEY ix_review_items_ai_status (ai_status)`
- `KEY ix_review_items_human_status (human_status)`
- `KEY ix_review_items_created_at (created_at)`
- `KEY ix_review_items_preset_id (preset_id)`
- 无外键、无列默认值。

### 枚举取值

- `content_type`：`article`、`comment`
- `ai_status`：`pending`（落库初始）、`pass`、`fail`、`timeout`（模型不可用、调用失败、超时、返回不是 JSON 或输出不是 JSON）
- `human_status`：`pending`、`ok`、`drop`
- `final_status`：`queued`、`in_review`、`dropped`、`library`；人工复筛写 `ok` 时为 `in_review`、`drop` 时为 `dropped`、`pending` 时回 `queued`，入库后为 `library` 且不可再改
- `human_ai_override`：`0`、`1`；人工复筛标记 `ok` 且 `ai_status` 不是 `pass`，或人工改判 AI 结论时置 1
- `ai_model_snap` 键：`model`、`provider`、`model_version`、`prompt_version`、`prompt_snapshot`、`params`
- `dedup_hit_type`：列保留，当前不写入取值

### 初始化数据

只建表，不初始化任何数据。审核项由采集线程按批次的统一查询条件拉取后写入；同平台同链接已存在（命中本表唯一键或 `materials`）时直接跳过，不写审核项。

## 14. screen_settings

AI 初筛全局系统提示词的配置表（REQ-022 新建），全表只保留一行，与启用模型解耦。

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int(11)` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `system_prompt` | `text` | 是 | `NULL` | AI 初筛系统提示词；`NULL` 或空白表示使用内置提示词 |

### 约束与索引

- `PRIMARY KEY (id)`；无其他索引、无唯一约束、无外键、无列默认值。
- 单行由服务端保证（`screen_prompt_row()` 取 `id` 最小的一行），不建唯一索引。

### 初始化数据

只建表，不初始化任何数据。未配置或保存为空白时，初筛回落 `backend/app/core/screening.py` 的内置五类规则提示词；保存内容超过 `MAX_PROMPT_CHARS`（16000 字）时接口返回 400 且不写入。

### 生产 DDL 复核（2026-12-18）

`SHOW CREATE TABLE screen_settings`：`id int(11) NOT NULL AUTO_INCREMENT`、`system_prompt text`、`PRIMARY KEY (id)`、`ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci`；表中 0 行。

## 15. 初始化数据策略

启动链路：`backend/app/main.py` 的 lifespan 先执行 `Base.metadata.create_all(bind=engine)` 建表，再调用 `backend/app/seed.py` 的 `run_seed(db)`。`run_seed()` 只按顺序调用 `users`、`platforms`、`tools` 三个 seed 模块并统一提交，全部幂等，已存在的记录跳过。

| 表 | 初始化内容 |
|----|------------|
| `roles` | 4 个角色及各自的 `perms` 权限点 |
| `users` | 1 个超级管理员，密码只存 pbkdf2 哈希 |
| `platforms` | 9 个渠道；百度与谷歌 `status=reserved`、不建工具 |
| `tools` | 6 条渠道 TikHub 工具，各绑定渠道与采集内容类型 `article` |
| `materials` | 只建表，不初始化任何数据 |
| `tags` | 只建表，不初始化任何数据 |
| `models` | 不参与启动初始化；REQ-009 手工写入 1 条 `minimax/minimax-m4`，密钥待填 |
| `api_keys` | 只建表，不初始化任何数据 |
| `collect_batches` | 只建表，不初始化任何数据 |
| `collect_presets` | 只建表，不初始化任何数据 |
| `collect_jobs` | 只建表，不初始化任何数据 |
| `review_items` | 只建表，不初始化任何数据 |
| `screen_settings` | 只建表，不初始化任何数据；未配置或空白时初筛回落内置提示词 |
| `keyword_categories` | 不参与启动初始化；2026-12-28 手工导入「医美选题词库(1).xlsx」的分类树（方向 / 分类 /「·」子分类三级），启动不重导、不清空 |
| `keywords` | 不参与启动初始化；2026-12-28 同一份词库导入关键词，全部挂在末级分类，启动不重导、不清空 |

素材、标签、模型、API Key 的 mock 初始化模块已从 `backend/app/seeds/` 删除；测试用的夹具数据（含权限类用例需要的 3 个非超管成员）集中在 `backend/tests/demo_data.py`，只进测试库，不进生产库。REQ-013 在生产库留有联调实测数据（预设、批次、子任务、审核项、入库素材），按需清理即可，本文件不记录行数与自增位点。

关键词库导入（2026-12-28）：只读「医美选题词库(1).xlsx」的「关键词库」工作表，按「方向 → 分类（「·」拆成父/子分类）→ 关键词」写入；词型忽略，另一张「查询条件&筛选方式」工作表不导入。导入由一次性脚本直接写库，单事务、幂等（同父同名分类复用、同分类下相同关键词跳过），脚本不入仓库；行数与自增位点按本节惯例不记录，映射与复验结果见 `doc/requirements/REQ-033.md` 的「词库数据导入」。

## 16. 与生产蓝图的差异

对照 `GLINT_ARCHITECTURE.md` 第二章。

| 项 | 蓝图 | 首期落地 |
|----|------|----------|
| 未落地表 | `permissions`、`role_permissions`、`material_tags`、`open_api_scopes`、`audit_logs` | 均未建表；`review_items`、`collect_jobs`、`collect_presets` 已由 REQ-013 建表，审计相关接口仍未实现 |
| `collect_batches` 结构 | 索引 `status`、`preset_id`、`ai_model_id`、`prompt_version`、`created_at`；批次下按渠道拆 `collect_jobs` | 只有 `preset_id` 索引；已建 `collect_jobs`（每批次每渠道一条），`ai_model` 与 `prompt_version` 为文本快照列，另存 `tool_id`、`tool_name`、`endpoint` 三个下单快照（REQ-008、REQ-013） |
| `collect_jobs` 索引 | 索引 `batch_id`、`status` | `batch_id` 索引加 `(batch_id, channel)` 唯一键，无 `status` 索引 |
| `review_items` 索引 | 索引 `batch_id`、`preset_id`、`ai_status`、`human_status`、`created_at` | 与蓝图一致，另加 `(platform, url_hash)` 唯一键做同平台同链接去重 |
| 用户唯一键 | `users.username` 唯一 | `users.email` 唯一（`ix_users_email`） |
| 权限模型 | `permissions` 加 `role_permissions` 多对多，7 个 codename | 权限点存 `roles.perms` JSON 数组，定义在 `backend/app/core/deps.py` 的 `PERM_DEFS` |
| 工具、模型、Key | `llm_models`、`open_api_keys`；2.1 未给采集工具单列表 | `models` 对应 `llm_models`，`api_keys` 对应 `open_api_keys`，`tools` 为首期按原型工具页新增 |
| `materials` 关联字段 | `review_item_id`、`source_batch_id`、`source_preset_id`、`ai_model_id`、`ai_score`、`inok_actor_id`、`inok_at` | REQ-013 已落地；入库人与入库时间列名用 `ingest_actor_id`、`ingest_at`，另加 `ai_model` 文本快照列 |
| `materials` 封面 | `cover_url varchar(512)` | `cover int`（原型色块序号）与 `cover_url varchar(512)` 并存 |
| `materials` 标签 | `material_tags` 关联表 | `materials.tags` JSON 数组 |
| `materials` 批次 | `source_batch_id` 外键 | `batch varchar(64)` 字符串批次号与 `source_batch_id int` 来源列并存 |
| `materials` 索引与唯一键 | `(platform, content_type)` 联合索引、`url_unique (platform, url(500))` | `platform`、`batch`、`collected_at`、`source_batch_id` 四个单列索引加 `review_item_id` 唯一键，无 `(platform, content_type)` 联合索引与链接唯一键 |
| `materials` 字段类型 | `id BIGINT`、`content MEDIUMTEXT` | `id int(11)`、`content text` |
| `roles` 结构 | 只给表名 | 主键即角色标识 `role`，无自增 id |

## 17. 维护约定

- 改动 `backend/app/models/` 下的模型后必须同步本文件，并用 `SHOW CREATE TABLE` 复核字段、默认值与索引。
- 字段类型、默认值、约束与索引以 DDL 为准，模型只补充语义；DDL 里没有的约束不要写进本文件。
- 本文件不记录行数与自增位点，不写入任何密钥明文、哈希值或连接串。
- 新增或修改枚举取值时同步 `doc/tech/api.md` 第 1 节「状态枚举」。
- 文档一致性校验：`& "c:\Users\admin\.trae-cn\skills\doc-first-dev\scripts\check-docs.ps1"`。

## 18. keyword_categories（REQ-033 新建）

关键词分类树表（`backend/app/models/keyword.py` 的 `KeywordCategory`）。2026-12-28 重启生产 8000 后由 `create_all` 建表，字段、约束与索引已按生产 `SHOW CREATE TABLE` 复核；表引擎与字符集为 `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci`。

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `name` | `varchar(30)` | 否 | 无 | 分类名称，接口去首尾空白后非空，上限 30 字 |
| `parent_id` | `int` | 是 | `NULL` | 父分类 id；`NULL` 表示顶级分类，自引用成多级树 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，模型 `default=utcnow`，落 naive UTC |

### 约束与索引

- 唯一约束 `uq_keyword_categories_parent_name` 覆盖 `(parent_id, name)`：同一父分类下名称唯一。
- 普通索引 `ix_keyword_categories_parent_id` 覆盖 `parent_id`；无外键。
- 父分类存在性、不能挂到自己或自己的下级（有下级分类时拒绝删除）由 `backend/app/routers/keywords.py` 在应用层校验。

### 初始化数据

只建表，不初始化任何数据。

## 19. keywords（REQ-033 新建）

关键词条目表（`backend/app/models/keyword.py` 的 `Keyword`），条目只有关键词与所属分类。2026-12-28 重启生产 8000 后由 `create_all` 建表，字段、约束与索引已按生产 `SHOW CREATE TABLE` 复核；表引擎与字符集为 `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci`。

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `keyword` | `varchar(50)` | 否 | 无 | 关键词，接口去首尾空白后非空，上限 50 字 |
| `category_id` | `int` | 否 | 无 | 所属分类 id，指向 `keyword_categories.id`，无外键 |
| `created_at` | `datetime` | 否 | 无 | 创建时间，模型 `default=utcnow`，落 naive UTC |

### 约束与索引

- 唯一约束 `uq_keywords_category_keyword` 覆盖 `(category_id, keyword)`：同一分类下关键词唯一，不同分类可同名。
- 普通索引 `ix_keywords_category_id` 覆盖 `category_id`；无外键。
- 分类存在性由应用层校验；删除分类时若仍有属于该分类的关键词则拒绝删除。

### 初始化数据

只建表，不初始化任何数据。

## 20. tool_call_logs（REQ-036 新建）

工具接口调用日志表（`backend/app/models/tool_call_log.py` 的 `ToolCallLog`），每次调用记一条，成功与失败都记。2026-12-30 重启生产 8000 后由 `create_all` 建表，字段与索引已按运行库反射复核；引擎与字符集未单独用 `SHOW CREATE TABLE` 复核，沿用库默认。

### 字段

| 字段 | 类型 | 可空 | 默认值 | 说明 |
|------|------|------|--------|------|
| `id` | `int` | 否 | 无 | 主键，`AUTO_INCREMENT` |
| `created_at` | `datetime` | 否 | 无 | 调用时间，模型 `default=utcnow`，落 naive UTC |
| `source` | `varchar(16)` | 否 | 无 | `xhs_custom`（第三方小红书网关）/ `tikhub` |
| `action` | `varchar(16)` | 否 | 无 | `search` / `detail` / `probe` / `collect` |
| `target` | `varchar(255)` | 否 | 无 | 接口路径，不含域名与查询串 |
| `request` | `varchar(500)` | 是 | `NULL` | 请求摘要（关键词与页码、`note_id`、探测入参名、采集参数紧凑 JSON），写入时截断到 500 字；不含凭据与 `xsec_token` |
| `ok` | `tinyint(1)` | 否 | 无 | 是否成功 |
| `http_status` | `int` | 是 | `NULL` | 上游 HTTP 状态码；网络异常为空 |
| `upstream_code` | `varchar(64)` | 是 | `NULL` | 上游业务 code，取不到为空 |
| `message` | `text` | 是 | `NULL` | 本系统日志信息：成功为结果摘要，失败为映射后的原因 |
| `upstream_error` | `text` | 是 | `NULL` | 上游具体报错：响应体片段或网络异常文本，写入时截断到 500 字 |
| `duration_ms` | `int` | 是 | `NULL` | 耗时毫秒 |

### 约束与索引

- 普通索引 `ix_tool_call_logs_source` 覆盖 `source`；无唯一约束、无外键。
- 保留策略由 `backend/app/core/call_log.py` 在写入时执行：新增后若总行数超过 `KEEP = 2000`，删除 id 小于第 2000 条最新记录 id 的全部旧行；不提供手动清空接口。
- 写日志使用独立会话，异常全部吞掉并只打服务日志，不影响采集、探测与测试连接。

### 初始化数据

只建表，不初始化任何数据。
