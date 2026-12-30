/* =========================================================
   GLINT · 工具管理 / 用户与权限
   ========================================================= */

/* ---------------- 工具管理 ---------------- */
/* @doc REQ-035：自定义工具由系统预置、直连第三方网关，手动新增仍为 api */
const TOOL_KIND = {
  api: { label: '关键词列表查询接口', icon: 'api' },
  xhs_custom: { label: '自定义', icon: 'wrench' }
};
const TOOL_STATUS = { ok: '正常', warn: '需关注', down: '不可用' };

/* @doc REQ-036：工具管理页签与接口调用日志 */
const TOOL_TABS = [['tools', '工具列表'], ['logs', '日志管理']];
const TOOL_LOG_SOURCE = { xhs_custom: '第三方小红书网关', tikhub: 'TikHub' };
const TOOL_LOG_ACTION = { search: '搜索', detail: '笔记详情', probe: '测试连接探测', collect: '采集翻页' };

async function loadToolLogs() {
  const logs = state.toolLogs;
  const params = { limit: 100 };
  if (logs.failed) params.failed = 'true';
  if (logs.source) params.source = logs.source;
  const data = await API.get('/tools/logs', params);
  logs.items = (data && data.items) || [];
  logs.total = (data && data.total) || 0;
  logs.kept = (data && data.kept) || 0;
  logs.loaded = true;
}

async function toolLogsReload() {
  try {
    await loadToolLogs();
    delete state.loadError.toolLogs;
  } catch (e) {
    state.loadError.toolLogs = (e && e.message) || '接口请求失败';
  }
  if (currentRoute() === 'tools') renderPage();
}

async function loadTools() {
  state.tools = (await API.get('/tools')) || [];
  state.toolsLoaded = true;
  if (state.toolLogs.tab === 'logs') {
    try {
      await loadToolLogs();
      delete state.loadError.toolLogs;
    } catch (e) {
      state.loadError.toolLogs = (e && e.message) || '接口请求失败';
    }
  }
}
ROUTE_LOADERS.tools = loadTools;

function mergeTool(updated) {
  if (!updated || updated.id == null) return;
  const i = state.tools.findIndex((x) => String(x.id) === String(updated.id));
  if (i >= 0) state.tools[i] = updated;
}

/* 可绑定渠道目录与新建采集共用；当前身份没有 collect.view 时静默降级为只显示已有绑定 */
async function toolsChannelCatalog() {
  if (state.collectSchema) return state.collectSchema;
  try {
    return await loadCollectSchema({ silent: true });
  } catch (e) {
    return [];
  }
}

function toolChannelOptions(channels, current) {
  const opts = channels.map((c) => `<option value="${c.platform}"${c.platform === current ? ' selected' : ''}>${esc(c.name)}</option>`).join('');
  if (current && !channels.some((c) => c.platform === current)) {
    return `<option value="${esc(current)}" selected>${esc(platformOf(current).name)}（无关键词列表查询接口）</option>${opts}`;
  }
  return opts || '<option value="">暂无可绑定渠道</option>';
}

/* @doc REQ-008 R3：采集内容类型取自渠道字典 kinds，渠道不在目录内时保留原值 */
function toolTypeOptions(channels, platform, current) {
  const channel = channels.find((c) => c.platform === platform);
  const options = (channel && channel.contentTypes) || [];
  if (!options.length) {
    return current
      ? `<option value="${esc(current)}" selected>${esc(typeLabel(current))}</option>`
      : '<option value="">该渠道暂无可采内容类型</option>';
  }
  const selected = options.some((o) => o.value === current) ? current : options[0].value;
  return options.map((o) => `<option value="${esc(o.value)}"${o.value === selected ? ' selected' : ''}>${esc(o.label)}</option>`).join('');
}

function toolEndpoint(tool, channels) {
  if (tool.kind === 'xhs_custom') return '';
  const cfg = tool.config || {};
  if (cfg.endpoints && cfg.endpoints.search) return cfg.endpoints.search;
  const channel = (channels || []).find((c) => c.platform === tool.platform);
  return channel ? channel.endpoint : '';
}

/* 改绑渠道后联动内容类型可选项与接口地址 */
function syncToolBinding(prefix, platform) {
  const channels = state.collectSchema || [];
  const typeSel = $(`#${prefix}-type`);
  if (typeSel) typeSel.innerHTML = toolTypeOptions(channels, platform, typeSel.value);
  const endpoint = $(`#${prefix}-endpoint`);
  const channel = channels.find((c) => c.platform === platform);
  if (endpoint) endpoint.value = channel ? channel.endpoint : '';
}

function toolLogRowHtml(r) {
  return `<tr>
    <td class="num">${fmtFull(r.createdAt)}</td>
    <td>${esc(TOOL_LOG_SOURCE[r.source] || r.source || '—')}</td>
    <td>${esc(TOOL_LOG_ACTION[r.action] || r.action || '—')}</td>
    <td style="font-family:var(--mono);word-break:break-all">${esc(r.target || '—')}</td>
    <td style="max-width:220px;word-break:break-all">${esc(r.request || '—')}</td>
    <td><span class="badge ${r.ok ? 'ok' : 'fail'}">${r.ok ? '成功' : '失败'}</span></td>
    <td class="num">${r.httpStatus == null ? '—' : r.httpStatus}</td>
    <td class="num">${esc(r.upstreamCode || '—')}</td>
    <td style="max-width:260px;word-break:break-all">${esc(r.message || '—')}</td>
    <td style="max-width:260px;word-break:break-all">${esc(r.upstreamError || '—')}</td>
    <td class="num">${r.durationMs == null ? '—' : `${fmt(r.durationMs)} ms`}</td>
  </tr>`;
}

/* @doc REQ-036 R9：日志列表最新在前；失败同时展示本系统原因与上游报错 */
function toolLogsHtml() {
  const logs = state.toolLogs;
  if (state.loadError.toolLogs) return errorHtml(state.loadError.toolLogs);
  if (!logs.loaded) return loadingHtml();
  if (!logs.items.length) {
    return `<div class="empty">${icon('listview')}<h4>没有匹配的调用日志</h4><p>工具接口每次调用都会记一条，失败时同时记录本系统原因与上游返回的报错。</p></div>`;
  }
  return `<div class="rev-table"><table class="tbl">
      <thead><tr><th>时间</th><th>来源</th><th>动作</th><th>接口</th><th>请求摘要</th><th>结果</th><th>HTTP 状态</th><th>上游 code</th><th>日志信息</th><th>上游报错</th><th>耗时</th></tr></thead>
      <tbody>${logs.items.map(toolLogRowHtml).join('')}</tbody>
    </table></div>`;
}

