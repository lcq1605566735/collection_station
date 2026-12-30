/* =========================================================
   GLINT · 新建采集（渠道 → 工具 → 统一查询条件 → 落库生成批次）
   ========================================================= */

/* @doc REQ-008 R2/R3：工具绑定渠道与采集内容类型，内容类型在向导里只读 */
const XHS_FILTERS = { likes: '最低点赞数', comments: '最低评论数', shares: '最低转发数' };

function collectTool(cs) {
  return cs.tools.find((t) => String(t.id) === String(cs.toolId));
}

function collectState() {
  if (!state.collect) {
    state.collect = {
      loaded: false,
      channels: [],
      tools: [],
      channel: '',
      conditions: [],
      conds: {},
      filters: {},
      toolId: '',
      name: '',
      limit: 20,
      error: '',
      created: null
    };
    matchRulesSet('collect', []);
  }
  return state.collect;
}

/* 可绑定工具的渠道目录，工具管理与新建采集共用 */
async function loadCollectSchema(opts) {
  if (!state.collectSchema) {
    const data = await API.get('/collect/schema', undefined, opts);
    state.collectSchema = (data && data.channels) || [];
  }
  return state.collectSchema;
}

async function loadCollect() {
  const cs = collectState();
  const [channels, tools] = await Promise.all([loadCollectSchema(), API.get('/tools')]);
  cs.channels = channels;
  cs.tools = tools || [];
  cs.loaded = true;
  /* 绑定关系可能在工具管理里改过，回到向导时校正已选渠道与工具 */
  if (cs.channel && !cs.channels.some((c) => c.platform === cs.channel)) {
    cs.channel = '';
    cs.toolId = '';
    cs.conditions = [];
    cs.conds = {};
  } else if (cs.channel && !collectChannelTools(cs).some((t) => String(t.id) === String(cs.toolId))) {
    cs.toolId = collectDefaultToolId(cs);
  }
  /* @doc BUG-011：回到向导时把已创建批次刷成最新状态，执行中的继续轮询 */
  await collectRefreshCreated();
  collectSchedulePoll();
}
ROUTE_LOADERS.collect = loadCollect;

let collectPollTimer = null;

/* 静默刷新已创建批次；查询失败保留上次状态 */
async function collectRefreshCreated() {
  const cs = collectState();
  const created = cs.created;
  if (!created || !state.user || !can('batch.view')) return false;
  try {
    const fresh = await API.get(`/collect/batches/${created.id}`, undefined, { silent: true });
    if (fresh && String(fresh.id) === String(created.id)) cs.created = { ...created, ...fresh };
    return true;
  } catch (e) {
    return false;
  }
}

/* 执行中的批次每 5 秒刷新一次；离开页面、无权限、已结束或查询失败时不轮询 */
function collectSchedulePoll() {
  clearTimeout(collectPollTimer);
  const cs = collectState();
  if (currentRoute() !== 'collect' || !state.user || !cs.created) return;
  if (cs.created.status !== 'running' || !can('batch.view')) return;
  collectPollTimer = setTimeout(async () => {
    if (currentRoute() !== 'collect' || !state.user) return;
    if (!await collectRefreshCreated()) return;
    if (currentRoute() === 'collect') renderPage();
    collectSchedulePoll();
  }, 5000);
}

function collectChannelTools(cs) {
  return cs.tools.filter((t) => t.platform === cs.channel && t.enabled);
}

/* @doc REQ-035 R11：默认工具优先选自定义小红书工具（直连第三方网关），其余取第一个可用工具 */
function collectDefaultToolId(cs) {
  const avail = collectChannelTools(cs);
  if (!avail.length) return '';
  const preferred = avail.find((t) => t.kind === 'xhs_custom');
  return String((preferred || avail[0]).id);
}

function collectCondDefault(cond) {
  if (cond.type === 'select') {
    if (cond.default !== undefined) return cond.default;
    return cond.options.length ? cond.options[0].value : '';
  }
  if (cond.type === 'daterange') return { start: '', end: '' };
  if (cond.type === 'numberrange') return { min: '', max: '' };
  return '';
}

