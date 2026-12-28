/* =========================================================
   GLINT · 模型管理 / 开放 API 管理
   ========================================================= */

const MODEL_KIND = {
  'ai-screen':   { label: 'AI 初筛',       icon: 'spark' },
  'human-assist':{ label: '人工复筛辅助',   icon: 'edit' }
};

const API_SCOPES = [
  { key: 'materials.read',  label: '读取素材库',   hint: 'GET /open/v1/materials*' },
  { key: 'materials.count', label: '统计素材数量', hint: 'GET /open/v1/materials/count' },
  { key: 'materials.write', label: '导入爆款（可能计费）', hint: 'POST /open/v1/viral/import' },
  { key: 'batches.read',    label: '读取采集批次', hint: '暂无对应接口' }
];

/* calls 是展示串（如 12.8k、—），汇总时换算成数字 */
function parseCalls(v) {
  if (typeof v === 'number') return v;
  const s = String(v == null ? '' : v).trim().toLowerCase();
  const n = parseFloat(s.replace(/,/g, ''));
  if (isNaN(n)) return 0;
  return s.endsWith('k') ? n * 1000 : n;
}

/* ---------------- 模型管理 ---------------- */
async function loadModels() {
  const [models, prompt, breakdown] = await Promise.all([
    API.get('/models'), API.get('/models/screen-prompt'), API.get('/models/breakdown-setting')
  ]);
  state.breakdownSetting = breakdown;
  state.breakdownPromptDraft = null;
  state.models = models || [];
  state.screenPrompt = prompt || null;
  state.screenPromptDraft = null;
  state.modelsLoaded = true;
}
ROUTE_LOADERS.models = loadModels;

function mergeModel(updated) {
  if (!updated || updated.id == null) return;
  const i = state.models.findIndex((x) => String(x.id) === String(updated.id));
  if (i >= 0) state.models[i] = updated;
}

/* @doc REQ-022 / REQ-031：按环节切换模型，提示词独立保存。 */
function modelStageCard(stage) {
  const screen = stage === 'screen';
  const label = screen ? 'AI 初筛' : '爆款拆解';
  const p = screen ? state.screenPrompt : state.breakdownSetting;
  if (!p) return '';
  const selected = screen ? state.models.find(m => m.enabled)?.id : p.modelId;
  const options = state.models.map(m => `<option value="${m.id}" ${selected === m.id ? 'selected' : ''}>${esc(m.name)} · #${m.id}</option>`).join('');
  const text = (screen ? state.screenPromptDraft : state.breakdownPromptDraft) ?? p.systemPrompt;
  const stateText = p.isDefault ? '当前使用默认提示词' : '当前使用自定义提示词';
  return `<section class="card" style="margin-bottom:16px">
    <div class="card-head"><h3>${label}</h3><span class="more">${screen ? '采集审核时使用' : '开始拆解和生成 AI 总结时使用'}</span></div>
    <div style="padding:14px 18px 18px">
      <div class="field" style="margin-bottom:12px">
        <label for="${stage}-model">${label}模型 · 选择后立即生效</label>
        <select class="select" id="${stage}-model" data-change="stage-model" data-stage="${stage}">
          <option value="" ${screen ? 'disabled' : ''} ${selected == null ? 'selected' : ''}>未选择模型</option>${options}
        </select>
      </div>
      <div class="field"><label for="${screen ? 'sp' : 'bp'}-text">${label}系统提示词</label>
      <textarea class="textarea" id="${screen ? 'sp' : 'bp'}-text" rows="8" style="width:100%">${esc(text)}</textarea></div>
      <div style="display:flex;align-items:center;gap:10px;margin-top:10px">
        <span class="hint">版本 <code>${esc(p.promptVersion || '')}</code> · ${stateText}</span>
        <button class="btn btn-sm btn-ghost" data-act="reset-${stage}-prompt" style="margin-left:auto">恢复默认</button>
        <button class="btn btn-sm btn-terra" data-act="save-${stage}-prompt">保存提示词</button>
      </div>
    </div>
  </section>`;
}