function toolsView() {
  const tab = state.toolLogs.tab;
  const cards = state.tools.map((t) => {
    const p = platformOf(t.platform);
    const k = TOOL_KIND[t.kind] || TOOL_KIND.api;
    const endpoint = toolEndpoint(t, state.collectSchema);
    return `<article class="card tool-card">
      <header>
        <span class="tool-ico" style="--pc:${p.color};--tint:${p.tint}">${icon(k.icon)}</span>
        <div style="min-width:0">
          <h3>${esc(t.name)}</h3>
          <div class="vendor">${esc(t.vendor)} · ${k.label}</div>
        </div>
        <span class="t-status"><i class="dot ${t.status}"></i>${TOOL_STATUS[t.status] || '正常'}</span>
      </header>
      <div style="display:flex;flex-wrap:wrap;gap:6px">
        <span class="badge no-dot">${icon('link')}${esc(p.name)}</span>
        <span class="badge no-dot${t.contentType ? '' : ' warn'}">${icon(t.contentType === 'comment' ? 'comment' : 'article')}${t.contentType ? esc(typeLabel(t.contentType)) : '未配置内容类型'}</span>
      </div>
      ${endpoint ? `<p class="tool-note" style="font-family:var(--mono);word-break:break-all">${esc(endpoint)}</p>` : ''}
      <dl class="tool-meta">
        <div><dt>成功率</dt><dd>${t.success}%</dd></div>
        <div><dt>调用量</dt><dd>${esc(t.calls)}</dd></div>
        <div><dt>最近运行</dt><dd>${t.lastRun ? fmtFull(t.lastRun) : '尚未运行'}</dd></div>
      </dl>
      <p class="tool-note">${t.kind === 'xhs_custom' ? '数据源为第三方小红书网关，账号由网关随机选择。' : esc(t.note)}</p>
      <div class="tool-foot">
        <button class="btn btn-sm" data-act="tool-test" data-id="${t.id}">${icon('refresh')} 测试连接</button>
        <button class="btn btn-sm btn-ghost" data-act="tool-config" data-id="${t.id}">${icon('edit')} 配置</button>
        <div class="tf-right"><span>启用</span><label class="switch"><input type="checkbox" data-change="tool-enabled" data-id="${t.id}" ${t.enabled ? 'checked' : ''} aria-label="启用工具"><span class="track"></span></label></div>
      </div>
    </article>`;
  }).join('');

  let body;
  if (state.loadError.tools) body = errorHtml(state.loadError.tools);
  else if (!state.toolsLoaded) body = loadingHtml();
  else if (!state.tools.length) body = `<div class="empty">${icon('wrench')}<h4>还没有工具</h4><p>接入一个关键词列表查询接口后，采集任务才能按渠道匹配可用工具。</p><button class="btn btn-sm" data-act="new-tool">新增工具</button></div>`;
  else body = `<div class="tool-grid">${cards}</div>`;

  const tabs = TOOL_TABS.map(([key, label]) => `<button class="${tab === key ? 'on' : ''}" data-act="tool-tab" data-v="${key}">${label}</button>`).join('');
  const logs = state.toolLogs;
  const sourceOpts = [['', '全部来源'], ...Object.keys(TOOL_LOG_SOURCE).map((k) => [k, TOOL_LOG_SOURCE[k]])]
    .map(([value, label]) => `<option value="${value}"${logs.source === value ? ' selected' : ''}>${esc(label)}</option>`).join('');
  const logFilters = `<label class="checkbox"><input type="checkbox" data-change="tool-log-failed" ${logs.failed ? 'checked' : ''}> 仅看失败</label>
      <select class="select" data-change="tool-log-source" aria-label="按来源筛选">${sourceOpts}</select>
      <button class="btn btn-sm" data-act="tool-log-refresh">${icon('refresh')} 刷新</button>`;

  return `<div class="page-head">
      <div><p class="eyebrow">Toolbox</p><h1>工具管理</h1>
      <p class="sub">工具管理只接可以根据关键词查询的列表查询接口。工具绑定渠道与采集内容类型后，新建采集按渠道匹配工具，采集内容类型以工具配置为准。</p></div>
      <div class="head-actions">${tab === 'tools' ? `<button class="btn btn-primary" data-act="new-tool">${icon('plus')} 新增工具</button>` : ''}</div>
    </div>
    <div class="library-bar"><div class="segmented" role="group" aria-label="工具管理页签">${tabs}</div>${tab === 'logs' ? logFilters : ''}</div>
    ${tab === 'logs' ? `<div class="results-meta"><span>当前显示 <span class="rm-count">${logs.loaded ? fmt(logs.total) : '—'}</span> 条匹配结果</span><span>只保留最近 ${fmt(logs.kept || 2000)} 条</span></div>${toolLogsHtml()}` : body}
    ${tab === 'logs' ? '' : '<p class="matrix-note">配置中的密钥均以掩码展示。「测试连接」由后端校验配置是否完整。</p>'}`;
}

