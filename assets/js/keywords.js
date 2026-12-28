/* =========================================================
   GLINT · 关键词库（关键词库列表 / 分类列表 两个页签）
   ========================================================= */

/* @doc REQ-033 R1-R9：读 collect.view、写 collect.run；关键词 = 关键词 + 分类，分类为多级树 */
const KW_TABS = [['keywords', '关键词库列表'], ['categories', '分类列表']];
const KW_LIMITS = { keyword: 50, category: 30 };

async function loadKeywords() {
  const ks = state.keywords;
  const [categories, list] = await Promise.all([
    API.get('/keyword-categories'),
    API.get('/keywords', { q: ks.q, categoryId: ks.categoryId, page: ks.page, size: ks.size })
  ]);
  ks.categories = (categories && categories.items) || [];
  ks.items = (list && list.items) || [];
  ks.total = (list && list.total) || 0;
  ks.loaded = true;
}
ROUTE_LOADERS.keywords = loadKeywords;

/* 改库后整页重绘（分类下拉与页签要跟着变）；筛选与翻页只重绘结果区，避免丢输入焦点 */
async function kwReload(local) {
  try {
    await loadKeywords();
    delete state.loadError.keywords;
  } catch (e) {
    state.loadError.keywords = (e && e.message) || '接口请求失败';
  }
  if (currentRoute() !== 'keywords') return;
  if (local && !state.loadError.keywords) kwUpdateResults();
  else renderPage();
}

function kwUpdateResults() {
  const box = $('#kw-results');
  if (box) box.innerHTML = kwResultsHtml();
}

function kwOptions(items, selectedId) {
  return items.map((c) => `<option value="${c.id}"${String(selectedId) === String(c.id) ? ' selected' : ''}>${esc(c.path)}</option>`).join('');
}

function kwKeywordRowHtml(item, canWrite) {
  return `<tr>
    <td><div class="kw-word">${esc(item.keyword)}</div></td>
    <td>${esc(item.categoryPath || '—')}</td>
    <td class="num">${fmtFull(item.createdAt)}</td>
    <td class="row-act">${canWrite ? `
      <button class="btn btn-sm btn-ghost" data-act="kw-edit" data-id="${item.id}">${icon('edit')} 修改</button>
      <button class="btn btn-sm btn-ghost" data-act="kw-delete" data-id="${item.id}">${icon('trash')} 删除</button>` : '—'}</td>
  </tr>`;
}

function kwPagerHtml() {
  const ks = state.keywords;
  const pages = Math.max(1, Math.ceil(ks.total / ks.size));
  const nums = [];
  for (let i = Math.max(1, ks.page - 2); i <= Math.min(pages, ks.page + 2); i += 1) nums.push(i);
  return `<div class="pager">
    <span class="pg-info">第 ${ks.page} / ${pages} 页 · 每页 ${ks.size} 条</span>
    <span class="pg-sep"></span>
    <button class="pg" data-act="kw-page" data-v="prev" aria-label="上一页" ${ks.page <= 1 ? 'disabled' : ''}>${icon('left')}</button>
    ${nums.map((n) => `<button class="pg ${n === ks.page ? 'on' : ''}" data-act="kw-page" data-v="${n}">${n}</button>`).join('')}
    <button class="pg" data-act="kw-page" data-v="next" aria-label="下一页" ${ks.page >= pages ? 'disabled' : ''}>${icon('right')}</button>
  </div>`;
}

function kwKeywordPaneHtml() {
  const ks = state.keywords;
  const canWrite = can('collect.run');
  const filtered = !!(ks.q || ks.categoryId);
  const meta = `<div class="results-meta"><span>当前显示 <span class="rm-count">${fmt(ks.total)}</span> 条关键词</span>
    ${filtered ? `<button class="btn btn-ghost btn-sm clear" data-act="kw-filter-clear">${icon('x')} 清除筛选</button>` : ''}</div>`;
  if (!ks.items.length) {
    return `${meta}<div class="empty">${icon('tag')}<h4>${filtered ? '没有匹配的关键词' : '还没有关键词'}</h4>
      <p>${filtered ? '换个筛选条件再看看。' : '新建关键词后，可在「新建采集」的关键词输入框里弹出匹配建议。'}</p></div>`;
  }
  return `${meta}<div class="table-wrap"><table class="tbl" style="min-width:760px">
      <thead><tr><th>关键词</th><th>分类</th><th>创建时间</th><th style="text-align:right">操作</th></tr></thead>
      <tbody>${ks.items.map((item) => kwKeywordRowHtml(item, canWrite)).join('')}</tbody>
    </table></div>
    ${kwPagerHtml()}`;
}