function resetStagePrompt(stage) {
  const label = stage === 'screen' ? 'AI 初筛' : '爆款拆解';
  openModal(modalShell('恢复默认提示词', `恢复后${label}改用内置提示词`,
    `<p style="margin:0;color:var(--ink-2)">该环节的自定义提示词会被清除，且不可恢复。</p>`,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="confirm-reset-${stage}-prompt">恢复默认</button>`));
}

async function saveStagePrompt(stage, reset = false) {
  const screen = stage === 'screen';
  const box = $(screen ? '#sp-text' : '#bp-text');
  if (!box) return;
  const systemPrompt = reset ? '' : box.value;
  try {
    const updated = await API.put(screen ? '/models/screen-prompt' : '/models/breakdown-setting', { systemPrompt });
    if (screen) state.screenPrompt = updated;
    else state.breakdownSetting = updated;
    state[`${stage}PromptDraft`] = null;
    if (reset) closeModal();
    renderPage();
    toast(systemPrompt.trim() ? '系统提示词已保存' : '已恢复默认提示词');
  } catch (e) {
    /* 错误提示已由接口层统一处理 */
  }
}

function modelsView() {
  const list = state.models;
  const totalCalls = list.reduce((s, m) => s + parseCalls(m.calls), 0);

  let body;
  if (state.loadError.models) body = errorHtml(state.loadError.models);
  else if (!state.modelsLoaded) body = loadingHtml();
  else if (!list.length) body = `<div class="empty">${icon('spark')}<h4>还没有模型</h4><p>点击右上角「新增模型」添加第一个模型。</p></div>`;
  else body = `<div class="tool-grid">${list.map((m) => modelCard(m)).join('')}</div>`;

  return `
    <div class="page-head">
      <div><p class="eyebrow">LLM Provider</p><h1>模型管理</h1>
      <p class="sub">AI 初筛和爆款拆解可共用模型，也可分别选择。切换模型不会改变各自的系统提示词。</p></div>
      <div class="head-actions"><button class="btn btn-primary" data-act="new-model">${icon('plus')} 新增模型</button></div>
    </div>

    <div class="batch-summary">
      <div class="bsum"><div class="bs-n">${list.filter((m) => m.status === 'ok').length}</div><div class="bs-l">模型可用</div></div>
      <div class="bsum"><div class="bs-n">${fmt(Math.round(totalCalls))}</div><div class="bs-l">累计调用次数</div></div>
    </div>

    ${state.modelsLoaded ? modelStageCard('screen') + modelStageCard('breakdown') : ''}
    ${body}
  `;
}

function modelCard(m) {
  const k = MODEL_KIND[m.kind] || MODEL_KIND['ai-screen'];
  const stages = [m.enabled && 'AI 初筛', state.breakdownSetting?.modelId === m.id && '爆款拆解'].filter(Boolean);
  const statusDot = m.status === 'ok' ? 'ok' : m.status === 'offline' ? 'down' : m.status === 'warn' ? 'warn' : 'down';
  const statusLabel = m.status === 'ok' ? '正常' : m.status === 'offline' ? '离线' : '需关注';
  return `<article class="card tool-card">
    <header>
      <span class="tool-ico" style="--pc:#ff2442;--tint:#fff0f2">${icon(k.icon)}</span>
      <div style="min-width:0;flex:1">
        <h3>${esc(m.name)}</h3>
        <div class="vendor">${esc(m.vendor)} · ${stages.join(' / ') || '未分配'} · <code style="font-family:var(--mono);font-size:10.5px;color:var(--muted);background:var(--surface-2);padding:0 5px;border-radius:3px">${esc(m.modelName)}</code></div>
      </div>
      <span class="t-status"><i class="dot ${statusDot}"></i>${statusLabel}</span>
    </header>
    <dl class="tool-meta">
      <div><dt>成功率</dt><dd>${m.success}%</dd></div>
      <div><dt>调用量</dt><dd>${esc(m.calls)}</dd></div>
    </dl>
    <p class="tool-note">${esc(m.purpose)}</p>
    <div class="model-kv">
      <div><span>Base URL</span><code>${esc(m.baseUrl)}</code></div>
      <div><span>API Key</span><code>${esc(m.key)}</code></div>
    </div>
    <div class="tool-foot">
      <button class="btn btn-sm" data-act="model-test" data-id="${m.id}">${icon('refresh')} 测试</button>
      <button class="btn btn-sm btn-ghost" data-act="model-config" data-id="${m.id}">${icon('edit')} 配置</button>
      <button class="btn btn-sm btn-ghost" data-act="model-delete" data-id="${m.id}">${icon('trash')} 删除模型</button>
    </div>
  </article>`;
}

function modelFormFields(m) {
  const params = (m && m.params) || {};
  const kindOpts = Object.entries(MODEL_KIND).map(([k, v]) => `<option value="${k}" ${m && m.kind === k ? 'selected' : ''}>${v.label}</option>`).join('');
  const keyPlaceholder = m ? `当前 ${m.key}，留空表示不修改` : '只在后端保存，页面不回显明文';
  return `<div class="form-grid">
    <div class="field"><label for="md-name">模型名称 <span class="req">*</span></label><input class="input" id="md-name" value="${m ? esc(m.name) : ''}" placeholder="如：glint-gpt-4-ai"></div>
    <div class="field"><label for="md-vendor">供应商</label><input class="input" id="md-vendor" value="${m ? esc(m.vendor) : ''}" placeholder="如：OpenAI"></div>
    <div class="field"><label for="md-kind">模型分类（不影响环节分配）</label><select class="select" id="md-kind">${kindOpts}</select></div>
    <div class="field"><label for="md-model">模型名</label><input class="input" id="md-model" value="${m ? esc(m.modelName) : ''}" placeholder="如：gpt-4o-mini"></div>
    <div class="field full"><label for="md-url">Base URL</label><input class="input" id="md-url" value="${m ? esc(m.baseUrl) : ''}" placeholder="https://api.openai.com/v1/chat/completions"></div>
    <div class="field full"><label for="md-key">API Key</label><input class="input" id="md-key" type="password" autocomplete="new-password" placeholder="${esc(keyPlaceholder)}">
      <span class="hint">密钥只保存在后端，详情页不回显明文。</span></div>
    <div class="field full"><label for="md-purpose">用途说明</label><input class="input" id="md-purpose" value="${m ? esc(m.purpose) : ''}"></div>
    <div class="field"><label for="md-temp">参数 · temperature</label><input class="input" id="md-temp" type="number" step="0.1" min="0" max="2" value="${params.temperature ?? 0.3}"></div>
    <div class="field"><label for="md-tokens">参数 · max_tokens</label><input class="input" id="md-tokens" type="number" min="32" step="32" value="${params.maxTokens ?? 256}"></div>
  </div>`;
}

function modelBody() {
  const kind = $('#md-kind').value;
  const params = { temperature: +$('#md-temp').value || 0, maxTokens: +$('#md-tokens').value || 256 };
  const body = {
    name: $('#md-name').value.trim(),
    vendor: $('#md-vendor').value.trim(),
    kind,
    baseUrl: $('#md-url').value.trim(),
    modelName: $('#md-model').value.trim(),
    purpose: $('#md-purpose').value.trim(),
    params,
  };
  const key = $('#md-key').value.trim();
  if (key) body.key = key;
  return body;
}

function modelConfigDrawer(id) {
  const m = state.models.find((x) => String(x.id) === String(id));
  if (!m) return;
  openDrawer(`<div class="scrim" data-act="close-drawer"></div>
    <div class="drawer" role="dialog" aria-modal="true">
      <div class="drawer-head"><span class="dh-title">模型配置</span>
        <button class="icon-btn dh-close" data-act="close-drawer" aria-label="关闭">${icon('x')}</button></div>
      <div class="drawer-body">${modelFormFields(m)}</div>
      <div class="drawer-foot">
        <button class="btn btn-ghost" data-act="md-delete" data-id="${m.id}">删除模型</button>
        <button class="btn" data-act="close-drawer" style="margin-left:auto">取消</button>
        <button class="btn btn-terra" data-act="md-save" data-id="${m.id}">保存</button>
      </div>
    </div>`);
}

function newModelModal() {
  openModal(modalShell('新增模型', '模型信息与密钥保存在后端，密钥不会回显明文', modelFormFields(null),
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="save-model">保存</button>`));
}