/* @doc REQ-008 R2/R3：渠道与采集内容类型在工具管理里配置，向导只读 */
async function toolConfigDrawer(id) {
  const t = state.tools.find((x) => String(x.id) === id);
  if (!t) return;
  const custom = t.kind === 'xhs_custom';
  const channels = custom ? [] : await toolsChannelCatalog();
  const cfg = t.config || {};
  const body = `<div class="form-grid">
    <div class="field full"><label>工具名称</label><input class="input" value="${esc(t.name)}" disabled></div>
    ${custom ? `
    <div class="field"><label for="tc-platform">绑定渠道</label><input class="input" id="tc-platform" value="${esc(platformOf(t.platform).name)}" disabled></div>
    <div class="field"><label for="tc-type">采集内容类型</label><input class="input" id="tc-type" value="${esc(typeLabel(t.contentType))}" disabled></div>
    <div class="field full"><label for="tc-base">网关地址</label>
      <input class="input" id="tc-base" value="${esc(cfg.baseUrl)}" placeholder="https://internal-api.retens.cn">
      <span class="hint">留空按默认第三方网关地址请求</span>
    </div>
    <div class="field full"><span class="hint">凭据取后端环境变量 XHS_API_KEY，账号由网关随机选择，无需在此填写。</span></div>` : `
    <div class="field"><label for="tc-platform">绑定渠道 <span class="req">*</span></label><select class="select" id="tc-platform" data-change="tc-platform">${toolChannelOptions(channels, t.platform)}</select><span class="hint">只列出有关键词列表查询接口的渠道</span></div>
    <div class="field"><label for="tc-type">采集内容类型 <span class="req">*</span></label><select class="select" id="tc-type">${toolTypeOptions(channels, t.platform, t.contentType)}</select><span class="hint">新建采集时不可更改，以工具配置为准</span></div>
    <div class="field full"><label for="tc-endpoint">查询接口</label><input class="input" id="tc-endpoint" value="${esc(toolEndpoint(t, channels))}" disabled><span class="hint">接口由渠道决定，改绑渠道后自动切换</span></div>
    <div class="field full"><label for="tc-base">Base URL</label><input class="input" id="tc-base" value="${esc(cfg.baseUrl)}"></div>
    <div class="field full"><label for="tc-key">访问密钥</label><input class="input" id="tc-key" value="${esc(cfg.key)}"></div>
    <div class="field"><label for="tc-limit">限流（次/分钟）</label><input class="input" type="number" id="tc-limit" value="${cfg.limit == null ? '' : cfg.limit}"></div>
    <div class="field"><label for="tc-conc">并发数</label><input class="input" type="number" id="tc-conc" value="${cfg.concurrency == null ? '' : cfg.concurrency}"></div>
    <div class="field full" style="flex-direction:row;align-items:center;justify-content:space-between;border:1px solid var(--line);border-radius:8px;padding:10px 12px">
      <span><span class="field-label">启用住宅代理</span><br><span class="hint">降低风控概率，按流量计费</span></span>
      <label class="switch"><input type="checkbox" id="tc-proxy" ${cfg.proxy ? 'checked' : ''}><span class="track"></span></label>
    </div>`}
  </div>`;
  openDrawer(`<div class="scrim" data-act="close-drawer"></div>
    <div class="drawer" role="dialog" aria-modal="true">
      <div class="drawer-head"><span class="dh-title">工具配置</span><span class="badge no-dot" style="margin-left:8px">${esc(t.vendor)}</span>
        <button class="icon-btn dh-close" data-act="close-drawer" aria-label="关闭">${icon('x')}</button></div>
      <div class="drawer-body">${body}</div>
      <div class="drawer-foot">
        <button class="btn" data-act="close-drawer">取消</button>
        <button class="btn btn-terra" data-act="tool-save" data-id="${t.id}" style="margin-left:auto">保存配置</button>
      </div>
    </div>`);
}

async function newToolModal() {
  const channels = await toolsChannelCatalog();
  const first = channels.length ? channels[0].platform : '';
  const body = `<div class="form-grid">
    <div class="field full"><label for="nt-name">工具名称 <span class="req">*</span></label><input class="input" id="nt-name" placeholder="如：小红书搜索接口"></div>
    <div class="field"><label for="nt-platform">绑定渠道 <span class="req">*</span></label><select class="select" id="nt-platform" data-change="nt-platform">${toolChannelOptions(channels, first)}</select><span class="hint">只列出有关键词列表查询接口的渠道</span></div>
    <div class="field"><label for="nt-type">采集内容类型 <span class="req">*</span></label><select class="select" id="nt-type">${toolTypeOptions(channels, first, '')}</select><span class="hint">新建采集时不可更改，以工具配置为准</span></div>
    <div class="field full"><label for="nt-endpoint">查询接口</label><input class="input" id="nt-endpoint" value="${esc(first ? channels[0].endpoint : '')}" disabled><span class="hint">接口由渠道决定，类型固定为关键词列表查询接口</span></div>
    <div class="field"><label for="nt-vendor">提供方</label><input class="input" id="nt-vendor" placeholder="官方 / 第三方 / 自建"></div>
    <div class="field"><label for="nt-key">密钥</label><input class="input" id="nt-key" placeholder="可留空"></div>
    <div class="field full"><label for="nt-base">Base URL</label><input class="input" id="nt-base" placeholder="https://"></div>
  </div>`;
  openModal(modalShell('新增工具', '接入一个可以根据关键词查询的列表查询接口，绑定渠道与采集内容类型后可在新建采集中选择', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="save-tool">添加工具</button>`));
}

/* ---------------- 用户与权限 ---------------- */
async function loadUsers() {
  const [users, roles, perms] = await Promise.all([
    API.get('/users'),
    API.get('/roles'),
    API.get('/meta/permissions')
  ]);
  state.users = users || [];
  state.roles = {};
  (roles || []).forEach((r) => { state.roles[r.role] = { label: r.label, desc: r.desc, perms: r.perms || [] }; });
  state.meta.perms = perms || [];
  state.usersLoaded = true;
}
ROUTE_LOADERS.users = loadUsers;

function mergeUser(updated) {
  if (!updated || updated.id == null) return;
  const i = state.users.findIndex((x) => String(x.id) === String(updated.id));
  if (i >= 0) state.users[i] = updated;
}

function usersView() {
  const head = `<div class="page-head">
      <div><p class="eyebrow">Access</p><h1>用户与权限</h1>
      <p class="sub">通过角色控制成员可见的模块与可执行的操作，登录状态由后端签发会话校验。</p></div>
      <div class="head-actions"><button class="btn btn-primary" data-act="new-user">${icon('plus')} 添加用户</button></div>
    </div>`;

  if (state.loadError.users) return head + errorHtml(state.loadError.users);
  if (!state.usersLoaded) return head + loadingHtml();

  const roles = state.roles || {};
  const roleKeys = Object.keys(roles);
  const perms = state.meta.perms || [];

  const rows = state.users.map((u) => {
    const isSelf = String(state.user.id) === String(u.id);
    return `<tr>
      <td>
        <div class="user-cell">
          <span class="avatar">${esc(String(u.name).slice(0, 1))}</span>
          <span><span class="uc-n">${esc(u.name)} ${u.online ? '<span class="online-pill">在线</span>' : ''}${isSelf ? '<span class="badge no-dot" style="height:16px;font-size:9px">我</span>' : ''}</span>
          <span class="uc-e">${esc(u.email)}</span></span>
        </div>
      </td>
      <td>
        <select class="select role-select" data-change="user-role" data-id="${u.id}" ${isSelf ? 'disabled title="不能修改自己的角色"' : ''}>
          ${roleKeys.map((k) => `<option value="${k}" ${u.role === k ? 'selected' : ''}>${esc(roles[k].label)}</option>`).join('')}
        </select>
      </td>
      <td><span class="badge ${u.status === 'active' ? 'ok' : 'idle'}">${u.status === 'active' ? '正常' : '已停用'}</span></td>
      <td class="num">${u.lastLogin ? fmtFull(u.lastLogin) : '尚未登录'}</td>
      <td>
        <label class="switch" aria-label="账号状态"><input type="checkbox" data-change="user-status" data-id="${u.id}" ${u.status === 'active' ? 'checked' : ''} ${isSelf ? 'disabled' : ''}><span class="track"></span></label>
      </td>
      <td class="row-act">
        <button class="btn btn-sm btn-ghost" data-act="edit-user" data-id="${u.id}">${icon('edit')} 修改</button>
        <button class="btn btn-sm btn-ghost" data-act="delete-user" data-id="${u.id}" ${isSelf ? 'disabled title="不能删除当前登录账号"' : ''}>${icon('trash')} 删除</button>
      </td>
    </tr>`;
  }).join('');

  const matrixRows = perms.map((p) => `<tr>
    <td><div class="pm-t">${esc(p.label)}</div><div class="pm-h">${esc(p.hint)}</div></td>
    ${roleKeys.map((rk) => {
      const checked = (roles[rk].perms || []).includes(p.key);
      return `<td>${rk === 'admin'
        ? `<span class="ro">全选</span>`
        : `<input type="checkbox" data-change="perm" data-role="${rk}" data-perm="${p.key}" ${checked ? 'checked' : ''} aria-label="${esc(roles[rk].label)} - ${esc(p.label)}">`}</td>`;
    }).join('')}
  </tr>`).join('');

  return head + `
    <div class="table-wrap"><table class="tbl" style="min-width:820px">
      <thead><tr><th>成员</th><th>角色</th><th>状态</th><th>最近登录</th><th>启用</th><th style="text-align:right">操作</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>

    <section class="card matrix-wrap">
      <div class="card-head"><h3>角色权限矩阵</h3><span class="more">修改后立即生效 · 管理员固定全选</span></div>
      <div class="table-wrap" style="border:0;border-radius:0;background:transparent;overflow-x:auto">
        <table class="matrix">
          <thead><tr><th>权限项</th>${roleKeys.map((k) => `<th>${esc(roles[k].label)}</th>`).join('')}</tr></thead>
          <tbody>${matrixRows}</tbody>
        </table>
      </div>
      <p class="matrix-note" style="padding:0 18px 16px">当前登录身份：${esc(state.user.name)} · ${esc(roleOf(state.user.role).label)}。修改角色权限会影响左侧导航的可见项。</p>
    </section>`;
}

function userModal(user) {
  const roles = state.roles || {};
  const keys = Object.keys(roles).filter((k) => k !== 'admin');
  const isSuper = !!user && user.role === 'admin';
  const roleKeys = isSuper ? ['admin'] : keys;
  const roleOpts = roleKeys.map((k) => `<option value="${k}" ${user && user.role === k ? 'selected' : ''}>${esc(roles[k].label)}</option>`).join('');
  const body = `<div class="form-grid">
    <div class="field"><label for="nu-email">账号 <span class="req">*</span></label><input class="input" id="nu-email" type="email" placeholder="name@glint.studio" value="${user ? esc(user.email) : ''}"></div>
    <div class="field"><label for="nu-name">姓名 <span class="req">*</span></label><input class="input" id="nu-name" placeholder="如：沈知远" value="${user ? esc(user.name) : ''}"></div>
    <div class="field"><label for="nu-pwd">密码 ${user ? '' : '<span class="req">*</span>'}</label><input class="input" id="nu-pwd" type="password" autocomplete="new-password" placeholder="${user ? '留空表示不修改' : '设置登录密码'}"></div>
    <div class="field"><label for="nu-role">角色</label><select class="select" id="nu-role" ${isSuper ? 'disabled title="超级管理员的角色不可修改"' : ''}>${roleOpts}</select></div>
    <div class="field full"><span class="hint">${isSuper
      ? '超级管理员固定拥有全部权限，角色不可修改。'
      : keys.map((k) => esc(roles[k].label) + '：' + esc(roles[k].desc || '')).join('；')}</span></div>
  </div>`;
  openModal(modalShell(user ? '修改用户' : '添加用户',
    user ? '可修改账号、姓名、密码与角色；密码留空表示不改' : '设置登录账号、密码与角色，保存后可直接登录',
    body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="save-user" ${user ? `data-id="${user.id}"` : ''}>${user ? '保存修改' : '添加用户'}</button>`));
}

