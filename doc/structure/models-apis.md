# GLINT 拾光采集台 模块文件清单

REQ-001：开放 API Key 列表为五列，配额与限流仅从列表移除。

REQ-031 二期：`assets/js/models_apis.js` 使用 modelStageCard 管理初筛和爆款拆解模型及各自系统提示词；`backend/app/models/model.py` load_breakdown_setting 提供配置；`backend/app/routers/models.py` 独立读写，`backend/tests/test_models.py` 验证切换和删除限制。

REQ-031：`assets/js/models_apis.js` 的 API_SCOPES 提示 materials.write 对应 POST /open/v1/viral/import，可能计费。

模块：模型管理与开放 API（models-apis）
最后核对时间：2026-12-18

| 路径 | 职责 | 关键方法 | 关键词 | 关联 ID |
|------|------|----------|--------|---------|
| `assets/js/models_apis.js` | 模型配置、连接测试（按服务端探测结果提示）、删除模型（卡片入口与删除限制弹框）、独立的 AI 初筛系统提示词配置块（读取、编辑、保存、恢复默认，与切换模型互不影响；模型卡片与配置抽屉不再展示 System Prompt）、开放 API 与 Key 管理，数据读接口 | `loadModels()` `mergeModel()` `modelsView()` `modelCard()` `modelConfigDrawer()` `modelFormFields()` `modelBody()` `newModelModal()` `confirmDeleteModel()` `deleteModelFlow()` `modelDeleteBlockReason()` `modelDeleteBlockedModal()` `screenPromptCard()` `H['model-test']` `H['model-delete']` `H` 的 `save-screen-prompt` / `reset-screen-prompt` / `confirm-reset-screen-prompt` `INPUT_HANDLERS['sp-text']` `loadApis()` `mergeApiKey()` `apisView()` `newApiKeyModal()` `plainKeyModal()` `CHANGE_HANDLERS['model-enabled']` | 模型、Key、测试连接、系统提示词、开放接口 | BUG-006、REQ-001、REQ-004、REQ-005、REQ-006、REQ-009、REQ-010、REQ-022 |
