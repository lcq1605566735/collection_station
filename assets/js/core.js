/* =========================================================
   GLINT · 拾光采集台 — 原型核心（状态 / 图标 / 骨架 / 登录 / 概览）
   ========================================================= */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = (n) => Number(n || 0).toLocaleString('zh-CN');

const H = {};
window.CHANGE_HANDLERS = {};
window.INPUT_HANDLERS = {};

const COVERS = [
  ['#ffd3da', '#ff2442'], ['#e3e5ea', '#4a5058'], ['#ffe9c2', '#d99a1e'], ['#d7e4f7', '#3b6fb6'],
  ['#ffe0dd', '#d92d20'], ['#d6ecf2', '#2a7f95'], ['#e6e7ea', '#5b616b'], ['#ffe9d6', '#c9702a']
];

const BATCH_STATUS = {
  running: { label: '运行中', cls: 'run', bar: 'run' },
  done: { label: '已完成', cls: 'ok', bar: '' },
  partial_done: { label: '部分完成', cls: 'warn', bar: 'pause' },
  failed: { label: '已失败', cls: 'fail', bar: 'fail' },
  paused: { label: '已暂停', cls: 'warn', bar: 'pause' }
};

const NAV = [
  { route: 'dashboard', label: '概览', icon: 'grid',    perm: 'library.view' },
  { route: 'library',   label: '素材库', icon: 'layers',  perm: 'library.view' },
  { route: 'viral',     label: '爆款库', icon: 'star',    perm: 'library.view' },
  { route: 'breakdown', label: '爆款拆解', icon: 'spark', perm: 'library.view' },
  { route: 'collect',   label: '新建采集', icon: 'radar', perm: 'collect.view' },
  { route: 'presets',   label: '条件预设', icon: 'spark', perm: 'collect.view' },
  { route: 'keywords',  label: '关键词库', icon: 'tag',   perm: 'collect.view' },
  { route: 'review',    label: '采集审核', icon: 'edit',  perm: 'library.view' },
  { route: 'batches',   label: '采集批次', icon: 'stack', perm: 'batch.view' },
  { route: 'tools',     label: '工具管理', icon: 'wrench',perm: 'tools.manage' },
  { route: 'models',    label: '模型管理', icon: 'spark', perm: 'tools.manage' },
  { route: 'apis',      label: '开放 API', icon: 'link',  perm: 'tools.manage' },
  { route: 'users',     label: '用户与权限', icon: 'users', perm: 'users.manage' }
];

function loadUser() {
  try { return JSON.parse(localStorage.getItem('glint_user') || 'null'); } catch (e) { return null; }
}

function materialList(view = 'grid') {
  return {
    filters: { q: '', platform: 'all', type: 'all', tag: 'all', batch: 'all', decomposition: 'all', sort: 'new', view },
    items: [], total: 0, page: 1, size: 24, loaded: false, byId: {}, request: 0, detailRequest: 0
  };
}

const state = {
  user: loadUser(),
  library: materialList(), viral: materialList(), breakdown: null,
  get materials() { return currentRoute() === 'viral' ? this.viral : this.library; },
  get filters() { return this.materials.filters; },
  newTags: [],
  meta: { platforms: [], tags: [], perms: [] },
  metaLoaded: false,
  roles: null,
  overview: null,
  tools: [], toolsLoaded: false,
  // @doc REQ-036：工具管理页签与接口调用日志
  toolLogs: { tab: 'tools', items: [], total: 0, kept: 0, failed: false, source: '', loaded: false },
  collect: null, collectSchema: null,
  models: [], modelsLoaded: false,
  screenPrompt: null, screenPromptDraft: null,
  breakdownSetting: null, breakdownPromptDraft: null,
  apiKeys: [], endpoints: [], apisLoaded: false,
  users: [], usersLoaded: false,
  presets: { items: [], loaded: false },
  keywords: { tab: 'keywords', items: [], total: 0, page: 1, size: 20, q: '', categoryId: '', categories: [], loaded: false },
  review: { items: [], total: 0, page: 1, size: 20, counts: {}, modelDistribution: [], loaded: false, status: 'all', presetId: 'all', batchId: '', q: '', selected: [] },
  batches: { items: [], total: 0, page: 1, size: 20, counts: {}, status: 'all', loaded: false, notice: null },
  loadError: {}
};

/* 切换账号时清空所有接口缓存，避免上一位用户的数据残留 */
function resetCaches() {
  state.library = materialList(state.library.filters.view);
  state.viral = materialList(state.viral.filters.view);
  state.breakdown = null;
  state.newTags = [];
  state.meta = { platforms: [], tags: [], perms: [] };
  state.metaLoaded = false;
  state.roles = null;
  state.overview = null;
  state.tools = []; state.toolsLoaded = false;
  state.toolLogs = { tab: 'tools', items: [], total: 0, kept: 0, failed: false, source: '', loaded: false };
  state.collect = null; state.collectSchema = null;
  state.models = []; state.modelsLoaded = false;
  state.screenPrompt = null; state.screenPromptDraft = null;
  state.breakdownSetting = null; state.breakdownPromptDraft = null;
  state.apiKeys = []; state.endpoints = []; state.apisLoaded = false;
  state.users = []; state.usersLoaded = false;
  state.presets = { items: [], loaded: false };
  state.keywords = { tab: 'keywords', items: [], total: 0, page: 1, size: 20, q: '', categoryId: '', categories: [], loaded: false };
  state.review = { items: [], total: 0, page: 1, size: 20, counts: {}, modelDistribution: [], loaded: false, status: 'all', presetId: 'all', batchId: '', q: '', selected: [] };
  state.batches = { items: [], total: 0, page: 1, size: 20, counts: {}, status: 'all', loaded: false, notice: null };
  state.loadError = {};
}