function collectApplyDefaults(cs) {
  const next = {};
  cs.conditions.forEach((cond) => {
    if (cond.supported) next[cond.key] = collectCondDefault(cond);
  });
  cs.conds = next;
  cs.filters = {};
}

/* 只提交渠道支持且填了值的条件，区间只传填了的一边 */
function collectPayload(cs) {
  const conds = {};
  cs.conditions.forEach((cond) => {
    if (!cond.supported) return;
    const value = cs.conds[cond.key];
    if (value === undefined || value === null) return;
    if (cond.type === 'daterange' || cond.type === 'numberrange') {
      const sides = Object.keys(value).filter((side) => value[side] !== '' && value[side] != null);
      if (!sides.length) return;
      conds[cond.key] = sides.reduce((acc, side) => { acc[side] = value[side]; return acc; }, {});
      return;
    }
    if (cond.type === 'number') {
      if (String(value).trim() === '') return;
      conds[cond.key] = Number(value);
      return;
    }
    if (cond.type === 'text') {
      const text = String(value).trim();
      if (text) conds[cond.key] = text;
      return;
    }
    conds[cond.key] = value;
  });
  /* @doc REQ-032 R5：规则随查询条件提交，由后端校验规范化 */
  const rules = matchRulesPayload(matchRulesGet('collect'));
  if (rules.length) conds.rules = rules;
  const payload = {
    channel: cs.channel,
    tool: Number(cs.toolId),
    conds,
    limit: Number(cs.limit)
  };
  const name = String(cs.name || '').trim();
  if (name) payload.name = name;
  const tool = collectTool(cs);
  if (tool && tool.kind === 'xhs_custom') {
    payload.filters = {};
    Object.keys(XHS_FILTERS).forEach((key) => {
      payload.filters[key] = Number(cs.filters[key] || 0);
    });
  }
  return payload;
}