function kwCategoryRowHtml(c, canWrite) {
  return `<tr>
    <td><div class="cat-indent" style="--depth:${c.depth}">${esc(c.name)}</div></td>
    <td>${esc(c.path)}</td>
    <td class="num">${fmt(c.childCount)}</td>
    <td class="num">${fmt(c.keywordCount)}</td>
    <td class="num">${fmtFull(c.createdAt)}</td>
    <td class="row-act">${canWrite ? `
      <button class="btn btn-sm btn-ghost" data-act="kw-cat-edit" data-id="${c.id}">${icon('edit')} 修改</button>
      <button class="btn btn-sm btn-ghost" data-act="kw-cat-delete" data-id="${c.id}">${icon('trash')} 删除</button>` : '—'}</td>
  </tr>`;
}

function kwCategoryPaneHtml() {
  const ks = state.keywords;
  if (!ks.categories.length) {
    return `<div class="empty">${icon('tag')}<h4>还没有分类</h4><p>先新建顶级分类，再按需选择父分类建立层级。</p></div>`;
  }
  return `<div class="table-wrap"><table class="tbl" style="min-width:820px">
      <thead><tr><th>分类名称</th><th>完整路径</th><th>下级分类</th><th>关键词数</th><th>创建时间</th><th style="text-align:right">操作</th></tr></thead>
      <tbody>${ks.categories.map((c) => kwCategoryRowHtml(c, can('collect.run'))).join('')}</tbody>
    </table></div>`;
}

function kwResultsHtml() {
  return state.keywords.tab === 'keywords' ? kwKeywordPaneHtml() : kwCategoryPaneHtml();
}

function kwFilterHtml() {
  const ks = state.keywords;
  return `<div class="search">${icon('search')}
      <input id="kw-q" data-input="kw-q" value="${esc(ks.q)}" placeholder="搜索关键词" aria-label="搜索关键词"></div>
    <select class="select" id="kw-cat-filter" data-change="kw-cat-filter" aria-label="按分类筛选">
      <option value="">全部分类</option>${kwOptions(ks.categories, ks.categoryId)}
    </select>`;
}

function keywordsView() {
  const ks = state.keywords;
  const onKeywords = ks.tab === 'keywords';
  const head = `<div class="page-head">
    <div><p class="eyebrow">Keywords</p><h1>关键词库</h1>
    <p class="sub">维护采集常用的关键词与多级分类；分类按层级缩进，关键词在「新建采集」输入时会弹出匹配建议。</p></div>
    <div class="head-actions">${can('collect.run') ? `<button class="btn btn-primary" data-act="${onKeywords ? 'kw-new' : 'kw-cat-new'}">${icon('plus')} ${onKeywords ? '新建关键词' : '新建分类'}</button>` : ''}</div>
  </div>`;
  if (state.loadError.keywords) return head + errorHtml(state.loadError.keywords);
  if (!ks.loaded) return head + loadingHtml();
  const tabs = KW_TABS.map(([key, label]) => `<button class="${ks.tab === key ? 'on' : ''}" data-act="kw-tab" data-v="${key}">${label}</button>`).join('');
  return `${head}
  <div class="library-bar">
    <div class="segmented" role="group" aria-label="关键词库页签">${tabs}</div>
    ${onKeywords ? kwFilterHtml() : ''}
  </div>
  <div id="kw-results">${kwResultsHtml()}</div>`;
}

function keywordModal(item) {
  const ks = state.keywords;
  if (!ks.categories.length) { toast('请先在「分类列表」新建分类', 'warn'); return; }
  const body = `<div class="form-grid">
    <div class="field"><label for="kw-keyword">关键词 <span class="req">*</span></label>
      <input class="input" id="kw-keyword" maxlength="${KW_LIMITS.keyword}" placeholder="例如：露营装备" value="${item ? esc(item.keyword) : ''}"></div>
    <div class="field"><label for="kw-category">所属分类 <span class="req">*</span></label>
      <select class="select" id="kw-category">${kwOptions(ks.categories, item ? item.categoryId : ks.categoryId)}</select></div>
    <div class="field full"><span class="hint">同一分类下关键词唯一，不同分类可以同名；最多 ${KW_LIMITS.keyword} 字。</span></div>
  </div>`;
  openModal(modalShell(item ? '修改关键词' : '新建关键词',
    item ? '可修改关键词或所属分类' : '填写关键词并选择所属分类',
    body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="kw-save"${item ? ` data-id="${item.id}"` : ''}>${item ? '保存修改' : '新建关键词'}</button>`));
}

function categoryModal(item) {
  const ks = state.keywords;
  const parentId = item ? item.parentId : null;
  const body = `<div class="form-grid">
    <div class="field"><label for="kw-cat-name">分类名称 <span class="req">*</span></label>
      <input class="input" id="kw-cat-name" maxlength="${KW_LIMITS.category}" placeholder="例如：户外" value="${item ? esc(item.name) : ''}"></div>
    <div class="field"><label for="kw-cat-parent">父分类</label>
      <select class="select" id="kw-cat-parent"><option value="">顶级分类（无父分类）</option>${kwOptions(ks.categories, parentId)}</select></div>
    <div class="field full"><span class="hint">不选父分类即为顶级分类；同一父分类下名称唯一，最多 ${KW_LIMITS.category} 字。</span></div>
  </div>`;
  openModal(modalShell(item ? '修改分类' : '新建分类',
    item ? '可修改名称与父分类；不能挂到自己或自己的下级下面' : '填写分类名称，可选择父分类',
    body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="kw-cat-save"${item ? ` data-id="${item.id}"` : ''}>${item ? '保存修改' : '新建分类'}</button>`));
}