/* ---------------- 图标 ---------------- */
const ICONS = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
  radar: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><path d="M12 12l6.5-6.5"/><circle cx="12" cy="12" r=".8" fill="currentColor" stroke="none"/>',
  stack: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v6c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-6"/><path d="M4.5 11.5v6c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-6"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 000 1.4l1.6 1.6a1 1 0 001.4 0l3.77-3.77a6 6 0 01-7.94 7.94l-6.91 6.91a2.12 2.12 0 01-3-3l6.91-6.91a6 6 0 017.94-7.94l-3.76 3.76z"/>',
  users: '<path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/>',
  bell: '<path d="M18 8a6 6 0 10-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M10 21h4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  chevron: '<path d="M6 9l6 6 6-6"/>',
  left: '<path d="M15 18l-6-6 6-6"/>',
  right: '<path d="M9 6l6 6-6 6"/>',
  logout: '<path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
  link: '<path d="M10 13a5 5 0 007.07 0l2.83-2.83a5 5 0 00-7.07-7.07L11 5"/><path d="M14 11a5 5 0 00-7.07 0L4.1 13.83a5 5 0 007.07 7.07L13 19"/>',
  copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/>',
  star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 9.5l6.1-.9L12 3z"/>',
  play: '<path d="M7 4l13 8-13 8V4z"/>',
  pause: '<path d="M7 4h4v16H7zM14 4h4v16h-4z"/>',
  refresh: '<path d="M21 12a9 9 0 01-9 9 9 9 0 01-8.5-6"/><path d="M3 12a9 9 0 019-9c2.5 0 4.7 1 6.4 2.6L21 8"/><path d="M21 3v5h-5"/>',
  check: '<path d="M4 12l5 5L20 6"/>',
  filter: '<path d="M3 5h18l-7 8.2V20l-4 2v-8.8L3 5z"/>',
  spark: '<path d="M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z"/>',
  external: '<path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><path d="M15 3h6v6"/><path d="M10 14L21 3"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  shield: '<path d="M12 2l8 4v6c0 5-3.4 8.4-8 10-4.6-1.6-8-5-8-10V6l8-4z"/><path d="M9 12l2 2 4-4"/>',
  article: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  comment: '<path d="M21 11.5a8.4 8.4 0 01-9 8.4 8.9 8.9 0 01-4-.9L3 21l1.9-4.9A8.4 8.4 0 013.5 11 8.4 8.4 0 0112 3a8.4 8.4 0 019 8.5z"/>',
  api: '<path d="M9 2v6"/><path d="M15 2v6"/><path d="M6 8h12v4a6 6 0 01-12 0V8z"/><path d="M12 18v4"/>',
  bot: '<rect x="4" y="7" width="16" height="11" rx="3"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M12 7V4M8 18v3M16 18v3"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01"/>',
  alert: '<path d="M12 3l9.5 17H2.5L12 3z"/><path d="M12 9v5"/><path d="M12 17h.01"/>',
  trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M6 6l1 15h10l1-15"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4 12.5-12.5z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  gridview: '<rect x="3" y="3" width="8" height="8" rx="1"/><rect x="13" y="3" width="8" height="8" rx="1"/><rect x="3" y="13" width="8" height="8" rx="1"/><rect x="13" y="13" width="8" height="8" rx="1"/>',
  listview: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  tag: '<path d="M20.6 13.4l-7.2 7.2a2 2 0 01-2.8 0L3 13V3h10l7.6 7.6a2 2 0 010 2.8z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
  arrow: '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>'
};

function icon(name, cls = '') {
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
}

/* ---------------- 数据访问 ---------------- */
const platformOf = (id) => state.meta.platforms.find((p) => p.id === id)
  || (!id || id === 'all'
    ? { id: 'all', name: '全渠道', short: 'ALL', color: '#8a9099', tint: '#f1f1f4', kinds: ['文章', '评论'] }
    : { id, name: id, short: String(id).toUpperCase(), color: '#8a9099', tint: '#f1f1f4', kinds: [] });