/* @doc REQ-008 R4：6 项统一条件全部列出，渠道接口不支持的置灰禁用 */
function collectCondRow(cond, value) {
  const id = `cc-${cond.key}`;
  const label = `<label class="cr-label" for="${id}">${esc(cond.label)}${cond.required ? '<em>必填</em>' : ''}</label>`;
  let control;
  if (!cond.supported) {
    control = `<select class="select" id="${id}" disabled><option>该渠道接口不支持</option></select>`;
  } else if (cond.type === 'select') {
    control = `<select class="select" id="${id}" data-change="collect-cond" data-key="${cond.key}">${cond.options.map((o) => `<option value="${esc(o.value)}"${String(value) === String(o.value) ? ' selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;
  } else if (cond.type === 'daterange' || cond.type === 'numberrange') {
    const range = value || {};
    const isDate = cond.type === 'daterange';
    const sides = isDate ? [['start', '开始日期'], ['end', '结束日期']] : [['min', '最小值'], ['max', '最大值']];
    const attrs = isDate ? 'type="date"' : 'type="number" min="0" step="1"';
    control = `<div class="date-range">${sides.map(([side, ph]) => `<input class="input" ${attrs} id="${id}-${side}" data-input="collect-range" data-key="${cond.key}" data-side="${side}" value="${esc(range[side] == null ? '' : range[side])}" placeholder="${ph}">`).join('<span>至</span>')}</div>`;
  } else if (cond.type === 'number') {
    control = `<input class="input" type="number" min="1" step="1" id="${id}" data-input="collect-cond" data-key="${cond.key}" value="${esc(value == null ? '' : value)}">`;
  } else {
    control = `<input class="input" id="${id}" data-input="collect-cond" data-key="${cond.key}" value="${esc(value == null ? '' : value)}" placeholder="${esc(cond.ph || '')}">`;
    /* @doc REQ-033 R10：只有关键词输入框挂联想下拉 */
    if (cond.key === 'keyword') control = `<div class="kw-wrap">${control}<div class="kw-sug" hidden></div></div>`;
  }
  const note = cond.supported
    ? [`入参 ${cond.param}`, cond.unit || '', cond.note || ''].filter(Boolean).join(' · ')
    : '该渠道接口不支持此条件';
  return `<div class="cond-row"${cond.supported ? '' : ' style="opacity:.55"'}>
    ${label}
    <div class="cr-input">${control}<span class="cr-unit">${esc(note)}</span></div>
    <span></span>
  </div>`;
}

function collectView() {
  const cs = collectState();
  const head = `<div class="page-head">
    <div><p class="eyebrow">Collect</p><h1>新建采集</h1>
    <p class="sub">选择渠道与工具，按该渠道接口支持的查询条件生成采集批次；采集内容类型由工具决定。</p></div>
  </div>`;
  if (state.loadError.collect) return head + errorHtml(state.loadError.collect);
  if (!cs.loaded) return head + loadingHtml();

  const channel = cs.channels.find((c) => c.platform === cs.channel);
  const tools = collectChannelTools(cs);
  const tool = collectTool(cs);
  const custom = tool && tool.kind === 'xhs_custom';
  const typeText = tool ? (tool.contentType ? typeLabel(tool.contentType) : '未配置') : '—';
  const canRun = can('collect.run');

  const channelCards = cs.channels.map((c) => {
    const p = platformOf(c.platform);
    return `<button type="button" class="channel${c.platform === cs.channel ? ' on' : ''}" data-act="collect-channel" data-platform="${c.platform}">
      <span class="c-check">${icon('check')}</span>
      <div class="c-top"><span class="c-logo" style="--pc:${p.color}">${esc(p.short)}</span><span class="c-name">${esc(c.name)}</span></div>
      <div class="c-meta">关键词入参 ${esc(c.keywordParam)}</div>
      <div class="c-kinds">${c.contentTypes.map((t) => `<span>${esc(t.label)}</span>`).join('')}</div>
    </button>`;
  }).join('');

  const toolOpts = tools.length
    ? tools.map((t) => `<option value="${t.id}"${String(t.id) === String(cs.toolId) ? ' selected' : ''}>${esc(t.name)}</option>`).join('')
    : `<option value="">${cs.channel ? '该渠道暂无已启用的工具' : '请先选择渠道'}</option>`;
  const channelHint = custom ? '数据源为第三方小红书网关，账号由网关随机选择。' : channel
    ? `接口：${esc(channel.endpoint)} · 翻页：${esc(channel.pagination)}`
    : '选择渠道后显示接口与翻页方式';

  let condBody;
  if (!cs.channel) condBody = '<p class="sub">先选择渠道，再配置查询条件。</p>';
  else if (cs.error) condBody = `<p class="form-err show">${esc(cs.error)}</p>`;
  else if (!cs.conditions.length) condBody = loadingHtml();
  else condBody = `<div class="cond-list">${cs.conditions.map((cond) => collectCondRow(cond, cs.conds[cond.key])).join('')}</div>`;

  const created = cs.created;
  const createdHtml = created ? `<section class="panel">
    <div class="panel-head"><h2>批次已创建</h2><span class="p-sub">${statusBadge(created.status)}</span></div>
    <div class="summary-box" style="margin-top:0">
      <div class="sb-rows">
        <div class="sb-row"><span class="k">批次名称</span><span class="v">${esc(created.name)}</span></div>
        <div class="sb-row"><span class="k">渠道</span><span class="v">${esc(platformOf(created.platform).name)} · ${esc(created.endpoint)}</span></div>
        <div class="sb-row"><span class="k">采集工具</span><span class="v">${esc(created.toolName)}</span></div>
        <div class="sb-row"><span class="k">内容类型</span><span class="v">${typeLabel(created.type)}（由工具决定）</span></div>
        <div class="sb-row"><span class="k">条数上限</span><span class="v">${fmt(created.total)} 条</span></div>
        <div class="sb-row"><span class="k">已采集</span><span class="v">${fmt(created.collected || 0)} / ${fmt(created.total)} 条</span></div>
        <div class="sb-row"><span class="k">发起人</span><span class="v">${esc(created.owner)}</span></div>
      </div>
    </div>
    <p class="tool-note" style="margin-top:12px">${created.status === 'running' ? '批次正在后台采集，进度与结果可在「采集批次」查看。' : '批次已结束，进度与结果可在「采集批次」查看。'}</p>
  </section>` : '';

  return `${head}${createdHtml}
  <div class="wizard">
    <section class="panel">
      <div class="panel-head"><h2>渠道与工具</h2><span class="p-sub">单次采集只跑一个渠道</span></div>
      <div class="channel-grid">${channelCards}</div>
      <div class="inline-fields">
        <div class="field">
          <label for="collect-tool">采集工具 <span class="req">*</span></label>
          <select class="select" id="collect-tool" data-change="collect-tool"${tools.length ? '' : ' disabled'}>${toolOpts}</select>
          <span class="hint">只列出绑定该渠道且已启用的工具</span>
        </div>
        <div class="field">
          <label for="collect-type">采集内容类型</label>
          <input class="input" id="collect-type" value="${esc(typeText)}" disabled>
          <span class="hint">由工具决定，在工具管理中配置；换工具才会变</span>
        </div>
        <div class="field">
          <label for="collect-name">批次名称</label>
          <input class="input" id="collect-name" data-input="collect-name" value="${esc(cs.name)}" placeholder="留空按「渠道 · 关键词」生成">
        </div>
        <div class="field">
          <label for="collect-limit">每次采集条数</label>
          <div style="display:flex;align-items:center;gap:8px">
            <input class="input" style="flex:1;min-width:0" type="number" min="1" step="1" id="collect-limit" data-input="collect-limit" aria-describedby="collect-limit-hint" value="${esc(cs.limit)}">
            <span class="hint" id="collect-limit-hint" style="flex-shrink:0">上限建议不超过200条</span>
          </div>
          <span class="hint">${channelHint}</span>
        </div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2>查询条件</h2><span class="p-sub">6 项统一条件全部列出，该渠道接口不支持的置灰</span></div>
      ${condBody}
      ${matchRulesHtml('collect')}
      ${custom ? `<div class="inline-fields">${Object.entries(XHS_FILTERS).map(([key, label]) => `
        <div class="field">
          <label for="collect-${key}">${label}</label>
          <input class="input" type="number" min="0" step="1" id="collect-${key}" data-input="collect-filter" data-key="${key}" value="${esc(cs.filters[key] || 0)}">
        </div>`).join('')}</div>` : ''}
    </section>

    <div class="wizard-foot">
      <button class="btn btn-primary" data-act="collect-submit"${canRun ? '' : ' disabled'}>${icon('radar')} 开始采集</button>
      <button class="btn" data-act="collect-reset">重置条件</button>
      <span class="wf-hint">${!canRun ? '当前身份没有发起采集的权限' : '提交后立即在后台真实采集'}</span>
    </div>
  </div>`;
}

/* ---------------- 关键词联想下拉 ---------------- */
/* @doc REQ-033 R10-R12：只挂在新建采集关键词输入框；防抖、失败静默、不整页重绘 */
const KW_SUGGEST_LIMIT = 10;
const KW_SUGGEST_DELAY = 200;
let kwSuggestTimer = null;
let kwSuggestSeq = 0;

function kwSuggestClose() {
  $$('.kw-sug').forEach((box) => { box.hidden = true; box.innerHTML = ''; });
}

function kwSuggestRender(input, items) {
  const box = input.parentElement ? input.parentElement.querySelector('.kw-sug') : null;
  if (!box) return;
  if (!items.length) { box.hidden = true; box.innerHTML = ''; return; }
  box.innerHTML = items.map((item) => `<button type="button" class="kw-item" role="option" data-act="kw-pick" data-kw="${esc(item.keyword)}">
      <span class="kw-word">${esc(item.keyword)}</span><span class="kw-path">${esc(item.categoryPath || '—')}</span></button>`).join('');
  box.hidden = false;
}

async function kwSuggestQuery(input, q) {
  const seq = ++kwSuggestSeq;
  let items = [];
  try {
    const data = await API.get('/keywords/suggest', { q, limit: KW_SUGGEST_LIMIT }, { silent: true });
    items = (data && data.items) || [];
  } catch (e) {
    if (seq === kwSuggestSeq) kwSuggestClose();
    return;
  }
  if (seq !== kwSuggestSeq || !input.isConnected) return;
  kwSuggestRender(input, items);
}

function kwSuggestInput(input) {
  clearTimeout(kwSuggestTimer);
  const q = String(input.value || '').trim();
  if (!q) { kwSuggestSeq += 1; kwSuggestClose(); return; }
  kwSuggestTimer = setTimeout(() => kwSuggestQuery(input, q), KW_SUGGEST_DELAY);
}

document.addEventListener('click', (e) => {
  if (!e.target.closest('.kw-wrap')) kwSuggestClose();
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') kwSuggestClose();
});

/* ---------------- 事件 ---------------- */
Object.assign(H, {
  'kw-pick': (el) => {
    const wrap = el.closest('.kw-wrap');
    const input = wrap ? wrap.querySelector('input') : null;
    if (!input) return;
    const word = el.dataset.kw || '';
    input.value = word;
    collectState().conds[input.dataset.key] = word;
    kwSuggestClose();
    input.focus();
  },
  'collect-channel': async (el) => {
    const cs = collectState();
    const platform = el.dataset.platform;
    if (platform === cs.channel) return;
    cs.channel = platform;
    cs.conditions = [];
    cs.conds = {};
    cs.error = '';
    cs.toolId = collectDefaultToolId(cs);
    try {
      const schema = await API.get('/collect/schema', { platform });
      cs.conditions = (schema && schema.conditions) || [];
      collectApplyDefaults(cs);
    } catch (e) {
      cs.error = (e && e.message) || '查询条件加载失败';
    }
    if (currentRoute() === 'collect') renderPage();
  },
  'collect-submit': async (el) => {
    const cs = collectState();
    if (!cs.channel) return toast('请选择采集渠道', 'err');
    if (!cs.toolId) return toast('请选择采集工具', 'err');
    const rulesError = matchRulesCheck(matchRulesGet('collect'));
    if (rulesError) return toast(rulesError, 'err');
    const payload = collectPayload(cs);
    if (payload.filters) {
      for (const [key, value] of Object.entries(payload.filters)) {
        if (!Number.isSafeInteger(value) || value < 0 || $(`#collect-${key}`).validity.badInput) {
          return toast(`${XHS_FILTERS[key]}必须为非负整数`, 'err');
        }
      }
    }
    el.disabled = true;
    let created = null;
    try {
      created = await API.post('/collect/batches', payload);
      cs.created = created;
      cs.name = '';
      collectApplyDefaults(cs);
      toast('批次已创建');
    } catch (e) { /* 接口层已提示失败原因 */ }
    el.disabled = false;
    if (created && can('batch.view')) {
      state.batches.status = 'all';
      state.batches.page = 1;
      state.batches.notice = { title: `批次「${created.name}」已创建，正在后台采集`, lines: [] };
      if (currentRoute() === 'batches') loadRoute('batches');
      else location.hash = '#/batches';
      return;
    }
    collectSchedulePoll();
    if (currentRoute() === 'collect') renderPage();
  },
  'collect-reset': () => {
    const cs = collectState();
    cs.name = '';
    cs.limit = 20;
    cs.created = null;
    collectSchedulePoll();
    matchRulesSet('collect', []);
    collectApplyDefaults(cs);
    renderPage();
  }
});

CHANGE_HANDLERS['collect-tool'] = (el) => {
  collectState().toolId = el.value;
  renderPage();
};

CHANGE_HANDLERS['collect-cond'] = (el) => {
  collectState().conds[el.dataset.key] = el.value;
};

INPUT_HANDLERS['collect-cond'] = (el) => {
  collectState().conds[el.dataset.key] = el.value;
  if (el.dataset.key === 'keyword') kwSuggestInput(el);
};

INPUT_HANDLERS['collect-range'] = (el) => {
  const cs = collectState();
  const key = el.dataset.key;
  cs.conds[key] = { ...(cs.conds[key] || {}), [el.dataset.side]: el.value };
};

INPUT_HANDLERS['collect-filter'] = (el) => {
  collectState().filters[el.dataset.key] = el.value;
};

INPUT_HANDLERS['collect-name'] = (el) => {
  collectState().name = el.value;
};

INPUT_HANDLERS['collect-limit'] = (el) => {
  collectState().limit = el.value;
};