/* ---------------- 事件 ---------------- */
Object.assign(H, {
  'tool-tab': async (el) => {
    const tab = el.dataset.v === 'logs' ? 'logs' : 'tools';
    if (state.toolLogs.tab === tab) return;
    state.toolLogs.tab = tab;
    if (tab === 'logs') await toolLogsReload();
    else if (currentRoute() === 'tools') renderPage();
  },
  'tool-log-refresh': () => toolLogsReload(),
  'tool-test': async (el) => {
    const id = el.dataset.id;
    const tool = state.tools.find((x) => String(x.id) === String(id));
    if (!tool) return;
    el.disabled = true;
    const old = el.innerHTML;
    el.innerHTML = `${icon('refresh')} 测试中…`;
    try {
      const updated = await API.post(`/tools/${id}/test`);
      mergeTool(updated);
      // @doc REQ-012 R7：提示文案以服务端探测结果为准
      const name = (updated && updated.name) || tool.name;
      const message = API.lastMessage;
      if (updated && updated.status === 'ok') toast(`${name} ${message || '连接正常'}`, 'ok');
      else if (updated && updated.status === 'warn') toast(`${name} ${message || '需关注'}`, 'warn');
      else toast(`${name} ${message || '连接失败'}`, 'err');
    } catch (e) {} finally {
      el.disabled = false;
      el.innerHTML = old;
      if (currentRoute() === 'tools') renderPage();
    }
  },
  'tool-config': (el) => toolConfigDrawer(el.dataset.id),
  'tool-save': async (el) => {
    const id = el.dataset.id;
    const custom = state.tools.some((t) => String(t.id) === id && t.kind === 'xhs_custom');
    const payload = { config: {} };
    if (custom) {
      payload.config.baseUrl = $('#tc-base').value.trim();
    } else {
      const key = $('#tc-key').value.trim();
      payload.platform = $('#tc-platform').value;
      payload.contentType = $('#tc-type').value;
      if (!payload.platform || !payload.contentType) { toast('请选择绑定渠道与采集内容类型', 'err'); return; }
      payload.config = {
        baseUrl: $('#tc-base').value.trim(),
        key,
        limit: Number($('#tc-limit').value) || 0,
        concurrency: Number($('#tc-conc').value) || 1,
        proxy: $('#tc-proxy').checked
      };
    }
    try {
      const updated = await API.patch(`/tools/${id}`, payload);
      mergeTool(updated);
    } catch (e) { return; }
    closeDrawer();
    renderPage();
    toast('工具配置已保存');
  },
  'new-tool': () => newToolModal(),
  'save-tool': async () => {
    const name = $('#nt-name').value.trim();
    const platform = $('#nt-platform').value;
    const contentType = $('#nt-type').value;
    if (!name) { toast('请填写工具名称', 'err'); return; }
    if (!platform || !contentType) { toast('请选择绑定渠道与采集内容类型', 'err'); return; }
    const config = {};
    const baseUrl = $('#nt-base').value.trim();
    const key = $('#nt-key').value.trim();
    if (baseUrl) config.baseUrl = baseUrl;
    if (key) config.key = key;
    try {
      const created = await API.post('/tools', {
        name,
        vendor: $('#nt-vendor').value.trim(),
        kind: 'api',
        platform,
        contentType,
        config
      });
      state.tools.push(created);
    } catch (e) { return; }
    closeModal();
    renderPage();
    toast('工具已添加');
  },
  'new-user': () => userModal(),
  'edit-user': (el) => {
    const u = state.users.find((x) => String(x.id) === String(el.dataset.id));
    if (u) userModal(u);
  },
  'delete-user': (el) => {
    const u = state.users.find((x) => String(x.id) === String(el.dataset.id));
    if (!u) return;
    openModal(modalShell('删除用户', `确认删除「${esc(u.name)}」？`,
      `<p class="sub">账号 ${esc(u.email)} 删除后无法登录，且不可恢复。</p>`,
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="confirm-delete-user" data-id="${u.id}">删除用户</button>`));
  },
  'confirm-delete-user': async (el) => {
    const id = el.dataset.id;
    const u = state.users.find((x) => String(x.id) === String(id));
    try { await API.del(`/users/${id}`); } catch (e) { return; }
    closeModal();
    try { await loadUsers(); } catch (e) {}
    renderPage();
    toast(`用户 ${u ? u.email : id} 已删除`);
  },
  'save-user': async (el) => {
    const id = el.dataset.id;
    const email = $('#nu-email').value.trim();
    const name = $('#nu-name').value.trim();
    const password = $('#nu-pwd').value;
    const role = $('#nu-role').value;
    if (!email || !name) { toast('请填写账号与姓名', 'err'); return; }
    if (!id && !password) { toast('请设置登录密码', 'err'); return; }
    try {
      if (id) await API.put(`/users/${id}`, { name, email, role, password });
      else await API.post('/users', { name, email, password, role });
    } catch (e) { return; }
    closeModal();
    const isSelf = !!id && String(id) === String(state.user.id);
    if (isSelf) { try { setSession(await API.get('/auth/me')); } catch (e) {} }
    try { await loadUsers(); } catch (e) {}
    if (isSelf) render(); else renderPage();
    toast(id ? `用户 ${email} 已更新` : `用户 ${email} 已添加`);
  }
});

CHANGE_HANDLERS['tc-platform'] = (el) => syncToolBinding('tc', el.value);
CHANGE_HANDLERS['nt-platform'] = (el) => syncToolBinding('nt', el.value);

/* @doc REQ-036 R9：仅看失败与来源筛选变更后重新拉取日志 */
CHANGE_HANDLERS['tool-log-failed'] = (el) => {
  state.toolLogs.failed = !!el.checked;
  toolLogsReload();
};

CHANGE_HANDLERS['tool-log-source'] = (el) => {
  state.toolLogs.source = el.value || '';
  toolLogsReload();
};

CHANGE_HANDLERS['tool-enabled'] = async (el) => {
  const id = el.dataset.id;
  const t = state.tools.find((x) => String(x.id) === id);
  if (!t) return;
  try {
    const updated = await API.patch(`/tools/${id}/enabled`, { enabled: el.checked });
    mergeTool(updated);
    toast(`${updated.name} 已${updated.enabled ? '启用' : '停用'}`);
  } catch (e) {}
  if (currentRoute() === 'tools') renderPage();
};

CHANGE_HANDLERS['user-role'] = async (el) => {
  const id = el.dataset.id;
  const u = state.users.find((x) => String(x.id) === id);
  if (!u) return;
  try {
    const updated = await API.patch(`/users/${id}/role`, { role: el.value });
    mergeUser(updated);
  } catch (e) { renderPage(); return; }
  renderPage();
  toast(`${u.name} 的角色已调整为「${roleOf(el.value).label}」`);
};

CHANGE_HANDLERS['user-status'] = async (el) => {
  const id = el.dataset.id;
  const u = state.users.find((x) => String(x.id) === id);
  if (!u) return;
  try {
    const updated = await API.patch(`/users/${id}/status`, { status: el.checked ? 'active' : 'disabled' });
    mergeUser(updated);
  } catch (e) { renderPage(); return; }
  renderPage();
  toast(`${u.name} 账号已${el.checked ? '启用' : '停用'}`);
};

CHANGE_HANDLERS['perm'] = async (el) => {
  const { role, perm } = el.dataset;
  const r = state.roles && state.roles[role];
  if (!r) return;
  const perms = el.checked
    ? Array.from(new Set([...(r.perms || []), perm]))
    : (r.perms || []).filter((p) => p !== perm);
  try {
    const updated = await API.put(`/roles/${role}/perms`, { perms });
    if (updated && updated.role) state.roles[role] = { label: updated.label, desc: updated.desc, perms: updated.perms || [] };
    else state.roles[role].perms = perms;
  } catch (e) { renderPage(); return; }
  const def = (state.meta.perms || []).find((p) => p.key === perm);
  toast(`「${r.label}」的「${def ? def.label : perm}」权限已更新`);
  if (state.user.role === role) {
    try { setSession(await API.get('/auth/me')); } catch (e) {}
    render();
  } else {
    renderPage();
  }
};

/* ---------------- 采集批次 ---------------- */
/* @doc REQ-013 R13/R15：批次列表、详情、暂停与继续；执行中的批次自动刷新 */
const BATCH_TABS = [
  ['all', '全部'], ['running', '运行中'], ['paused', '已暂停'],
  ['done', '已完成'], ['partial_done', '部分完成'], ['failed', '已失败']
];
const BATCH_AI_STATUS = {
  pending: { label: '待初筛', cls: 'idle' },
  pass: { label: 'AI 通过', cls: 'ok' },
  fail: { label: 'AI 不通过', cls: 'fail' },
  timeout: { label: 'AI 超时', cls: 'warn' }
};
const BATCH_JOB_STATUS = { running: '执行中', done: '已完成', partial_done: '部分完成', failed: '失败', paused: '已暂停' };
const BATCH_STOP_REASON = {
  target_reached: '达到采集上限', upstream_exhausted: '上游结果已耗尽',
  page_cap: '达到请求页数预算', cursor_stalled: '分页游标停滞或循环',
  parse_error: '响应解析失败', upstream_error: '上游请求失败', paused: '已暂停，尚未结单'
};

let batchPollTimer = null;

function batchDuration(sec) {
  if (sec == null) return '—';
  const s = Math.max(0, Number(sec) || 0);
  if (s < 60) return `${s} 秒`;
  if (s < 3600) return `${Math.floor(s / 60)} 分 ${s % 60} 秒`;
  return `${Math.floor(s / 3600)} 小时 ${Math.floor((s % 3600) / 60)} 分`;
}

function batchMerge(updated) {
  if (!updated || updated.id == null) return;
  const i = state.batches.items.findIndex((x) => String(x.id) === String(updated.id));
  if (i >= 0) state.batches.items[i] = updated;
}

function batchDrawerOpenFor(id) {
  const root = $('#drawer-root');
  return !!(root && root.innerHTML && state.batches.detail && state.batches.detail.batch
    && String(state.batches.detail.batch.id) === String(id));
}

/* 执行中的批次每 5 秒刷新一次列表；离开页面或有浮层打开时不刷新 */
function batchSchedulePoll() {
  clearTimeout(batchPollTimer);
  if (currentRoute() !== 'batches' || !state.user) return;
  if (!state.batches.items.some((x) => x.status === 'running')) return;
  batchPollTimer = setTimeout(() => {
    if (currentRoute() !== 'batches' || !state.user) return;
    if ($('#drawer-root').innerHTML || $('#modal-root').innerHTML) { batchSchedulePoll(); return; }
    loadRoute('batches');
  }, 5000);
}

async function loadBatches() {
  const b = state.batches;
  const data = await API.get('/collect/batches', { status: b.status, page: b.page, size: b.size });
  b.items = (data && data.items) || [];
  b.total = (data && data.total) || 0;
  b.counts = (data && data.counts) || {};
  b.loaded = true;
  batchSchedulePoll();
}
ROUTE_LOADERS.batches = loadBatches;

async function batchReload() {
  try {
    await loadBatches();
    delete state.loadError.batches;
  } catch (e) {
    state.loadError.batches = (e && e.message) || '接口请求失败';
  }
  if (currentRoute() === 'batches') renderPage();
}

/* 预设执行后的提示只在采集批次页保留，离开即清 */
window.addEventListener('hashchange', () => {
  if (currentRoute() !== 'batches') state.batches.notice = null;
});

function batchNoticeHtml() {
  const n = state.batches.notice;
  if (!n) return '';
  const lines = (n.lines || []).map((t) => `<div>${esc(t)}</div>`).join('');
  return `<div class="review-tip"><span class="rt-dot"></span>
    <div><div><b>${esc(n.title)}</b></div>${lines ? `<div class="sec-hint" style="margin-top:4px">${lines}</div>` : ''}</div>
    <button class="btn btn-sm btn-ghost" data-act="batch-notice-clear" style="margin-left:auto">${icon('x')} 知道了</button>
  </div>`;
}

function batchSummaryHtml() {
  const c = state.batches.counts || {};
  const cell = (n, label) => `<div class="bsum"><div class="bs-n">${fmt(n || 0)}</div><div class="bs-l">${label}</div></div>`;
  return `<div class="batch-summary">${BATCH_TABS.map(([key, label]) => cell(c[key], label)).join('')}</div>`;
}

function batchCountsText(counts) {
  const c = counts || {};
  return `请求 ${fmt(c.requestedPages || 0)} 页 · 解析 ${fmt(c.parsed || 0)} · 处理 ${fmt(c.processed || 0)} · 过滤 ${fmt(c.filtered || 0)} · 去重 ${fmt(c.deduplicated || 0)} · 新增 ${fmt(c.inserted || 0)}`;
}

function batchDiagnosticsHtml(d, status, detail = false) {
  if (!d) return `<div class="sec-hint">${status === 'running' ? '尚未保存采集诊断' : status === 'paused' ? '已暂停，尚未保存停止原因' : '历史记录未保存停止原因'}</div>`;
  const reason = BATCH_STOP_REASON[d.stopReason] || (d.stopReason ? '未知停止原因' : '采集执行中');
  const reached = d.targetReached ? '已达采集上限' : '未达采集上限';
  const keywords = detail ? (d.keywords || []).map((k) => `<div class="rev-block">
    <div class="ir-t">${esc(k.keyword)} · ${esc(BATCH_STOP_REASON[k.stopReason] || '未执行或执行中')}</div>
    <div class="sec-hint">${esc(batchCountsText(k.counts))}</div></div>`).join('') : '';
  return `<div class="sec-hint">${esc(reason)} · ${reached}</div>
    <div class="sec-hint">${esc(batchCountsText(d.counts))}</div>
    ${detail ? `<p class="sec-hint">每关键词最多请求 ${fmt(d.pageLimit)} 页；暂停后继续不重置预算。${d.completeHistory === false ? '仅含本次诊断启用后的统计，不含历史处理次数。' : ''}</p>${keywords}` : ''}`;
}

function batchRowHtml(b) {
  const p = platformOf(b.platform);
  const canRun = can('collect.run');
  return `<tr class="rev-row" data-act="batch-open" data-id="${b.id}">
    <td>
      <div class="batch-name">${esc(b.name)}</div>
      <div class="batch-sub">#${b.id} · ${esc(b.toolName || '—')} · ${esc(b.owner || '—')}${b.presetId ? ` · 预设 #${b.presetId}` : ''}</div>
      ${b.error ? `<div class="hum-note" style="margin-top:5px">${esc(b.error)}</div>` : ''}
    </td>
    <td><span class="badge no-dot" style="background:${p.tint};color:${p.color};border-color:transparent">${esc(p.name)}</span><div class="t-meta" style="margin-top:4px">${typeLabel(b.type)}</div></td>
    <td style="min-width:200px">${progressHtml(b)}<div class="t-meta">已采 ${fmt(b.collected)} / 上限 ${fmt(b.total)}</div>${batchDiagnosticsHtml(b.diagnostics, b.status)}</td>
    <td>${statusBadge(b.status)}</td>
    <td><div class="ai-model">${esc(b.aiModel || '未启用模型')}</div>${b.promptVersion ? `<div class="ai-model">提示词 ${esc(b.promptVersion)}</div>` : ''}</td>
    <td class="num">${fmtTime(b.startedAt || b.createdAt)}<div class="t-meta">${b.duration == null ? '' : `耗时 ${batchDuration(b.duration)}`}</div></td>
    <td>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        <button class="btn btn-sm" data-act="batch-open" data-id="${b.id}">详情</button>
        ${canRun && b.status === 'running' ? `<button class="btn btn-sm btn-ghost" data-act="batch-pause" data-id="${b.id}">${icon('pause')} 暂停</button>` : ''}
        ${canRun && b.status === 'paused' ? `<button class="btn btn-sm btn-terra" data-act="batch-resume" data-id="${b.id}">${icon('play')} 继续</button>` : ''}
        ${canRun && b.status === 'failed' ? `<button class="btn btn-sm btn-ghost" data-act="batch-delete" data-id="${b.id}">${icon('trash')} 删除</button>` : ''}
      </div>
    </td>
  </tr>`;
}

function batchPagerHtml() {
  const b = state.batches;
  const pages = Math.max(1, Math.ceil(b.total / b.size));
  const nums = [];
  for (let i = Math.max(1, b.page - 2); i <= Math.min(pages, b.page + 2); i += 1) nums.push(i);
  return `<div class="pager">
    <span class="pg-info">第 ${b.page} / ${pages} 页 · 每页 ${b.size} 条</span>
    <span class="pg-sep"></span>
    <button class="pg" data-act="batch-page" data-v="prev" aria-label="上一页" ${b.page <= 1 ? 'disabled' : ''}>${icon('left')}</button>
    ${nums.map((n) => `<button class="pg ${n === b.page ? 'on' : ''}" data-act="batch-page" data-v="${n}">${n}</button>`).join('')}
    <button class="pg" data-act="batch-page" data-v="next" aria-label="下一页" ${b.page >= pages ? 'disabled' : ''}>${icon('right')}</button>
  </div>`;
}

function batchResultsHtml() {
  const b = state.batches;
  if (!b.items.length) {
    return `<div class="empty">${icon('stack')}<h4>没有匹配的批次</h4>
      <p>${b.status === 'all' ? '新建采集或执行条件预设后，批次会出现在这里。' : '换个状态筛选再看看。'}</p>
      ${can('collect.view') ? `<a class="btn btn-sm" href="#/collect">${icon('radar')} 新建采集</a>` : ''}</div>`;
  }
  return `<div class="rev-table"><table class="tbl">
      <thead><tr><th>批次</th><th>渠道</th><th>已采 / 上限与诊断</th><th>状态</th><th>初筛模型</th><th>开始时间</th><th>操作</th></tr></thead>
      <tbody>${b.items.map(batchRowHtml).join('')}</tbody>
    </table></div>
    ${batchPagerHtml()}`;
}

function batchesView() {
  const b = state.batches;
  const head = `<div class="page-head">
    <div><p class="eyebrow">Batches</p><h1>采集批次</h1>
    <p class="sub">批次建好即在后台采集；采到的内容先落审核表，过 AI 初筛后再人工复筛。采集上限不保证上游提供足量唯一结果。</p></div>
    <div class="head-actions">
      <button class="btn" data-act="batch-refresh">${icon('refresh')} 刷新</button>
      ${can('collect.view') ? `<a class="btn btn-primary" href="#/collect">${icon('radar')} 新建采集</a>` : ''}
    </div>
  </div>`;
  if (state.loadError.batches) return head + errorHtml(state.loadError.batches);
  if (!b.loaded) return head + loadingHtml();
  const tabs = BATCH_TABS.map(([key, label]) => {
    const n = b.counts[key];
    return `<button class="${b.status === key ? 'on' : ''}" data-act="batch-tab" data-v="${key}">${label}${n == null ? '' : ` ${fmt(n)}`}</button>`;
  }).join('');
  return `${head}
  ${batchNoticeHtml()}
  ${batchSummaryHtml()}
  <div class="library-bar"><div class="segmented" role="group" aria-label="批次状态">${tabs}</div></div>
  <div class="results-meta"><span>当前显示 <span class="rm-count">${fmt(b.total)}</span> 条匹配结果</span>
    ${b.status !== 'all' ? `<button class="btn btn-ghost btn-sm clear" data-act="batch-clear-status">${icon('x')} 清除筛选</button>` : ''}</div>
  ${batchResultsHtml()}`;
}

function batchDrawerHtml(d) {
  const b = d.batch || {};
  const p = platformOf(b.platform);
  const jobs = d.jobs || [];
  const groups = d.ai || [];
  const canRun = can('collect.run');
  const conds = b.filters || {};
  const condRows = Object.keys(conds)
    .filter((k) => conds[k] !== '' && conds[k] != null)
    .map((k) => `<div><dt>${esc(k)}</dt><dd>${esc(String(conds[k]))}</dd></div>`).join('');
  const jobRows = jobs.map((j) => `<div class="item-row">
      <span class="ic" style="background:${p.tint}"></span>
      <div style="min-width:0">
        <div class="ir-t">任务 #${j.id} · ${esc(platformOf(j.channel).name)}</div>
        <div class="ir-s">${esc(BATCH_JOB_STATUS[j.status] || j.status || '—')}${j.error ? ` · ${esc(j.error)}` : ''}</div>
        <div class="sec-hint">已采 ${fmt(j.collected)} · 累计处理条目 ${fmt(j.total)} 次（非目标数）</div>
        ${batchDiagnosticsHtml(j.diagnostics, j.status, true)}
      </div>
    </div>`).join('');
  const aiBlocks = groups.map((g) => {
    const samples = (g.samples || []).map((it) => {
      const st = BATCH_AI_STATUS[(it.ai || {}).status] || BATCH_AI_STATUS.pending;
      return `<div class="item-row">
        <span class="ic" style="background:${coverGradient(it.cover || 0)}"></span>
        <div style="min-width:0">
          <div class="ir-t">${esc(it.title)}</div>
          <div class="ir-s">${esc((it.ai || {}).reason || '—')}</div>
        </div>
        <span class="ir-r"><span class="badge ${st.cls}">${st.label}</span></span>
      </div>`;
    }).join('');
    return `<div class="rev-block">
      <div class="rb-head"><h4>${icon('bot')} ${esc(g.model)}</h4><span class="ai-pv">${esc(g.promptVersion || '-')}</span></div>
      <div class="mdist-stat">共 ${fmt(g.total)} 条 · 通过 ${fmt(g.pass)} · 不通过 ${fmt(g.fail)} · 超时 ${fmt(g.timeout)} · 待初筛 ${fmt(g.pending)}</div>
      <div class="mdist-stat">通过率 ${g.passRate == null ? '—' : `${Math.round(g.passRate * 100)}%`}${g.provider ? `<span class="mdist-sub">${esc(g.provider)}</span>` : ''}</div>
      ${samples}
    </div>`;
  }).join('');
  return `<div class="scrim" data-act="close-drawer"></div>
  <div class="drawer" role="dialog" aria-modal="true" aria-label="批次详情">
    <div class="drawer-head">
      <span class="dh-title">批次详情</span>
      <span class="badge no-dot" style="margin-left:8px;background:${p.tint};color:${p.color};border-color:transparent">${esc(p.name)}</span>
      ${statusBadge(b.status)}
      <button class="icon-btn dh-close" data-act="close-drawer" aria-label="关闭">${icon('x')}</button>
    </div>
    <div class="drawer-body">
      <h2 class="detail-title">${esc(b.name)}</h2>
      <div class="detail-sub"><span>#${b.id}</span><span>·</span><span>${typeLabel(b.type)}</span><span>·</span><span>${esc(b.toolName || '—')}</span><span>·</span><span>${esc(b.owner || '—')}</span>${b.presetId ? `<span>·</span><span>预设 #${b.presetId}</span>` : ''}</div>
      <div class="batch-detail-grid">
        <div class="bdg"><div class="k">已采 / 上限</div><div class="v mono">${fmt(b.collected)} / ${fmt(b.total)}</div></div>
        <div class="bdg"><div class="k">耗时</div><div class="v">${batchDuration(b.duration)}</div></div>
        <div class="bdg"><div class="k">开始</div><div class="v mono">${fmtTime(b.startedAt)}</div></div>
        <div class="bdg"><div class="k">结束</div><div class="v mono">${fmtTime(b.finishedAt)}</div></div>
      </div>
      ${progressHtml(d.progress || b)}
      <section class="detail-sec"><h4>停止原因与统计</h4>${batchDiagnosticsHtml(b.diagnostics, b.status)}<p class="sec-hint">${fmt(b.total)} 是采集上限，不保证上游有 ${fmt(b.total)} 个唯一结果；正常耗尽不等于已达上限。</p></section>
      ${b.error ? `<div class="batch-warn">${icon('alert')} ${esc(b.error)}</div>` : ''}
      <section class="detail-sec"><h4>查询条件</h4><dl class="detail-grid">${condRows || '<div><dt>—</dt><dd>未记录</dd></div>'}</dl></section>
      <section class="detail-sec"><h4>采集任务（${jobs.length}）</h4>${jobRows || '<p class="sec-hint">暂无任务记录</p>'}</section>
      <section class="detail-sec"><h4>AI 初筛（按模型 + 提示词版本）</h4><div class="rev-detail-blocks">${aiBlocks || '<p class="sec-hint">该批次还没有审核项</p>'}</div></section>
      <section class="detail-sec"><h4>查询接口</h4><div class="url-box">${icon('link')}<span>${esc(b.endpoint || '—')}</span></div></section>
    </div>
    <div class="drawer-foot">
      ${canRun && b.status === 'running' ? `<button class="btn" data-act="batch-pause" data-id="${b.id}">${icon('pause')} 暂停</button>` : ''}
      ${canRun && b.status === 'paused' ? `<button class="btn btn-terra" data-act="batch-resume" data-id="${b.id}">${icon('play')} 继续</button>` : ''}
      <button class="btn" data-act="batch-detail-refresh" data-id="${b.id}">${icon('refresh')} 刷新</button>
      ${can('library.view') ? `<button class="btn" data-act="batch-review" data-id="${b.id}">${icon('edit')} 查看审核项</button>` : ''}
      <button class="btn btn-ghost" data-act="close-drawer" style="margin-left:auto">关闭</button>
    </div>
  </div>`;
}

async function batchOpenDrawer(id) {
  let data;
  try { data = await API.get(`/collect/batches/${id}`); } catch (e) { return; }
  state.batches.detail = data;
  openDrawer(batchDrawerHtml(data));
}

Object.assign(H, {
  'batch-refresh': () => loadRoute('batches'),
  'batch-tab': (el) => {
    state.batches.status = el.dataset.v;
    state.batches.page = 1;
    batchReload();
  },
  'batch-page': (el) => {
    const b = state.batches;
    const pages = Math.max(1, Math.ceil(b.total / b.size));
    const v = el.dataset.v;
    const next = v === 'prev' ? b.page - 1 : v === 'next' ? b.page + 1 : Number(v);
    if (next < 1 || next > pages || next === b.page) return;
    b.page = next;
    batchReload();
  },
  'batch-clear-status': () => {
    state.batches.status = 'all';
    state.batches.page = 1;
    batchReload();
  },
  'batch-notice-clear': () => { state.batches.notice = null; renderPage(); },
  'batch-open': (el) => batchOpenDrawer(el.dataset.id),
  'batch-detail-refresh': (el) => batchOpenDrawer(el.dataset.id),
  'batch-pause': async (el) => {
    const id = el.dataset.id;
    el.disabled = true;
    let updated;
    try { updated = await API.post(`/collect/batches/${id}/pause`); } catch (e) { el.disabled = false; return; }
    batchMerge(updated);
    toast('批次已暂停');
    if (batchDrawerOpenFor(id)) batchOpenDrawer(id);
    batchReload();
  },
  'batch-resume': async (el) => {
    const id = el.dataset.id;
    el.disabled = true;
    let updated;
    try { updated = await API.post(`/collect/batches/${id}/resume`); } catch (e) { el.disabled = false; return; }
    batchMerge(updated);
    toast('批次已继续');
    if (batchDrawerOpenFor(id)) batchOpenDrawer(id);
    batchReload();
  },
  'batch-review': (el) => {
    const r = state.review;
    r.status = 'all'; r.presetId = 'all'; r.batchId = String(el.dataset.id); r.q = ''; r.page = 1; r.selected = [];
    closeDrawer();
    location.hash = '#/review';
  },
  'batch-delete': (el) => {
    const b = state.batches.items.find((x) => String(x.id) === String(el.dataset.id));
    if (!b) return;
    openModal(modalShell('删除批次', `确认删除「${esc(b.name)}」？`,
      `<p class="sub">批次 #${b.id} 的采集任务与全部审核项会一并删除，且不可恢复；素材库中已入库的素材保留。</p>`,
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="confirm-delete-batch" data-id="${b.id}">删除批次</button>`));
  },
  'confirm-delete-batch': async (el) => {
    const id = el.dataset.id;
    el.disabled = true;
    try { await API.del(`/collect/batches/${id}`); } catch (e) { el.disabled = false; return; }
    closeModal();
    if (state.batches.items.length === 1 && state.batches.page > 1) state.batches.page -= 1;
    await batchReload();
    toast('批次已删除');
  }
});