const batchOf = (id) => ({ name: id ? String(id) : '未归档批次' });
const roleOf = (key) => (state.roles && state.roles[key]) || DB.roles[key] || { label: key, perms: [] };
const can = (perm) => !!(state.user && Array.isArray(state.user.perms) && state.user.perms.includes(perm));
const typeLabel = (t) => (t === 'comment' ? '评论' : '文章');
const coverGradient = (i) => { const c = COVERS[i % COVERS.length]; return `linear-gradient(140deg, ${c[0]} 0%, ${c[1]} 100%)`; };
const currentRoute = () => (location.hash || '').replace(/^#\/?/, '').replace(/^breakdown\/.*$/, 'breakdown') || 'dashboard';

/* 时间字段：接口返回 ISO 时间戳，展示由前端格式化 */
const pad2 = (n) => String(n).padStart(2, '0');
function parseTime(v) {
  if (!v) return null;
  const d = new Date(v);
  return isNaN(d.getTime()) ? null : d;
}
function fmtDay(v) {
  const d = parseTime(v);
  return d ? `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}` : (v || '—');
}
function fmtTime(v) {
  const d = parseTime(v);
  return d ? `${fmtDay(v)} ${pad2(d.getHours())}:${pad2(d.getMinutes())}` : (v || '—');
}
function fmtFull(v) {
  const d = parseTime(v);
  return d ? `${d.getFullYear()}-${fmtTime(v)}` : (v || '—');
}

const loadingHtml = () => `<div class="empty">${icon('refresh')}<h4>加载中…</h4></div>`;
const errorHtml = (msg) => `<div class="empty">${icon('alert')}<h4>数据加载失败</h4><p>${esc(msg)}</p><button class="btn btn-sm" data-act="retry-route">${icon('refresh')} 重试</button></div>`;

function progressHtml(b) {
  const pct = Math.min(100, Math.round((b.collected / Math.max(1, b.total)) * 100));
  const st = BATCH_STATUS[b.status] || BATCH_STATUS.done;
  return `<div class="progress"><span class="ptrack"><b class="${st.bar}" style="width:${pct}%"></b></span><span class="ptxt">${fmt(b.collected)}/${fmt(b.total)} · ${pct}%</span></div>`;
}

function statusBadge(status) {
  const st = BATCH_STATUS[status] || BATCH_STATUS.done;
  return `<span class="badge ${st.cls}">${st.label}</span>`;
}

/* ---------------- 渲染骨架（左侧栏 + 顶栏，REQ-029） ---------------- */
function railHtml() {
  const running = (state.overview && state.overview.runningBatches) || 0;
  const nav = NAV.filter((n) => can(n.perm)).map((n) => `
    <a class="nav-item ${currentRoute() === n.route ? 'active' : ''}" href="#/${n.route}">
      ${icon(n.icon)}
      <span>${n.label}</span>
      ${n.route === 'batches' && running ? `<span class="nav-badge">${running}</span>` : ''}
    </a>`).join('');
  return `
    <aside class="rail">
      <a class="brand" href="#/dashboard">
        <span class="brand-mark"><svg viewBox="0 0 24 24"><path d="M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z"/></svg></span>
        <span class="brand-name">GLINT</span><span class="brand-cn">拾光采集台</span>
      </a>
      <nav class="nav">${nav}</nav>
      <div class="rail-foot"><span class="rail-version">v0.3 原型 · MYSQL LOCAL</span></div>
    </aside>`;
}

function topbarHtml() {
  const u = state.user;
  const r = roleOf(u.role);
  const cur = NAV.find((n) => n.route === currentRoute()) || NAV[0];
  return `
    <header class="topbar">
      <button class="icon-btn menu-btn" data-act="toggle-rail" aria-label="展开菜单">${icon('menu')}</button>
      <nav class="crumb"><span>GLINT</span><i>/</i><b>${esc(cur.label)}</b></nav>
      <div class="topbar-right">
        <button class="search-hint" data-act="jump-search">${icon('search')}<span>搜索素材</span><kbd>Ctrl K</kbd></button>
        <button class="icon-btn" data-act="notice" aria-label="通知">${icon('bell')}<span class="dot-alert"></span></button>
        <div class="user-wrap">
          <button class="user-chip" data-act="user-menu" aria-haspopup="true">
            <span class="avatar">${esc(u.name.slice(0, 1))}</span>
            <span class="u-meta"><span class="u-name">${esc(u.name)}</span><span class="u-role">${esc(r.label)}</span></span>
            ${icon('chevron', 'chev')}
          </button>
        </div>
      </div>
    </header>`;
}

function popoverHtml() {
  return `<div class="popover">
    <p class="pop-label">当前身份</p>
    <div class="pop-item on"><span class="role-dot"></span>${esc(roleOf(state.user.role).label)}<span style="margin-left:auto">${icon('check')}</span></div>
    <div class="pop-sep"></div>
    <button class="pop-item" data-act="logout">${icon('logout')} 退出登录</button>
  </div>`;
}

function pageFor(route) {
  const navItem = NAV.find((n) => n.route === route) || NAV[0];
  if (route !== 'dashboard' && !can(navItem.perm)) return deniedView(navItem);
  switch (route) {
    case 'collect':  return collectView();
    case 'viral':
    case 'library':  return libraryView();
    case 'breakdown': return breakdownView();
    case 'presets':  return presetsView();
    case 'keywords': return keywordsView();
    case 'review':   return reviewView();
    case 'batches':  return batchesView();
    case 'tools':    return toolsView();
    case 'models':   return modelsView();
    case 'apis':     return apisView();
    case 'users':    return usersView();
    default:         return dashboardView();
  }
}

function render() {
  const app = $('#app');
  if (!state.user) { app.innerHTML = loginView(); return; }
  app.innerHTML = `
    <div class="shell">
      ${railHtml()}
      <div class="rail-scrim" data-act="toggle-rail"></div>
      <div class="main">
        ${topbarHtml()}
        <main class="page">${pageFor(currentRoute())}</main>
      </div>
    </div>`;
  afterRender();
}

function renderPage() {
  const main = $('.page');
  if (!main) return render();
  const open = $('.shell').classList.contains('rail-open');
  $('.rail').outerHTML = railHtml();
  $('.topbar').outerHTML = topbarHtml();
  if (open) $('.shell').classList.add('rail-open');
  main.innerHTML = pageFor(currentRoute());
  afterRender();
}

function afterRender() {
  if (state.focusSearch) {
    state.focusSearch = false;
    setTimeout(() => { const el = $('#mat-search'); if (el) { el.focus(); el.select(); } }, 40);
  }
}

function deniedView(navItem) {
  return `<div class="denied">
    <div class="d-ico">${icon('shield')}</div>
    <h2>没有访问权限</h2>
    <p>当前身份「${esc(roleOf(state.user.role).label)}」无法进入${esc(navItem.label)}。<br>如需访问请联系管理员调整角色权限。</p>
    <a class="btn btn-primary" href="#/dashboard">${icon('grid')} 返回概览</a>
  </div>`;
}

/* ---------------- 登录 ---------------- */
function loginView() {
  const covers = [0, 1, 2, 3, 4, 5].map((i) => `<span style="background:${coverGradient(i)}"></span>`).join('');
  return `
  <div class="login">
    <section class="login-brand">
      <div class="brand">
        <span class="brand-mark"><svg viewBox="0 0 24 24"><path d="M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z"/></svg></span>
        <span class="brand-name">GLINT</span><span class="brand-cn">拾光采集台</span>
      </div>
      <div class="login-copy">
        <p class="lede">从多个内容平台采集文章与评论，按批次归档、按标签重组。每一条灵感都留下来源、作者与上下文，随时可以重新调取。</p>
      </div>
      <div class="login-covers" aria-hidden="true">${covers}</div>
    </section>
    <div class="login-form-wrap">
      <form class="login-card" id="login-form" novalidate>
        <h2>登录工作台</h2>
        <p class="welcome">使用工作邮箱登录。</p>
        <div class="login-fields">
          <div class="field">
            <label for="login-email">工作邮箱</label>
            <input class="input" id="login-email" type="email" placeholder="you@studio.com" autocomplete="username">
          </div>
          <div class="field">
            <label for="login-pwd">密码</label>
            <input class="input" id="login-pwd" type="password" placeholder="请输入登录口令" autocomplete="current-password">
          </div>
          <div class="login-row">
            <label class="checkbox"><input type="checkbox" checked> 记住我</label>
            <span class="link-quiet" data-act="forgot">忘记密码？</span>
          </div>
        </div>
        <p class="form-err" id="login-err"></p>
        <button class="btn btn-primary login-submit" type="submit">进入采集台 ${icon('arrow')}</button>
      </form>
    </div>
  </div>`;
}

function showLoginError(msg) {
  const el = $('#login-err');
  el.textContent = msg;
  el.classList.add('show');
}

function setSession(user, token) {
  state.user = { id: user.id, name: user.name, email: user.email, role: user.role, perms: user.perms || [] };
  if (token) API.setToken(token);
  API.setUser(state.user);
}

async function doLogin() {
  const email = $('#login-email').value.trim();
  const pwd = $('#login-pwd').value;
  if (!email || !pwd) return showLoginError('请输入邮箱与密码。');
  const btn = $('.login-submit');
  if (btn) btn.disabled = true;
  try {
    const res = await API.post('/auth/login', { email, password: pwd }, { silent: true });
    setSession(res, res.token);
    resetCaches();
    toast(`欢迎回来，${res.name}`);
    if (currentRoute() === 'dashboard') {
      render();
      loadRoute('dashboard');
    } else {
      location.hash = '#/dashboard';
    }
  } catch (e) {
    showLoginError((e && e.message) || '登录失败，请重试。');
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* ---------------- 概览 ---------------- */
function dashboardView() {
  const u = state.user;
  const hour = new Date().getHours();
  const greet = hour < 6 ? '凌晨好' : hour < 12 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : '晚上好';
  const now = new Date();
  const weekNames = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  const o = state.overview;
  const alerts = (o && o.alerts) || [];
  const sub = !o ? '' : (alerts.length ? alerts.join(' · ') : '当前没有待处理的提醒。');

  const quick = [
    { href: '#/collect', icon: 'radar', t: '新建采集', s: '选渠道与筛选条件', perm: 'collect.view' },
    { href: '#/library', icon: 'plus', t: '新增素材', s: '手动补录一条', perm: 'library.write' },
    { href: '#/batches', icon: 'stack', t: '查看批次', s: '进度与采集明细', perm: 'batch.view' },
    { href: '#/tools', icon: 'wrench', t: '工具管理', s: 'API / 爬虫状态', perm: 'tools.manage' }
  ].filter((q) => can(q.perm)).map((q) => `
    <a class="quick-btn" href="${q.href}">
      ${icon(q.icon)}
      <span><span class="qb-t">${q.t}</span><span class="qb-s">${q.s}</span></span>
    </a>`).join('');

  const head = `
    <div class="page-head">
      <div>
        <p class="eyebrow">Overview · ${now.getMonth() + 1} 月 ${pad2(now.getDate())} 日 ${weekNames[now.getDay()]}</p>
        <h1>${greet}，${esc(u.name)}</h1>
        <p class="sub">${esc(sub)}</p>
      </div>
      <div class="head-actions">
        ${can('library.write') ? `<button class="btn" data-act="new-material">${icon('plus')} 补录素材</button>` : ''}
        ${can('collect.view') ? `<a class="btn btn-primary" href="#/collect">${icon('radar')} 新建采集</a>` : ''}
      </div>
    </div>`;

  if (state.loadError.dashboard) return head + errorHtml(state.loadError.dashboard);
  if (!o) return head + loadingHtml();

  const weekly = o.weekly || [];
  const dist = o.platformDist || [];
  const max = Math.max(1, ...weekly.map((d) => d.value));
  const totalDist = dist.reduce((s, p) => s + (p.count || 0), 0) || 1;
  const weekSum = weekly.reduce((s, d) => s + (d.value || 0), 0);

  const stats = [
    { label: '素材总量', icon: 'layers', num: fmt(o.materialTotal), unit: '条', delta: `+${fmt(o.weeklyGrowth)} 本周`, foot: `覆盖 ${dist.length} 个内容渠道` },
    ...(can('library.view') ? [{ label: '待拆解', icon: 'spark', num: o.pendingBreakdowns == null ? '—' : fmt(o.pendingBreakdowns), unit: '条', delta: '', foot: '<button class="comment-link" data-act="pending-viral">查看待拆解爆款 →</button>' }] : []),
    { label: '运行中批次', icon: 'radar', num: fmt(o.runningBatches), unit: '个', delta: '实时', foot: `另有 ${fmt(o.pausedBatches)} 个已暂停` },
    { label: '今日已采集', icon: 'arrow', num: fmt(o.todayCollected), unit: '条', delta: '今日', foot: `近 7 天累计 ${fmt(weekSum)} 条` },
    { label: '采集成功率', icon: 'shield', num: o.successRate == null ? '—' : String(o.successRate), unit: o.successRate == null ? '' : '%', delta: '', foot: o.successRate == null ? '暂无已结束批次' : '按已结束批次统计' }
  ].map((s) => `
    <article class="stat">
      <div class="s-label">${icon(s.icon)} ${s.label}</div>
      <div class="s-num">${s.num}<small>${s.unit}</small></div>
      <div class="s-foot"><span class="delta ${s.down ? 'down' : ''}">${s.delta}</span><span>${s.foot}</span></div>
    </article>`).join('');

  const chart = weekly.map((d) => `
    <div class="bar-col" title="${d.label}：${fmt(d.value)} 条">
      <div class="bar-wrap"><div class="bar" style="height:${Math.max(6, Math.round((d.value / max) * 100))}%"></div></div>
      <span class="x-label">${d.label}</span>
    </div>`).join('');

  const distRows = dist.length ? dist.map((p) => {
    const pf = platformOf(p.id);
    const pct = Math.round((p.count / totalDist) * 100);
    return `<div class="dist-row">
      <span class="dn"><i style="background:${pf.color}"></i>${esc(pf.name)}</span>
      <span class="dist-track"><b style="width:${pct}%;background:${pf.color}"></b></span>
      <span class="dv">${fmt(p.count)}</span>
    </div>`;
  }).join('') : '<p class="sub" style="padding:10px">暂无素材</p>';

  const recentBatches = (o.recentBatches || []).length ? o.recentBatches.map((b) => {
    const pf = platformOf(b.platform);
    const st = BATCH_STATUS[b.status] || BATCH_STATUS.done;
    return `<div class="mini-row">
      <div class="mr-main">
        <div class="mr-title">${esc(b.name)}</div>
        <div class="mr-sub">${esc(pf.name)} · ${typeLabel(b.type)} <span class="badge ${st.cls}" style="height:17px;font-size:9px;padding:0 5px">${st.label}</span></div>
      </div>
      <div style="width:192px;flex-shrink:0">${progressHtml(b)}</div>
    </div>`;
  }).join('') : '<p class="sub" style="padding:10px">暂无批次</p>';

  return head + `
    <div class="stat-grid">${stats}</div>

    <div class="dash-grid">
      <section class="card chart-card">
        <div class="card-head"><h3>近 7 天采集量</h3><span class="more" data-act="notice">数据说明</span></div>
        <div class="chart">${chart}</div>
        <div class="chart-legend"><span><i></i>每日入库</span><span><i></i>今天</span></div>
      </section>
      <section class="card">
        <div class="card-head"><h3>渠道分布</h3><span class="more"><a href="#/library">素材库 →</a></span></div>
        <div class="dist-list">${distRows}</div>
      </section>
    </div>

    <div class="dash-grid-2">
      <section class="card">
        <div class="card-head"><h3>最近采集批次</h3><span class="more"><a href="#/batches">全部批次 →</a></span></div>
        <div class="mini-list">${recentBatches}</div>
      </section>
      <section class="card">
        <div class="card-head"><h3>快捷操作</h3><span class="more">按当前权限显示</span></div>
        <div class="quick-grid">${quick || '<p class="sub" style="padding:10px">当前身份没有可用操作</p>'}</div>
      </section>
    </div>`;
}

/* ---------------- 覆盖层 / 提示 ---------------- */
const readingLayers = [];
const overlayFocus = {};
let overlayOverflow = null;

function syncOverlayState() {
  const modal = $('#modal-root');
  const drawer = $('#drawer-root');
  const reading = readingLayers.length > 0;
  const hasModal = !!modal.innerHTML;
  const hasDrawer = !!drawer.innerHTML;
  if (reading || hasModal || hasDrawer) {
    if (overlayOverflow === null) overlayOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
  } else if (overlayOverflow !== null) {
    document.body.style.overflow = overlayOverflow;
    overlayOverflow = null;
  }
  $('#app').inert = reading || hasModal || hasDrawer;
  modal.inert = reading;
  drawer.inert = reading || hasModal;
  readingLayers.forEach((layer, i) => { layer.root.inert = i !== readingLayers.length - 1; });
  const feedback = $('#source-feedback');
  if (feedback) feedback.inert = reading || hasModal;
}

function restoreOverlayFocus(target) {
  if (target && target.isConnected && !target.closest('[inert]')) target.focus({ preventScroll: true });
}

function openModal(html) {
  if (!$('#modal-root').innerHTML) overlayFocus.modal = document.activeElement;
  $('#modal-root').innerHTML = html;
  syncOverlayState();
  const focus = $('#modal-root button:not(:disabled)');
  if (focus) focus.focus({ preventScroll: true });
}
function closeModal(restore = true) {
  $('#modal-root').innerHTML = '';
  syncOverlayState();
  if (restore) restoreOverlayFocus(overlayFocus.modal);
  overlayFocus.modal = null;
}
function openDrawer(html) {
  if (!$('#drawer-root').innerHTML) overlayFocus.drawer = document.activeElement;
  $('#drawer-root').innerHTML = html;
  syncOverlayState();
}
function closeDrawer(restore = true) {
  $('#drawer-root').innerHTML = '';
  syncOverlayState();
  if (restore) restoreOverlayFocus(overlayFocus.drawer);
  overlayFocus.drawer = null;
}
function closeOverlays() {
  const feedback = $('#source-feedback');
  if (feedback) feedback.remove();
  while (readingLayers.length) closeReading(false);
  closeModal(false);
  closeDrawer(false);
}

function openReading(kind, html, trigger) {
  let mount = $('#reading-root');
  if (!mount) {
    mount = document.createElement('div');
    mount.id = 'reading-root';
    document.body.appendChild(mount);
  }
  const root = document.createElement('div');
  root.className = 'reading-layer';
  root.style.zIndex = String(140 + readingLayers.length);
  root.innerHTML = html;
  const layer = { kind, root, trigger: trigger || document.activeElement };
  readingLayers.push(layer);
  mount.appendChild(root);
  syncOverlayState();
  const focus = $('button', root);
  if (focus) focus.focus({ preventScroll: true });
  return layer;
}

function closeReading(restore = true) {
  const layer = readingLayers.pop();
  if (!layer) return;
  layer.root.remove();
  if (!readingLayers.length) $('#reading-root').remove();
  syncOverlayState();
  if (restore) restoreOverlayFocus(layer.trigger);
}

function closeTopOverlay() {
  if (readingLayers.length) closeReading();
  else if ($('#modal-root').innerHTML) closeModal();
  else if ($('#drawer-root').innerHTML) closeDrawer();
}

function modalShell(title, sub, body, foot, wide) {
  return `<div class="scrim" data-act="close-modal"></div>
  <div class="modal-wrap">
    <div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">
      <div class="modal-head">
        <div><h3>${title}</h3>${sub ? `<p>${sub}</p>` : ''}</div>
        <button class="icon-btn mh-close" data-act="close-modal" aria-label="关闭">${icon('x')}</button>
      </div>
      <div class="modal-body">${body}</div>
      <div class="modal-foot">${foot}</div>
    </div>
  </div>`;
}

function sourceUrl(value) {
  if (typeof value !== 'string') return '';
  const raw = value.trim();
  if (!/^https?:\/\//i.test(raw) || /[\u0000-\u0020\u007f\\]/.test(raw)) return '';
  try {
    const url = new URL(raw);
    return ['http:', 'https:'].includes(url.protocol) && url.hostname && !url.username && !url.password ? url.href : '';
  } catch (e) { return ''; }
}

function sourceLink(value, body, cls = '', label = '打开原文', mode = 'popup') {
  const item = value && typeof value === 'object' ? value : {};
  const url = sourceUrl(item.url || value);
  const attrs = `class="source-link ${esc(cls)}" data-source-link="${mode === 'tab' ? 'tab' : 'popup'}" aria-label="${esc(label)}"`;
  return url
    ? `<a ${attrs} href="${esc(url)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">${body}</a>`
    : `<span ${attrs} role="link" tabindex="0" aria-disabled="true" title="原文链接缺失或不安全">${body}</span>`;
}

function sourcePopupFeatures() {
  const screen = window.screen || {};
  const finite = (value) => typeof value === 'number' && Number.isFinite(value) && Math.abs(value) <= 10000000;
  const size = (value) => finite(value) && value >= 1 ? value : null;
  const features = ['popup=yes', 'noopener', 'noreferrer', 'resizable=yes', 'scrollbars=yes'];
  const axis = (dimension, position, maximum, outer, inner, available, full, origin, primary, fallback) => {
    const parent = size(outer) || size(inner);
    const extent = size(available);
    const limit = extent || size(full);
    const length = Math.max(1, Math.floor(Math.min(maximum, parent || maximum, limit || maximum)));
    features.push(`${dimension}=${length}`);
    const start = finite(primary) ? primary : finite(fallback) ? fallback : null;
    const bounded = extent !== null && finite(origin);
    let point = start !== null && parent ? start + (parent - length) / 2 : bounded ? origin + (extent - length) / 2 : null;
    if (point === null) return;
    point = Math.round(point);
    if (bounded) point = Math.max(Math.ceil(origin), Math.min(point, Math.floor(origin + extent - length)));
    features.push(`${position}=${point}`);
  };
  axis('width', 'left', 1100, window.outerWidth, window.innerWidth, screen.availWidth, screen.width, screen.availLeft, window.screenX, window.screenLeft);
  axis('height', 'top', 800, window.outerHeight, window.innerHeight, screen.availHeight, screen.height, screen.availTop, window.screenY, window.screenTop);
  return features.join(',');
}

function sourceFeedback(url, failed, trigger) {
  const root = $('#toast-root');
  if (!root) return;
  const previous = $('#source-feedback');
  if (previous) previous.remove();
  const el = document.createElement('div');
  el.id = 'source-feedback';
  el.className = 'toast source-feedback';
  el.innerHTML = `<span role="status">${failed ? '浏览器未能打开原文，可手动打开。' : '已请求独立窗口；若未出现，可手动打开。'}</span>${sourceLink(url, '在新标签页打开', '', '手动在新标签页打开原文', 'tab')}<button type="button" aria-label="关闭原文提示">${icon('x')}</button>`;
  $('button', el).addEventListener('click', () => {
    const restore = el.contains(document.activeElement);
    el.remove();
    if (restore) restoreOverlayFocus(trigger);
  });
  root.appendChild(el);
  syncOverlayState();
}

function openSource(value, trigger) {
  const url = sourceUrl(value);
  if (!url) { toast('原文链接缺失或不安全，仅支持完整的 HTTP/HTTPS 地址', 'warn'); return; }
  let failed = false;
  try { window.open(url, '_blank', sourcePopupFeatures()); }
  catch (e) { failed = true; }
  sourceFeedback(url, failed, trigger || document.activeElement);
}

function sourceLinkEvent(e) {
  const link = e.target.closest('[data-source-link]');
  if (!link) return false;
  if (e.defaultPrevented) return true;
  const url = sourceUrl(link.getAttribute('href'));
  if (!url) {
    e.preventDefault();
    toast('原文链接缺失或不安全，仅支持完整的 HTTP/HTTPS 地址', 'warn');
  } else if (link.dataset.sourceLink !== 'tab' && e.type === 'click' && e.button === 0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
    e.preventDefault();
    openSource(url, link);
  }
  return true;
}

function mediaUrl(value) {
  return typeof value === 'string' && /^\/assets\/viral\/(?:[\w-]+\/)*[\w-]+\.[\w]+$/.test(value) ? value : sourceUrl(value);
}

function coverImage(item, cls = '', toDetail = false) {
  const url = mediaUrl(item.coverUrl);
  const title = item.title || '已采集封面';
  const action = toDetail
    ? `data-act="open-material" data-id="${esc(item.id)}" aria-label="查看素材详情：${esc(title)}"`
    : `data-act="view-image" data-image-url="${esc(url)}" data-image-title="${esc(title)}" aria-label="${esc(url ? `查看完整图片：${title}` : '无可用图片')}"${url ? '' : ' disabled'}`;
  return `<button type="button" class="media-cover ${esc(cls)}" ${action}>
    ${url ? `<img src="${esc(url)}" alt="${esc(title)}" referrerpolicy="no-referrer" data-cover-image><span class="media-state" role="status">图片加载中…</span>` : `<span class="media-state">${item.coverUrl ? '图片地址不安全或无效' : '未采集封面图片'}</span>`}
  </button>`;
}

function openImage(value, title, trigger) {
  const url = mediaUrl(value);
  if (!url) return;
  const layer = openReading('image', `<div class="reading-scrim" data-act="close-reading"></div>
    <section class="image-viewer" role="dialog" aria-modal="true" aria-label="完整图片查看器">
      <header class="reading-head"><h3>${esc(title || '已采集封面')}</h3><button class="btn btn-sm" data-act="close-reading">返回</button><button class="icon-btn" data-act="close-reading" aria-label="关闭图片">${icon('x')}</button></header>
      <div class="image-tools"><button class="btn btn-sm" data-act="image-fit" disabled>适应窗口</button><button class="btn btn-sm" data-act="image-zoom" data-v="out" disabled>缩小</button><button class="btn btn-sm" data-act="image-zoom" data-v="in" disabled>放大</button><button class="btn btn-sm" data-act="image-reset" disabled>重置 · 原比例</button><span class="image-status" role="status">图片加载中…</span></div>
      <div class="image-viewport" tabindex="0" aria-label="图片滚动查看区域"><div class="image-canvas"><img alt="${esc(title || '已采集封面')}" referrerpolicy="no-referrer" hidden></div></div>
      <p class="image-hint">放大后可横向和纵向滚动查看。</p>
    </section>`, trigger);
  const image = $('.image-canvas img', layer.root);
  image.addEventListener('load', () => {
    if (!layer.root.isConnected) return;
    image.hidden = false;
    layer.image = image;
    layer.mode = 'fit';
    imageScale(layer, 'fit');
  });
  image.addEventListener('error', () => {
    if (layer.root.isConnected) $('.image-status', layer.root).textContent = '图片加载失败，可能已失效或被防盗链限制';
  });
  image.src = url;
}

function imageScale(layer, action) {
  if (!layer || !layer.image) return;
  const image = layer.image;
  const viewport = $('.image-viewport', layer.root);
  const fit = Math.min(1, Math.max(1, viewport.clientWidth - 24) / image.naturalWidth, Math.max(1, viewport.clientHeight - 24) / image.naturalHeight);
  const min = Math.min(0.1, fit);
  layer.mode = action === 'fit' ? 'fit' : action === 'reset' ? 'original' : 'zoom';
  layer.scale = action === 'fit' ? fit : action === 'reset' ? 1 : Math.max(min, Math.min(4, layer.scale * (action === 'in' ? 1.25 : 0.8)));
  image.style.width = `${image.naturalWidth * layer.scale}px`;
  image.style.height = `${image.naturalHeight * layer.scale}px`;
  if (action === 'fit' || action === 'reset') { viewport.scrollLeft = 0; viewport.scrollTop = 0; }
  $$('.image-tools button', layer.root).forEach((button) => { button.disabled = false; });
  $('[data-v="out"]', layer.root).disabled = layer.scale <= min;
  $('[data-v="in"]', layer.root).disabled = layer.scale >= 4;
  $('.image-status', layer.root).textContent = `${layer.mode === 'fit' ? '适应窗口' : layer.mode === 'original' ? '原比例' : '缩放'} · ${Math.round(layer.scale * 1000) / 10}% · ${image.naturalWidth} × ${image.naturalHeight}`;
}

function coverImageState(e) {
  const image = e.target;
  if (!image.matches || !image.matches('[data-cover-image]')) return;
  const failed = e.type === 'error';
  const button = image.closest('.media-cover');
  image.hidden = failed;
  button.classList.toggle('media-loaded', !failed);
  const detail = button.dataset.act === 'open-material';
  $('.media-state', button).textContent = detail ? (failed ? '图片加载失败，查看详情' : '查看素材详情') : (failed ? '图片加载失败，可点击重试查看' : '查看完整图片');
}

document.addEventListener('load', coverImageState, true);
document.addEventListener('error', coverImageState, true);
window.addEventListener('resize', () => {
  readingLayers.forEach((layer) => { if (layer.kind === 'image' && layer.mode === 'fit') imageScale(layer, 'fit'); });
});

Object.assign(H, {
  'close-reading': () => closeReading(),
  'view-image': (el) => openImage(el.dataset.imageUrl, el.dataset.imageTitle, el),
  'image-fit': () => imageScale(readingLayers[readingLayers.length - 1], 'fit'),
  'image-reset': () => imageScale(readingLayers[readingLayers.length - 1], 'reset'),
  'image-zoom': (el) => imageScale(readingLayers[readingLayers.length - 1], el.dataset.v)
});

function engagementHtml(stats, detail = false, showComments = false, showCollects = false) {
  const data = stats || {};
  const metrics = [['likes', '点赞'], ['comments', '评论'], ['shares', '转发']];
  if (showCollects) metrics.push(['collects', '平台收藏']);
  return `<dl class="engagement${detail ? ' engagement-detail' : ''}" aria-label="互动数据">${metrics.map(([key, label]) => {
    const raw = data[key];
    const num = typeof raw === 'number' || (typeof raw === 'string' && raw.trim()) ? Number(raw) : NaN;
    const valid = Number.isFinite(num) && num >= 0;
    const full = valid ? fmt(num) : '未提供';
    const toggle = showComments && key === 'comments' ? `<button type="button" class="comment-toggle" data-act="toggle-comments" aria-controls="material-comments" aria-expanded="false" aria-label="评论：${esc(full)}，查看评论区">评论 ${icon('chevron')}</button>` : '';
    return `<div class="engagement-item"><dt>${toggle || label}</dt><dd title="${esc(label + '：' + full)}" aria-label="${esc(label + '：' + full)}">${valid ? esc(fmt(num)) : '—'}</dd></div>`;
  }).join('')}</dl>`;
}

function toast(msg, kind = 'ok') {
  const root = $('#toast-root');
  if (!root) return;
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.innerHTML = icon(kind === 'err' ? 'alert' : kind === 'warn' ? 'alert' : 'check') + `<span>${esc(msg)}</span>`;
  root.appendChild(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 240); }, 3000);
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } catch (err) {}
    ta.remove();
  }
}