function confirmDeleteModel(id) {
  const m = state.models.find((x) => String(x.id) === String(id));
  if (!m) return;
  openModal(modalShell('删除模型', `确认删除「${esc(m.name)}」？模型配置与已保存的密钥会一并删除，且不可恢复。`, '',
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="confirm-delete-model" data-id="${m.id}">删除模型</button>`));
}

/* @doc REQ-010 R3 / R4：只剩一个模型或删除的是启用中的模型时不能删除，顺序与服务端一致 */
function modelDeleteBlockReason(m) {
  if (state.models.length <= 1) return '至少保留一个模型';
  if (m.enabled) return 'AI 初筛正在使用该模型，请先切换初筛模型';
  if (state.breakdownSetting?.modelId === m.id) return '爆款拆解正在使用该模型，请先切换或取消拆解模型';
  return '';
}

function modelDeleteBlockedModal(m, reason) {
  openModal(modalShell('无法删除模型', `「${esc(m.name)}」不能删除`,
    `<p style="margin:0;color:var(--ink-2)">${esc(reason)}</p>`,
    `<button class="btn btn-primary" data-act="close-modal">知道了</button>`));
}

function deleteModelFlow(id) {
  const m = state.models.find((x) => String(x.id) === String(id));
  if (!m) return;
  const reason = modelDeleteBlockReason(m);
  if (reason) return modelDeleteBlockedModal(m, reason);
  confirmDeleteModel(m.id);
}

/* ---------------- 开放 API 管理 ---------------- */
async function loadApis() {
  const [keys, endpoints] = await Promise.all([API.get('/api-keys'), API.get('/open-api/endpoints')]);
  state.apiKeys = keys || [];
  state.endpoints = endpoints || [];
  state.apisLoaded = true;
}
ROUTE_LOADERS.apis = loadApis;

function mergeApiKey(updated) {
  if (!updated || updated.id == null) return;
  const i = state.apiKeys.findIndex((x) => String(x.id) === String(updated.id));
  if (i >= 0) state.apiKeys[i] = updated;
  else state.apiKeys.unshift(updated);
}

function apisView() {
  const keys = state.apiKeys;
  const totalQuota = keys.filter((k) => k.status === 'active').reduce((s, k) => s + ((k.quota && k.quota.total) || 0), 0);
  const totalUsed = keys.reduce((s, k) => s + ((k.quota && k.quota.used) || 0), 0);
  const endpoints = state.endpoints;

  const keyRows = keys.map((k) => `
    <tr>
      <td>
        <div class="user-cell">
          <span class="avatar" style="background:#1f2329;color:#fff">${esc(String(k.key || '').replace(/[^a-zA-Z0-9]/g, '').slice(-4).toUpperCase())}</span>
          <span><span class="uc-n">${esc(k.name)} ${k.status === 'revoked' ? '<span class="badge fail" style="height:14px;font-size:8px;padding:0 4px">已吊销</span>' : ''}</span>
          <span class="uc-e">所有者 ${esc(k.owner || '—')} · 创建于 ${fmtFull(k.createdAt)}</span></span>
        </div>
      </td>
      <td style="min-width:180px">
        <div class="api-key-row">
          <code class="api-key">${esc(k.key)}</code>
          <button class="btn btn-sm btn-ghost" data-act="copy-api-key" data-key="${esc(k.key)}">${icon('copy')}</button>
          <button class="btn btn-sm btn-ghost" data-act="md-regen" data-id="apikey-${k.id}">${icon('refresh')}</button>
        </div>
      </td>
      <td class="num">${fmt(k.requests)} · ${fmt(k.errors)} err</td>
      <td class="num">${k.lastUsed ? fmtFull(k.lastUsed) : '尚未使用'}</td>
      <td>
        <span class="badge no-dot" style="background:${k.status === 'active' ? 'var(--forest-soft)' : 'var(--surface-2)'};color:${k.status === 'active' ? 'var(--forest)' : 'var(--muted)'};border-color:transparent">${k.status === 'active' ? '启用' : '停用'}</span>
        <button class="btn btn-sm btn-ghost" data-act="copy-api-key" data-key="${esc(k.key)}" style="margin-left:4px">${icon('copy')}</button>
      </td>
    </tr>`).join('');

  const epRows = endpoints.map((e) => `
    <tr>
      <td><span class="badge no-dot" style="background:${e.method === 'POST' ? 'var(--terra-soft)' : 'var(--surface-2)'};color:${e.method === 'POST' ? 'var(--terra-deep)' : 'var(--ink-2)'};border-color:transparent;font-family:var(--mono);font-size:9.5px">${e.method}</span></td>
      <td><code style="font-family:var(--mono);font-size:11.5px;color:var(--ink-2)">${esc(e.path)}</code></td>
      <td>${esc(e.desc)}</td>
      <td><code style="font-family:var(--mono);font-size:10px;color:var(--muted)">${esc(e.params)}</code></td>
      <td><span class="badge no-dot" style="border-color:transparent;background:var(--surface-2)">${esc(API_SCOPES.find((s) => s.key === e.scope)?.label || e.scope)}</span></td>
    </tr>`).join('');

  const permPickers = API_SCOPES.map((s) => `
    <div class="api-perm-row">
      <label class="checkbox"><input type="checkbox" value="${s.key}" disabled> <span style="font-size:12px;font-weight:500">${s.label}</span></label>
      <span style="font-size:10.5px;color:var(--muted);margin-left:auto">${esc(s.hint)}</span>
    </div>`).join('');

  let body;
  if (state.loadError.apis) body = errorHtml(state.loadError.apis);
  else if (!state.apisLoaded) body = loadingHtml();
  else body = `
    <section class="card" style="margin-bottom:16px">
      <div class="card-head"><h3>API Key 列表</h3><span class="more">所有 Key 都要走 HTTPS + 签名校验</span></div>
      <div class="table-wrap" style="border:0;border-radius:0;background:transparent;overflow-x:auto">
        <table class="tbl" style="min-width:1080px">
          <thead><tr><th>名称 / 所有者</th><th>Key</th><th>请求 / 错误</th><th>最近使用</th><th style="text-align:right">状态</th></tr></thead>
          <tbody>${keyRows || `<tr><td colspan="5" style="text-align:center;color:var(--muted)">还没有 API Key</td></tr>`}</tbody>
        </table>
      </div>
    </section>

    <section class="card" style="margin-bottom:16px">
      <div class="card-head"><h3>权限范围（Scope）</h3><span class="more">新建 Key 时勾选，每个接口对应一个 Scope</span></div>
      <div style="padding:6px 18px 18px;display:grid;grid-template-columns:repeat(2,1fr);gap:8px">${permPickers}</div>
    </section>

    <section class="card">
      <div class="card-head"><h3>开放接口</h3><span class="more">生产基址：<code style="font-family:var(--mono);font-size:10.5px;color:var(--muted);background:var(--surface-2);padding:2px 5px;border-radius:3px">https://api.glint.studio/v1</code></span></div>
      <div class="table-wrap" style="border:0;border-radius:0;background:transparent;overflow-x:auto">
        <table class="tbl" style="min-width:880px">
          <thead><tr><th style="width:72px">方法</th><th>路径</th><th>描述</th><th>参数</th><th>所需 Scope</th></tr></thead>
          <tbody>${epRows}</tbody>
        </table>
      </div>
    </section>`;

  return `
    <div class="page-head">
      <div><p class="eyebrow">Open API</p><h1>开放 API 管理</h1>
      <p class="sub">把素材库开放成一套稳定的查询接口，给 BI 报表、外部合作方或自研工具接入。每个 API Key 独立权限、限额与审计日志。</p></div>
      <div class="head-actions">
        <button class="btn" data-act="docs-ep">${icon('article')} 查看接口文档</button>
        <button class="btn btn-primary" data-act="new-apikey">${icon('plus')} 新建 API Key</button>
      </div>
    </div>

    <div class="batch-summary">
      <div class="bsum"><div class="bs-n">${keys.filter((k) => k.status === 'active').length}</div><div class="bs-l">启用中的 API Key</div></div>
      <div class="bsum"><div class="bs-n">${fmt(totalQuota)}</div><div class="bs-l">配额总额</div></div>
      <div class="bsum"><div class="bs-n">${fmt(totalUsed)}</div><div class="bs-l">已使用</div></div>
      <div class="bsum"><div class="bs-n">${endpoints.length}</div><div class="bs-l">开放的接口数</div></div>
    </div>

    ${body}
  `;
}

function newApiKeyModal() {
  const scopeHtml = API_SCOPES.map((s) => `<label class="checkbox" style="margin:4px 0 4px 10px"><input type="checkbox" class="apikey-scope" value="${s.key}"> ${s.label}</label>`).join('');
  const body = `<div class="form-grid">
    <div class="field full"><label for="nk-name">Key 名称 <span class="req">*</span></label><input class="input" id="nk-name" placeholder="如：产品团队 · BI 报表"></div>
    <div class="field"><label for="nk-owner">所有者</label><input class="input" id="nk-owner" placeholder="团队 / 姓名"></div>
    <div class="field"><label for="nk-limit">限流</label><input class="input" id="nk-limit" placeholder="60/分钟"></div>
    <div class="field"><label for="nk-quota">月度配额</label><input class="input" id="nk-quota" type="number" placeholder="18000"></div>
    <div class="field full"><label>权限范围</label><div style="border:1px solid var(--line);border-radius:8px;background:var(--surface-2);padding:10px">${scopeHtml}</div></div>
  </div>`;
  openModal(modalShell('新建 API Key', 'Key 生成后只会展示一次，请立即复制保存', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="save-apikey">生成 Key</button>`));
}