/* ---------------- 事件 ---------------- */
Object.assign(H, {
  'kw-tab': (el) => {
    const ks = state.keywords;
    if (ks.tab === el.dataset.v) return;
    ks.tab = el.dataset.v;
    renderPage();
  },
  'kw-page': (el) => {
    const ks = state.keywords;
    const pages = Math.max(1, Math.ceil(ks.total / ks.size));
    const v = el.dataset.v;
    const next = v === 'prev' ? ks.page - 1 : v === 'next' ? ks.page + 1 : Number(v);
    if (!Number.isInteger(next) || next < 1 || next > pages || next === ks.page) return;
    ks.page = next;
    kwReload(true);
  },
  'kw-filter-clear': () => {
    const ks = state.keywords;
    ks.q = '';
    ks.categoryId = '';
    ks.page = 1;
    kwReload(false);
  },
  'kw-new': () => keywordModal(),
  'kw-edit': (el) => {
    const item = state.keywords.items.find((x) => String(x.id) === String(el.dataset.id));
    if (item) keywordModal(item);
  },
  'kw-delete': (el) => {
    const item = state.keywords.items.find((x) => String(x.id) === String(el.dataset.id));
    if (!item) return;
    openModal(modalShell('删除关键词', `确认删除「${esc(item.keyword)}」？`,
      `<p class="sub">所属分类「${esc(item.categoryPath || '—')}」，删除后不可恢复。</p>`,
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="kw-delete-confirm" data-id="${item.id}">删除关键词</button>`));
  },
  'kw-delete-confirm': async (el) => {
    const ks = state.keywords;
    try { await API.del(`/keywords/${el.dataset.id}`); } catch (e) { return; }
    if (ks.items.length <= 1 && ks.page > 1) ks.page -= 1;
    closeModal();
    await kwReload(false);
    toast('关键词已删除');
  },
  'kw-save': async (el) => {
    const id = el.dataset.id;
    const keyword = $('#kw-keyword').value.trim();
    const categoryId = Number($('#kw-category').value);
    if (!keyword) { toast('请填写关键词', 'err'); return; }
    if (!categoryId) { toast('请选择所属分类', 'err'); return; }
    try {
      if (id) await API.put(`/keywords/${id}`, { keyword, categoryId });
      else await API.post('/keywords', { keyword, categoryId });
    } catch (e) { return; }
    closeModal();
    await kwReload(false);
    toast(id ? '关键词已保存' : '关键词已创建');
  },
  'kw-cat-new': () => categoryModal(),
  'kw-cat-edit': (el) => {
    const item = state.keywords.categories.find((x) => String(x.id) === String(el.dataset.id));
    if (item) categoryModal(item);
  },
  'kw-cat-delete': (el) => {
    const item = state.keywords.categories.find((x) => String(x.id) === String(el.dataset.id));
    if (!item) return;
    const refs = [];
    if (item.childCount) refs.push(`${item.childCount} 个下级分类`);
    if (item.keywordCount) refs.push(`${item.keywordCount} 个关键词`);
    openModal(modalShell('删除分类', `确认删除「${esc(item.path)}」？`,
      `<p class="sub">${refs.length ? `该分类下还有 ${refs.join('、')}，需要先处理后才能删除。` : '该分类下没有下级分类与关键词，删除后不可恢复。'}</p>`,
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="kw-cat-delete-confirm" data-id="${item.id}">删除分类</button>`));
  },
  'kw-cat-delete-confirm': async (el) => {
    try { await API.del(`/keyword-categories/${el.dataset.id}`); } catch (e) { return; }
    closeModal();
    await kwReload(false);
    toast('分类已删除');
  },
  'kw-cat-save': async (el) => {
    const id = el.dataset.id;
    const name = $('#kw-cat-name').value.trim();
    const parentRaw = $('#kw-cat-parent').value;
    const parentId = parentRaw ? Number(parentRaw) : null;
    if (!name) { toast('请填写分类名称', 'err'); return; }
    try {
      if (id) await API.put(`/keyword-categories/${id}`, { name, parentId });
      else await API.post('/keyword-categories', { name, parentId });
    } catch (e) { return; }
    closeModal();
    await kwReload(false);
    toast(id ? '分类已保存' : '分类已创建');
  }
});

let kwSearchTimer = null;
INPUT_HANDLERS['kw-q'] = (el) => {
  const ks = state.keywords;
  ks.q = el.value.trim();
  ks.page = 1;
  clearTimeout(kwSearchTimer);
  kwSearchTimer = setTimeout(() => kwReload(true), 300);
};

CHANGE_HANDLERS['kw-cat-filter'] = (el) => {
  const ks = state.keywords;
  ks.categoryId = el.value ? Number(el.value) : '';
  ks.page = 1;
  kwReload(true);
};