/* ---------------- 路由数据加载 ---------------- */
const ROUTE_LOADERS = {};

async function ensureMeta() {
  if (state.metaLoaded) return;
  const [platforms, tags] = await Promise.all([API.get('/meta/platforms'), API.get('/meta/tags')]);
  state.meta = { platforms: platforms || [], tags: tags || [], perms: state.meta.perms };
  state.metaLoaded = true;
}

async function loadOverview() {
  const user = state.user;
  const [overview, pending] = await Promise.all([
    API.get('/dashboard/overview'),
    can('library.view') ? API.get('/breakdown/pending-count', {}, { silent: true }).catch(() => null) : null
  ]);
  if (user === state.user) state.overview = { ...overview, pendingBreakdowns: pending?.count };
}
ROUTE_LOADERS.dashboard = loadOverview;

let routeSeq = 0;
async function loadRoute(route) {
  const loader = ROUTE_LOADERS[route];
  if (!loader || !state.user) return;
  const seq = ++routeSeq;
  try {
    await ensureMeta();
    if (seq !== routeSeq || !state.user || currentRoute() !== route) return;
    await loader();
    if (seq !== routeSeq || !state.user || currentRoute() !== route) return;
    delete state.loadError[route];
  } catch (e) {
    if (seq !== routeSeq || !state.user || currentRoute() !== route) return;
    state.loadError[route] = (e && e.message) || '接口请求失败';
  }
  renderPage();
}