/* 明文 Key 只在创建与轮换时返回一次，用弹窗展示 */
function plainKeyModal(title, plainKey) {
  openModal(modalShell(title, '请立即复制保存，关闭后页面不再显示完整 Key',
    `<div style="background:var(--surface-2);border:1px solid var(--line);border-radius:8px;padding:12px;display:flex;align-items:center;gap:8px">
      <code style="font-family:var(--mono);font-size:12px;color:var(--ink-2);flex:1;word-break:break-all">${esc(plainKey)}</code>
      <button class="btn btn-sm btn-terra" data-act="copy-api-key" data-key="${esc(plainKey)}">${icon('copy')} 复制</button>
    </div>
    <p class="hint" style="margin-top:10px">Key 只在生成瞬间返回一次明文，后续列表只展示前缀掩码；遗失只能重新生成。</p>`,
    `<button class="btn btn-primary" data-act="close-modal">好的，已复制</button>`));
}

/* ---------------- 事件 ---------------- */
Object.assign(H, {
  'model-test': async (el) => {
    const id = el.dataset.id;
    const m = state.models.find((x) => String(x.id) === String(id));
    if (!m) return;
    const old = el.innerHTML;
    el.disabled = true; el.innerHTML = `${icon('refresh')} 连接中…`;
    try {
      const updated = await API.post(`/models/${id}/test`);
      mergeModel(updated);
      // @doc REQ-009 R2：提示文案以服务端探测结果为准
      const name = (updated && updated.name) || m.name;
      const message = API.lastMessage;
      if (updated && updated.status === 'ok') toast(`${name} ${message || '连接正常'}`, 'ok');
      else if (updated && updated.status === 'warn') toast(`${name} ${message || '需关注'}`, 'warn');
      else toast(`${name} ${message || '未在线，测试失败'}`, 'err');
    } catch (e) {
      /* 错误提示已由接口层统一处理 */
    } finally {
      el.disabled = false; el.innerHTML = old;
      renderPage();
    }
  },
  'model-config': (el) => modelConfigDrawer(el.dataset.id),
  'save-screen-prompt': () => saveStagePrompt('screen'),
  'save-breakdown-prompt': () => saveStagePrompt('breakdown'),
  'reset-screen-prompt': () => resetStagePrompt('screen'),
  'reset-breakdown-prompt': () => resetStagePrompt('breakdown'),
  'confirm-reset-screen-prompt': () => saveStagePrompt('screen', true),
  'confirm-reset-breakdown-prompt': () => saveStagePrompt('breakdown', true),
  'model-delete': (el) => deleteModelFlow(el.dataset.id),
  'md-save': async (el) => {
    const id = el.dataset.id;
    const body = modelBody();
    if (!body.name) return toast('请填写模型名称', 'err');
    try {
      const updated = await API.put(`/models/${id}`, body);
      mergeModel(updated);
      closeDrawer(); renderPage(); toast('模型信息已保存');
    } catch (e) {
      /* 错误提示已由接口层统一处理 */
    }
  },
  'save-model': async () => {
    const body = modelBody();
    if (!body.name) return toast('请填写模型名称', 'err');
    try {
      await API.post('/models', body);
      closeModal();
      await loadModels();
      renderPage(); toast('模型已添加');
    } catch (e) {
      /* 错误提示已由接口层统一处理 */
    }
  },
  'md-delete': (el) => {
    // 弹窗与抽屉同层级，先关抽屉再弹，避免抽屉盖住弹窗
    closeDrawer();
    deleteModelFlow(el.dataset.id);
  },
  'confirm-delete-model': async (el) => {
    const id = el.dataset.id;
    const m = state.models.find((x) => String(x.id) === String(id));
    try {
      // @doc REQ-010 R5：失败原因用弹框提示，不走接口层的 toast
      await API.del(`/models/${id}`, { silent: true });
      closeModal();
      await loadModels();
      renderPage(); toast('模型已删除');
    } catch (e) {
      closeModal();
      const reason = (e && e.message) || '删除失败';
      if (m) modelDeleteBlockedModal(m, reason);
      else toast(reason, 'err');
    }
  },
  'md-regen': async (el) => {
    const id = String(el.dataset.id || '');
    if (!id.startsWith('apikey-')) return;
    try {
      const updated = await API.post(`/api-keys/${id.replace('apikey-', '')}/rotate`);
      mergeApiKey(updated);
      renderPage();
      plainKeyModal('API Key 已重新生成', updated.key);
    } catch (e) {
      /* 错误提示已由接口层统一处理 */
    }
  },

  'new-model': () => newModelModal(),
  'new-apikey': () => newApiKeyModal(),
  'save-apikey': async () => {
    const name = $('#nk-name').value.trim();
    const owner = $('#nk-owner').value.trim();
    const limit = $('#nk-limit').value.trim();
    const quota = $('#nk-quota').value.trim();
    const scopes = Array.from(document.querySelectorAll('.apikey-scope:checked')).map((c) => c.value);
    if (!name) return toast('请填写 Key 名称', 'err');
    if (!scopes.length) return toast('请至少勾选一个权限', 'err');
    const body = { name, scope: scopes };
    if (owner) body.owner = owner;
    if (limit) body.rateLimit = limit;
    if (quota !== '') body.quotaTotal = +quota;
    try {
      const created = await API.post('/api-keys', body);
      mergeApiKey(created);
      closeModal(); renderPage();
      plainKeyModal('API Key 已生成', created.key);
    } catch (e) {
      /* 错误提示已由接口层统一处理 */
    }
  },
  'copy-api-key': (el) => {
    copyText(el.dataset.key); toast('已复制到剪贴板');
  },
  'docs-ep': () => {
    openModal(modalShell('开放 API · 快速开始', '所有请求走 HTTPS，认证头为 `Authorization: Bearer <API Key>`',
      `<h4 style="font-family:var(--mono);font-size:10px;letter-spacing:.1em;color:var(--muted);text-transform:uppercase;margin-bottom:6px">cURL 示例</h4>
       <pre style="background:var(--surface-2);border-radius:6px;padding:12px;font-family:var(--mono);font-size:11.5px;color:var(--ink-2);overflow-x:auto;white-space:pre-wrap">curl -X GET 'http://localhost:8010/open/v1/materials?platform=xhs&tag=医美&page=1&size=20' \\
  -H 'Authorization: Bearer glint_live_XXXXXXXXXXXXXXXX'</pre>
       <h4 style="font-family:var(--mono);font-size:10px;letter-spacing:.1em;color:var(--muted);text-transform:uppercase;margin:14px 0 6px">响应结构</h4>
       <pre style="background:var(--surface-2);border-radius:6px;padding:12px;font-family:var(--mono);font-size:11.5px;color:var(--ink-2);overflow-x:auto">${`{
  "code": 0,
  "data": {
    "items": [ { "id": 1, "title": "...", "platform": "xhs", "tags": ["医美"], ... } ],
    "total": 1248, "page": 1, "size": 20
  },
  "rate_limit": { "limit": 60, "reset": 1733760000, "remaining": 42 }
}`}</pre>
       <p class="hint" style="margin-top:10px">本地基址为 <code>/open/v1</code>，生产基址为 <code>https://api.glint.studio/v1</code>；错误码、限流策略与审计日志见系统文档。</p>`,
      `<button class="btn btn-primary" data-act="close-modal">关闭</button>`, true));
  }
});

CHANGE_HANDLERS['stage-model'] = async (el) => {
  const screen = el.dataset.stage === 'screen';
  const modelId = el.value ? Number(el.value) : null;
  el.disabled = true;
  try {
    if (screen) {
      state.models = await API.put(`/models/${modelId}/enabled`, { enabled: true });
      toast('AI 初筛模型已切换');
    } else {
      state.breakdownSetting = await API.put('/models/breakdown-setting', { modelId });
      toast(modelId ? '爆款拆解模型已切换' : '已取消爆款拆解模型');
    }
    renderPage();
  } catch (e) {
    el.value = (screen ? state.models.find(m => m.enabled)?.id : state.breakdownSetting.modelId) ?? '';
    el.disabled = false;
  }
};

/* @doc REQ-022：提示词草稿保存在页面状态里，切换模型等重绘不会丢掉未保存的修改 */
INPUT_HANDLERS['sp-text'] = (el) => { state.screenPromptDraft = el.value; };
INPUT_HANDLERS['bp-text'] = (el) => { state.breakdownPromptDraft = el.value; };