/* ---------------- 全局事件 ---------------- */
document.addEventListener('click', (e) => {
  if (sourceLinkEvent(e)) return;
  const el = e.target.closest('[data-act]');
  if (el) {
    if (el.disabled || el.closest('[inert]')) return;
    if (['open-material', 'rev-open'].includes(el.dataset.act) && e.target.closest('input,select,textarea,label')) return;
    const fn = H[el.dataset.act];
    if (fn) { e.preventDefault(); fn(el, e); return; }
  }
  if (!e.target.closest('.user-wrap') && $('.popover')) $('.popover').remove();
});

document.addEventListener('auxclick', sourceLinkEvent);

document.addEventListener('change', (e) => {
  const key = e.target.dataset.change || e.target.id;
  const fn = window.CHANGE_HANDLERS[key];
  if (fn) fn(e.target, e);
});

document.addEventListener('input', (e) => {
  const key = e.target.dataset.input || e.target.id;
  const fn = window.INPUT_HANDLERS[key];
  if (fn) fn(e.target, e);
});

document.addEventListener('submit', (e) => {
  if (e.target.id === 'login-form') { e.preventDefault(); doLogin(); }
  if (e.target.id === 'viral-form') { e.preventDefault(); importViral(e.target); }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.matches('[data-source-link][aria-disabled="true"]')) {
    sourceLinkEvent(e);
    return;
  }
  if (e.key === 'Escape') { e.preventDefault(); closeTopOverlay(); }
  if (e.key === 'Tab') {
    const top = readingLayers.length ? readingLayers[readingLayers.length - 1].root : $('#modal-root').innerHTML ? $('#modal-root') : $('#drawer-root');
    const feedback = top.innerHTML ? $$('#source-feedback a[href],#source-feedback button') : [];
    const focusable = [...$$('button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),summary,video[controls],[tabindex="0"]', top), ...feedback].filter((node) => !node.closest('[inert]') && node.getClientRects().length);
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (first && (e.shiftKey ? e.target === first : e.target === last)) {
      e.preventDefault();
      (e.shiftKey ? last : first).focus();
    }
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    if ($('#mat-search')) $('#mat-search').focus();
    else if (state.user) { location.hash = '#/library'; state.focusSearch = true; render(); }
  }
});

window.addEventListener('hashchange', () => {
  closeOverlays();
  render();
  loadRoute(currentRoute());
});

Object.assign(H, {
  'forgot': () => toast('请联系管理员重置密码', 'warn'),
  'logout': async () => {
    try { await API.post('/auth/logout', undefined, { silent: true }); } catch (e) {}
    API.clearSession();
    state.user = null;
    resetCaches();
    closeOverlays();
    if (currentRoute() !== 'login') location.hash = '#/login';
    render();
    toast('已退出登录');
  },
  'user-menu': (el) => {
    const wrap = el.closest('.user-wrap');
    const pop = wrap.querySelector('.popover');
    if (pop) { pop.remove(); return; }
    wrap.insertAdjacentHTML('beforeend', popoverHtml());
  },
  'notice': () => {
    const alerts = (state.overview && state.overview.alerts) || [];
    if (alerts.length) toast(alerts.join(' · '), 'warn');
    else toast('暂无新的提醒', 'ok');
  },
  'retry-route': () => loadRoute(currentRoute()),
  'jump-search': () => {
    if (!can('library.view')) return toast('当前身份无法访问素材库', 'warn');
    location.hash = '#/library';
    state.focusSearch = true;
    render();
  },
  'toggle-rail': () => {
    const shell = $('.shell');
    if (shell) shell.classList.toggle('rail-open');
  },
  'close-modal': () => closeModal(),
  'close-drawer': () => closeDrawer()
});

window.addEventListener('DOMContentLoaded', async () => {
  if (!API.token()) {
    API.clearSession();
    state.user = null;
    if (currentRoute() !== 'login') location.hash = '#/login';
    return render();
  }
  try {
    setSession(await API.get('/auth/me'));
  } catch (e) {
    state.user = null;
  }
  if (!state.user) {
    if (currentRoute() !== 'login') location.hash = '#/login';
    return render();
  }
  if (currentRoute() === 'login' || !location.hash) location.hash = '#/dashboard';
  render();
  loadRoute(currentRoute());
});
