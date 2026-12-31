/* =========================================================
   GLINT · 素材库（筛选 / 双视图 / 详情抽屉 / 新增素材）
   ========================================================= */

function coverBg(m) {
  return `background:${coverGradient(m.cover)}`;
}

function platformChip(p, on, count) {
  return `<button class="pchip ${on ? 'on' : ''}" data-act="filter-platform" data-v="${p.id}">
    <i style="background:${p.color}"></i>${esc(p.name)}${p.status === 'reserved' ? '<span class="badge idle" style="height:15px;font-size:9px;padding:0 5px">待接入</span>' : ''}${count == null ? '' : `<b>${fmt(count)}</b>`}
  </button>`;
}

function batchOptions() {
  const cur = state.filters.batch;
  const names = [];
  state.materials.items.forEach((m) => { if (m.batch && !names.includes(m.batch)) names.push(m.batch); });
  if (cur !== 'all' && !names.includes(cur)) names.push(cur);
  return ['<option value="all">全部批次</option>']
    .concat(names.map((b) => `<option value="${esc(b)}" ${cur === b ? 'selected' : ''}>${esc(b)}</option>`)).join('');
}

function libraryView() {
  const f = state.filters;
  const viral = currentRoute() === 'viral';
  const dist = (!viral && state.overview && state.overview.platformDist) || [];
  const countOf = (id) => { const d = dist.find((p) => p.id === id); return d ? d.count : null; };
  const allCount = !viral && state.overview ? state.overview.materialTotal : null;
  const chips = [platformChip({ id: 'all', name: '全部渠道', color: '#8a9099' }, f.platform === 'all', allCount)]
    .concat(state.meta.platforms.map((p) => platformChip(p, f.platform === p.id, countOf(p.id))))
    .join('');

  const tagOpts = ['<option value="all">全部标签</option>']
    .concat(state.meta.tags.map((t) => `<option value="${esc(t.name)}" ${f.tag === t.name ? 'selected' : ''}>${esc(t.name)}${viral ? '' : `（${esc(t.count)}）`}</option>`)).join('');
  const batchOpts = batchOptions();

  return `
  <div class="page-head">
    <div>
      <p class="eyebrow">${viral ? 'Viral Library' : 'Library'}</p>
      <h1>${viral ? '爆款库' : '素材库'}</h1>
      <p class="sub">${viral ? '通过链接或开放 API 导入的小红书笔记' : `共 ${allCount == null ? '—' : fmt(allCount)} 条素材 · ${state.meta.tags.length} 个标签`}</p>
    </div>
    <div class="head-actions">
      ${can('library.write') ? `<button class="btn btn-primary" data-act="${viral ? 'import-viral' : 'new-material'}">${icon('plus')} ${viral ? '导入爆款' : '新增素材'}</button>` : ''}
    </div>
  </div>

  <div class="library-bar">
    <div class="search">
      ${icon('search')}
      <input id="mat-search" placeholder="搜索标题、作者、内容或备注…" value="${esc(f.q)}" aria-label="搜索素材">
      <kbd>Ctrl K</kbd>
    </div>
    <div class="segmented" role="group" aria-label="内容类型">
      <button class="${f.type === 'all' ? 'on' : ''}" data-act="filter-type" data-v="all">全部</button>
      <button class="${f.type === 'article' ? 'on' : ''}" data-act="filter-type" data-v="article">文章</button>
      <button class="${f.type === 'comment' ? 'on' : ''}" data-act="filter-type" data-v="comment">评论</button>
    </div>
    ${viral ? `<select class="select" id="mat-decomposition" aria-label="拆解状态">
      <option value="all">拆解状态 · 全部</option>
      <option value="pending" ${f.decomposition === 'pending' ? 'selected' : ''}>待拆解</option>
      <option value="running" ${f.decomposition === 'running' ? 'selected' : ''}>拆解中</option>
      <option value="done" ${f.decomposition === 'done' ? 'selected' : ''}>已拆解</option>
    </select>` : ''}
    <select class="select" id="mat-tag" aria-label="按标签筛选">${tagOpts}</select>
    <select class="select" id="mat-batch" aria-label="按批次筛选">${batchOpts}</select>
    <select class="select" id="mat-sort" aria-label="排序方式">
      <option value="new" ${f.sort === 'new' ? 'selected' : ''}>最新采集</option>
      <option value="hot" ${f.sort === 'hot' ? 'selected' : ''}>互动最高</option>
      <option value="old" ${f.sort === 'old' ? 'selected' : ''}>最早采集</option>
      <option value="title" ${f.sort === 'title' ? 'selected' : ''}>标题排序</option>
    </select>
    <div class="view-toggle" role="group" aria-label="视图切换">
      <button class="${f.view === 'grid' ? 'on' : ''}" data-act="mat-view" data-v="grid" aria-label="卡片视图">${icon('gridview')}</button>
      <button class="${f.view === 'table' ? 'on' : ''}" data-act="mat-view" data-v="table" aria-label="表格视图">${icon('listview')}</button>
    </div>
  </div>

  <div class="platform-row">${chips}</div>
  <div class="results-meta" id="mat-meta">${libraryMeta()}</div>
  <div id="mat-results">${resultsHtml()}</div>`;
}

function libraryMeta() {
  const f = state.filters;
  const active = f.q || f.platform !== 'all' || f.type !== 'all' || f.tag !== 'all' || f.batch !== 'all' || f.decomposition !== 'all';
  const total = state.materials.loaded ? fmt(state.materials.total) : '—';
  return `<span>当前显示 <span class="rm-count">${total}</span> 条匹配结果</span>
    ${active ? `<button class="btn btn-ghost btn-sm clear" data-act="clear-filters">${icon('x')} 清除筛选</button>` : ''}`;
}

function resultsHtml() {
  const error = state.loadError[currentRoute()] || state.materials.error;
  if (error) return errorHtml(error);
  if (!state.materials.loaded) return loadingHtml();
  const list = state.materials.items;
  if (!list.length) {
    const f = state.filters;
    if (currentRoute() === 'viral' && !f.q && [f.platform, f.tag, f.batch, f.type, f.decomposition].every((v) => v === 'all')) {
      return `<div class="empty">${icon('link')}<h4>还没有爆款笔记</h4><p>${can('library.write') ? '点击「导入爆款」，添加第一篇小红书笔记。' : '等待有写入权限的成员导入笔记。'}</p></div>`;
    }
    return `<div class="empty">${icon('search')}<h4>没有符合条件的素材</h4><p>换一个关键词，或清除当前的渠道与标签筛选。</p><button class="btn btn-sm" data-act="clear-filters">清除全部筛选</button></div>`;
  }
  return state.filters.view === 'table' ? tableHtml(list) : gridHtml(list);
}

function pagerHtml() {
  const { page, size, total } = state.materials;
  const pages = Math.max(1, Math.ceil((total || 0) / size));
  const nums = [];
  for (let n = 1; n <= pages; n++) {
    if (n === 1 || n === pages || (n >= page - 1 && n <= page + 1)) nums.push(n);
    else if (nums[nums.length - 1] !== '…') nums.push('…');
  }
  const numBtns = nums.map((n) => (n === '…'
    ? '<span class="pg-sep">…</span>'
    : `<button class="pg ${n === page ? 'on' : ''}" data-act="page-jump" data-v="${n}">${n}</button>`)).join('');
  return `<div class="pager">
    <button class="pg" data-act="page-jump" data-v="prev" aria-label="上一页" ${page <= 1 ? 'disabled' : ''}>${icon('left')}</button>
    ${numBtns}
    <button class="pg" data-act="page-jump" data-v="next" aria-label="下一页" ${page >= pages ? 'disabled' : ''}>${icon('right')}</button>
    <span class="pg-info">每页 ${size} 条 · 共 ${fmt(total)} 条</span>
  </div>`;
}

function breakdownButton(m) {
  const label = m.task?.status === 'running' ? '查看拆解进度' : m.decomposed ? '查看拆解' : '一键爆款拆解';
  return `<button type="button" class="btn btn-sm viral-action" data-act="start-breakdown" data-id="${esc(m.id)}">${icon('spark')} ${label}</button>`;
}

function decompositionBadge(m) {
  const task = m.task;
  if (!m.viral && !m.decomposed && !task) return '';
  const [cls, text] = task?.status === 'running' ? ['warn', '拆解中' + bdStage(task)] : task && !m.decomposed ? ['fail', '拆解失败']
    : m.decomposed ? ['ok', '已拆解'] : ['idle', '待拆解'];
  return `<span class="badge no-dot ${cls}">${text}</span>`;
}

function viralTools(m) {
  if (!m.viral) return '';
  const summary = m.aiSummary ? `<p class="viral-summary">${esc(m.aiSummary)}</p>` : '';
  const generate = !m.aiSummary && can('library.write') ? `<button class="comment-link" title="调用拆解模型生成一句话总结，可能产生费用" data-act="viral-summary" data-id="${esc(m.id)}">生成 AI 总结</button>` : '';
  return `${summary}<div class="viral-extras">${generate}<button class="comment-link" data-act="viral-recreate">一键复刻</button></div>`;
}

function gridHtml(list) {
  const cards = list.map((m) => {
    const p = platformOf(m.platform);
    const tags = m.tags || [];
    return `<article class="mat-card" data-act="open-material" data-id="${esc(m.id)}">
      <div class="mat-cover">
        ${coverImage(m, 'media-card', true)}
      </div>
      <div class="mat-body">
        <div class="mat-cover-meta"><span class="badge no-dot" style="background:${p.tint};color:${p.color}">${esc(p.name)}</span><span>${m.isVideo ? '视频' : typeLabel(m.type)}</span>${decompositionBadge(m)}<button class="mat-star ${m.starred ? 'is-on' : ''}" data-act="star" data-id="${esc(m.id)}" aria-label="个人收藏" aria-pressed="${!!m.starred}">${icon('star')}</button></div>
        <div class="mat-tags">${tags.slice(0, 3).map((t) => `<button class="tag" data-act="filter-tag" data-tag="${esc(t)}">${esc(t)}</button>`).join('')}</div>
        <h3 class="mat-title">${sourceLink(m, esc(m.title), '', `打开原文：${m.title}`)}</h3>
        <div class="mat-tools"><span>平台收藏 ${m.stats && m.stats.collects != null ? esc(fmt(m.stats.collects)) : '—'}</span>${breakdownButton(m)}</div>
        ${currentRoute() === 'viral' ? viralTools(m) : ''}
      </div>
    </article>`;
  }).join('');
  return `<div class="mat-grid">${cards}</div>
    ${pagerHtml()}`;
}

function tableHtml(list) {
  const rows = list.map((m) => {
    const p = platformOf(m.platform);
    const tags = m.tags || [];
    const batchName = batchOf(m.batch).name;
    return `<tr data-act="open-material" data-id="${esc(m.id)}">
      <td>
        <div class="cell-title">
          ${coverImage(m, 'media-thumb', true)}
          <span class="ct-main">${sourceLink(m, esc(m.title), 'ct-t', `打开原文：${m.title}`)}<span class="ct-s">${esc(m.author)} ${decompositionBadge(m)}</span></span>
        </div>
      </td>
      <td><span class="badge no-dot" style="background:${p.tint};color:${p.color};border-color:transparent">${esc(p.name)}</span></td>
      <td><span class="badge ${m.type === 'comment' ? 'warn' : 'idle'}">${m.isVideo ? '视频' : typeLabel(m.type)}</span></td>
      <td><div class="row-tags">${tags.slice(0, 2).map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</div></td>
      <td>${engagementHtml(m.stats, false, false, true)}</td>
      <td class="num">${esc(batchName.length > 10 ? batchName.slice(0, 10) + '…' : batchName)}</td>
      <td class="num">${fmtTime(m.collectedAt)}</td>
      <td class="row-act"><button class="btn btn-sm" data-act="open-material" data-id="${esc(m.id)}">查看</button> ${breakdownButton(m)}</td>
    </tr>`;
  }).join('');
  return `<div class="table-wrap">
    <table class="tbl">
      <thead><tr><th>素材</th><th>平台</th><th>类型</th><th>标签</th><th>互动</th><th>批次</th><th>采集时间</th><th style="text-align:right">操作</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </div>
  ${pagerHtml()}`;
}

function updateMaterialResults() {
  const box = $('#mat-results');
  const meta = $('#mat-meta');
  if (box) box.innerHTML = resultsHtml();
  if (meta) meta.innerHTML = libraryMeta();
}

/* ---------------- 接口 ---------------- */
async function fetchMaterials() {
  const f = state.filters;
  const m = state.materials;
  const request = ++m.request;
  m.error = '';
  m.loaded = false;
  updateMaterialResults();
  let data;
  try {
    data = await API.get('/materials', {
      q: f.q, platform: f.platform, type: f.type, tag: f.tag, batch: f.batch,
      sort: f.sort, page: m.page, size: m.size, ...(m === state.viral ? { viral: true, decomposition: f.decomposition } : {})
    });
  } catch (e) {
    if (request === m.request) m.error = e.message || '素材加载失败';
    return;
  }
  if (request !== m.request) return;
  if (m === state.viral && data.items.some((item) => !item.viral)) {
    m.error = '当前后端尚未启用爆款库，请重启服务后刷新。';
    return;
  }
  m.items = (data && data.items) || [];
  m.total = (data && data.total) || 0;
  m.page = (data && data.page) || m.page;
  m.size = (data && data.size) || m.size;
  m.loaded = true;
  m.items.forEach((x) => { m.byId[String(x.id)] = x; });
}

async function loadLibrary() {
  if (!can('library.view')) return;
  const requests = [fetchMaterials()];
  if (currentRoute() === 'library' && !state.overview) requests.push(loadOverview().catch(() => {}));
  await Promise.all(requests);
}
ROUTE_LOADERS.library = ROUTE_LOADERS.viral = loadLibrary;

async function reloadLibrary() {
  const route = currentRoute();
  const m = state.materials;
  clearTimeout(matSearchTimer);
  const loading = fetchMaterials();
  const request = m.request;
  await loading;
  if (['library', 'viral'].includes(route) && currentRoute() === route && m === state.materials && m.request === request) renderPage();
}

function materialImages(m) {
  if (!Array.isArray(m.images) || !m.images.length) return '';
  return `<section class="detail-sec"><h4>正文图片 · ${m.images.length}</h4><ol class="material-images">${m.images.map((url, i) =>
    `<li>${coverImage({ coverUrl: url, title: `正文图 ${i + 1}` }, 'media-inline')}<span>${i + 1}</span></li>`).join('')}</ol></section>`;
}

function viralModal() {
  if (!can('library.write') || currentRoute() !== 'viral') return;
  const body = `<form id="viral-form" class="form-grid">
    <div class="field full"><label for="viral-platform">平台</label><select id="viral-platform" class="select"><option>小红书</option><option disabled>抖音（暂未开放）</option></select></div>
    <div class="field full"><label for="viral-url">笔记链接（每行一条）</label><textarea class="input" id="viral-url" rows="6" style="height:auto;resize:vertical" required spellcheck="false" placeholder="https://www.xiaohongshu.com/explore/…&#10;https://xhslink.com/a/…" aria-describedby="viral-fee viral-error"></textarea>
      <small id="viral-fee">逐条查询 TikHub，可能按条计费。关闭窗口将停止提交后续链接。</small><small role="alert" id="viral-error" style="white-space:pre-line;max-height:120px;overflow:auto"></small></div></form>`;
  openModal(modalShell('导入爆款', '粘贴多条小红书链接，自动忽略空行和重复链接', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" type="submit" form="viral-form">确认导入</button>`));
  $('#viral-url').focus();
}

async function importViral(form) {
  const list = state.viral;
  if (currentRoute() !== 'viral' || !can('library.write') || list.importing) return;
  const input = $('#viral-url', form);
  const error = $('#viral-error', form);
  const button = $('button[form="viral-form"]');
  const urls = [...new Set(input.value.split(/[\r\n]+/).map(s => s.trim()).filter(Boolean))];
  if (!urls.length) {
    error.textContent = '请至少输入一条小红书笔记链接。';
    input.focus();
    return;
  }
  error.textContent = '';
  list.importing = input.readOnly = button.disabled = true;
  const failed = [];
  const items = new Map();
  try {
    for (const [i, url] of urls.entries()) {
      if (!form.isConnected || currentRoute() !== 'viral' || list !== state.viral) break;
      button.textContent = `正在导入 ${i + 1}/${urls.length}`;
      if (!sourceUrl(url) || /\s/.test(url) || !/^(?:(?:www\.|m\.)?xiaohongshu\.com|(?:www\.)?xhslink\.(?:com|cn))$/i.test(new URL(url).hostname)) {
        failed.push({ url, message: '请输入有效的小红书笔记链接。' });
        continue;
      }
      try {
        const item = await API.post('/viral/import', { url });
        items.set(item.id, item);
      } catch (e) {
        failed.push({ url, message: e.message || '导入失败，请稍后重试。' });
      }
    }
    if (list !== state.viral) return;
    if (items.size) {
      state.overview = null;
      state.metaLoaded = false;
      state.library.loaded = list.loaded = false;
      items.forEach(item => { list.byId[item.id] = item; });
      if (currentRoute() === 'viral') {
        list.filters = materialList(list.filters.view).filters;
        list.page = 1;
        ++list.detailRequest;
        reloadLibrary();
      }
    }
    if (!form.isConnected || currentRoute() !== 'viral') return;
    if (failed.length) {
      input.value = failed.map(f => f.url).join('\n');
      error.textContent = `成功 ${urls.length - failed.length} 条，失败 ${failed.length} 条。仅保留失败链接，可修改后重试。\n` +
        failed.map((f, i) => `第 ${i + 1} 行：${f.message}`).join('\n');
      input.focus();
      return;
    }
    closeModal();
    if (urls.length === 1) showMaterial(items.values().next().value);
    toast(`导入完成，已关联 ${items.size} 篇笔记`);
  } finally {
    list.importing = input.readOnly = button.disabled = false;
    button.textContent = '确认导入';
  }
}

/* ---------------- 素材详情抽屉 ---------------- */
function showMaterial(m) {
  openDrawer(drawerHtml(m));
  const dialog = $('.material-dialog');
  $('.dh-close', dialog).focus({ preventScroll: true });
  loadComments($('#material-comments > .comment-list', dialog));
}

document.addEventListener('error', event => {
  const video = event.target;
  if (!video.matches?.('.material-dialog video, .bd-preview video')) return;
  video.hidden = true;
  video.nextElementSibling.hidden = false;
}, true);

function detailMedia(m) {
  const video = mediaUrl(m.videoUrl);
  const poster = mediaUrl(m.coverUrl);
  const pictures = m.images || [];
  const cover = poster && !pictures.includes(m.coverUrl) ? coverImage(m, 'note-poster') : '';
  const player = video ? `<video controls playsinline preload="none" aria-label="${esc(m.title || '视频')}" src="${esc(video)}" poster="${esc(poster)}"></video>` : '';
  const fallback = `<div class="video-fallback" ${video ? 'hidden' : ''}>${cover}<p role="status">视频暂时无法播放，请打开原文观看。</p></div>`;
  return `${m.isVideo || video ? player + fallback : pictures.length ? '' : cover}${materialImages(m)}`;
}

function drawerHtml(m) {
  const p = platformOf(m.platform);
  const b = batchOf(m.batch);
  const tags = m.tags || [];
  const src = m.source && m.source.reviewItemId ? m.source : null;
  const sourceSec = src ? `<section class="detail-sec"><h4>来源 · 审核入库</h4><dl class="detail-grid">
        <div><dt>审核项</dt><dd class="mono">#${src.reviewItemId}</dd></div>
        <div><dt>采集批次</dt><dd class="mono">${src.batchId == null ? '—' : `#${src.batchId}`}</dd></div>
        <div><dt>条件预设</dt><dd class="mono">${src.presetId == null ? '—' : `#${src.presetId}`}</dd></div>
        <div><dt>初筛模型</dt><dd>${esc(src.aiModel || '—')}${src.aiScore == null ? '' : ` · ${Math.round(src.aiScore * 100)} 分`}</dd></div>
      </dl></section>` : '';
  return `<div class="scrim" data-act="close-drawer"></div>
  <div class="drawer material-dialog" role="dialog" aria-modal="true" aria-labelledby="material-title">
    <div class="drawer-head">
      <h2 id="material-title">${esc(m.title || '无标题')}</h2>
      <button class="btn btn-sm dh-close" data-act="close-drawer">关闭</button>
    </div>
    <div class="drawer-body" tabindex="0">
      <p class="note-meta">${m.isVideo ? '视频' : m.type === 'comment' ? '评论' : m.images?.length || m.coverUrl ? '图文' : '文章'} · ${esc(m.author || '未知作者')} · ${fmtFull(m.collectedAt)} 采集</p>
      ${engagementHtml(m.stats, true, false, true)}
      ${m.content ? `<p class="note-content">${esc(m.content)}</p>` : ''}
      ${tags.length ? `<div class="detail-tags">${tags.map(t => `<button class="tag" data-act="filter-tag" data-tag="${esc(t)}">${esc(t)}</button>`).join('')}</div>` : ''}
      ${detailMedia(m)}
      ${viralTools(m)}
      <div class="note-tools source-actions">
        ${sourceLink(m, `在${esc(p.name)}打开`, 'note-original')}
        <button class="btn btn-sm ${m.starred ? 'btn-terra' : ''}" data-act="star" data-id="${esc(m.id)}" aria-pressed="${!!m.starred}">${icon('star')} ${m.starred ? '已加入个人收藏' : '个人收藏'}</button>
        ${breakdownButton(m)}
        <button class="btn btn-sm" data-act="copy-link" data-id="${esc(m.id)}">复制链接</button>
      </div>
      ${m.note ? `<section class="detail-sec"><h4>备注</h4><p>${esc(m.note)}</p></section>` : ''}
      <section id="material-comments" data-material="${esc(m.id)}" aria-label="评论区">
        <header><h3>评论${m.stats?.comments != null ? `（${fmt(m.stats.comments)}）` : ''}</h3><span aria-live="polite"></span></header>
        <div class="comment-list"></div>
      </section>
      <details class="note-info"><summary>采集信息与原始链接</summary>
      <dl class="detail-grid">
        <div><dt>采集批次</dt><dd>${esc(b.name)}</dd></div>
        <div><dt>素材编号</dt><dd class="mono">${esc(String(m.id))}-${esc(String(m.platform).toUpperCase())}</dd></div>
        <div><dt>内容类型</dt><dd>${m.isVideo ? '视频' : typeLabel(m.type)}</dd></div>
      </dl>

      ${sourceSec}
      <div class="url-box">${icon('link')}<span>${esc(m.url || '未提供原始链接')}</span></div>
      </details>
    </div>
  </div>`;
}

async function openMaterial(id) {
  const list = state.materials;
  const route = currentRoute();
  const seq = routeSeq;
  const request = ++list.detailRequest;
  try {
    const m = await API.get(`/materials/${encodeURIComponent(id)}`);
    if (seq !== routeSeq || currentRoute() !== route || state.materials !== list || request !== list.detailRequest || $('#modal-root').innerHTML) return;
    list.byId[String(m.id)] = m;
    showMaterial(m);
  } catch (e) { /* API 已提示加载错误 */ }
}

/* ---------------- 新增素材 ---------------- */
function newMaterialModal() {
  state.newTags = [];
  const platformOpts = state.meta.platforms.map((p) => `<option value="${p.id}">${esc(p.name)}${p.status === 'reserved' ? '（待接入）' : ''}</option>`).join('');
  const tagChoices = state.meta.tags.map((t) => `<button class="tag-pick" data-act="pick-tag" data-tag="${esc(t.name)}">${esc(t.name)}</button>`).join('');
  const body = `<div class="form-grid">
    <div class="field"><label for="nm-platform">平台</label><select class="select" id="nm-platform">${platformOpts}</select></div>
    <div class="field"><label for="nm-type">类型</label><select class="select" id="nm-type"><option value="article">文章</option><option value="comment">评论</option></select></div>
    <div class="field full"><label for="nm-title">标题 <span class="req">*</span></label><input class="input" id="nm-title" placeholder="这条素材最值得记住的一句话"></div>
    <div class="field"><label for="nm-author">作者</label><input class="input" id="nm-author" placeholder="原作者 / 账号"></div>
    <div class="field"><label for="nm-url">原始链接</label><input class="input" id="nm-url" placeholder="https://"></div>
    <div class="field full"><label>标签（可多选）</label><div class="tag-picker">${tagChoices}</div></div>
    <div class="field full"><label for="nm-content">内容</label><textarea class="textarea" id="nm-content" placeholder="正文摘录或评论原文"></textarea></div>
    <div class="field full"><label for="nm-note">备注</label><textarea class="textarea" id="nm-note" placeholder="为什么值得收藏？可以怎么用？" style="min-height:64px"></textarea></div>
    <div class="field full"><label for="nm-batch">归属批次</label><select class="select" id="nm-batch"><option value="">不归属批次</option></select></div>
  </div>`;
  openModal(modalShell('新增素材', '手动补录一条灵感，保存后可在素材库中检索', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="save-material">保存素材</button>`));
}

function commentHtml(item, floor) {
  const replies = item.replyCount ? `
    <button class="comment-link" data-act="toggle-comments" aria-expanded="false" aria-controls="replies-${item.id}">
      <span>查看 ${fmt(item.replyCount)} 条回复</span><span>收起回复</span>
    </button>
    <div hidden class="comment-list replies" id="replies-${item.id}" data-parent="${item.id}"></div>` : '';
  return `<article class="comment-entry">
    <header><strong>${esc(item.author || '未知作者')}</strong>${floor ? `<span>${floor} 楼</span>` : ''}</header>
    <p>${esc(item.content)}</p>
    <small>${[item.publishedAt && fmtFull(item.publishedAt), item.likes != null && `点赞 ${fmt(item.likes)}`].filter(Boolean).join(' · ')}</small>
    ${replies}
  </article>`;
}

async function loadComments(list, page = 1) {
  const panel = list.closest('#material-comments');
  const parentId = list.dataset.parent;
  if (list.hasAttribute('aria-busy')) return;
  list.setAttribute('aria-busy', 'true');
  const status = document.createElement('div');
  status.className = 'comment-status';
  status.setAttribute('role', 'status');
  status.textContent = '正在加载评论…';
  list.append(status);
  try {
    const data = await API.get(`/materials/${panel.dataset.material}/comments`, { page, parentId }, { silent: true });
    if (!list.isConnected) return;
    $('header span', panel).textContent = `已采集 ${fmt(data.collectedTotal)} 条（含回复）`;
    const offset = (page - 1) * data.size;
    status.insertAdjacentHTML('beforebegin', data.items.map((item, i) => commentHtml(item, parentId ? null : offset + i + 1)).join(''));
    if (!data.total) status.textContent = parentId ? '暂无回复' : '尚未采集这篇素材的评论';
    else if (offset + data.items.length < data.total) {
      status.innerHTML = `<button class="comment-link" data-act="more-comments" data-page="${page + 1}">加载更多${parentId ? '回复' : '评论'}</button>`;
    } else status.remove();
  } catch {
    status.innerHTML = `加载失败，<button class="comment-link" data-act="more-comments" data-page="${page}">重新加载</button>`;
  } finally {
    list.removeAttribute('aria-busy');
  }
}

Object.assign(H, {
  'import-viral': () => state.viral.importing ? toast('笔记正在导入，请稍候', 'warn') : viralModal(),
  'pending-viral': () => {
    state.viral.filters = { ...materialList(state.viral.filters.view).filters, decomposition: 'pending' };
    state.viral.page = 1;
    location.hash = '#/viral';
  },
  'trace-material': (el) => {
    state.library.filters = { ...materialList('table').filters, q: el.dataset.title };
    state.library.page = 1;
    location.hash = '#/library';
  },
  'viral-recreate': () => toast('一键复刻暂未开放，可先将拆解结果加入模板库。'),
  'viral-summary': async (el) => {
    const id = el.dataset.id;
    const list = state.materials;
    const m = list.byId[id];
    if (!m || m.aiSummary || !can('library.write')) return;
    el.disabled = true;
    el.textContent = '总结中…';
    try {
      const { aiSummary } = await API.post(`/materials/${id}/summary`, {});
      if (list !== state.viral && list !== state.library) return;
      for (const cache of [state.viral, state.library]) {
        if (cache.byId[id]) cache.byId[id].aiSummary = aiSummary;
        const card = cache.items.find(item => String(item.id) === id);
        if (card) card.aiSummary = aiSummary;
      }
      if (el.isConnected && el.closest('.material-dialog')) el.parentElement.outerHTML = viralTools({ ...m, aiSummary });
      if (state.materials === list) updateMaterialResults();
    } catch {
      el.disabled = false;
      el.textContent = '生成 AI 总结';
    }
  },
  'start-breakdown': (el) => {
    const item = state.materials.byId[el.dataset.id];
    if (!item) return;
    location.hash = `#/breakdown/${item.decomposed && item.task?.status !== 'running' ? 'results' : 'tasks'}/${encodeURIComponent(item.id)}`;
  },
  'toggle-comments': (el) => {
    const target = document.getElementById(el.getAttribute('aria-controls'));
    target.hidden = !target.hidden;
    el.setAttribute('aria-expanded', String(!target.hidden));
    const list = target.matches('.comment-list') ? target : $('.comment-list', target);
    if (!target.hidden && !list.childElementCount) loadComments(list);
  },
  'more-comments': (el) => {
    const list = el.closest('.comment-list');
    el.closest('.comment-status').remove();
    loadComments(list, Number(el.dataset.page));
  },
  'new-material': () => { newMaterialModal(); },
  'pick-tag': (el) => {
    const t = el.dataset.tag;
    if (state.newTags.includes(t)) state.newTags = state.newTags.filter((x) => x !== t);
    else state.newTags.push(t);
    el.classList.toggle('on');
  },
  'save-material': async () => {
    const title = $('#nm-title').value.trim();
    if (!title) { toast('请先填写素材标题', 'err'); $('#nm-title').focus(); return; }
    try {
      await API.post('/materials', {
        platform: $('#nm-platform').value,
        type: $('#nm-type').value,
        title,
        author: $('#nm-author').value.trim(),
        url: $('#nm-url').value.trim(),
        tags: state.newTags.slice(),
        content: $('#nm-content').value.trim(),
        note: $('#nm-note').value.trim(),
        batch: $('#nm-batch').value || null
      });
    } catch (e) { return; }
    closeModal();
    state.metaLoaded = false;   /* 标签计数变化 */
    state.overview = null;      /* 概览统计变化 */
    state.materials.page = 1;
    toast('素材已入库，可在素材库中查看');
    const route = currentRoute();
    if (route === 'library' || route === 'dashboard') loadRoute(route);
  },
  'open-material': (el) => openMaterial(el.dataset.id),
  'filter-platform': (el) => { state.filters.platform = el.dataset.v; state.materials.page = 1; reloadLibrary(); },
  'filter-type': (el) => { state.filters.type = el.dataset.v; state.materials.page = 1; reloadLibrary(); },
  'filter-tag': (el) => {
    state.filters.tag = el.dataset.tag;
    state.materials.page = 1;
    closeDrawer();
    toast(`已按标签「${el.dataset.tag}」筛选`);
    if (!['library', 'viral'].includes(currentRoute())) location.hash = '#/library';
    else reloadLibrary();
  },
  'mat-view': (el) => { state.filters.view = el.dataset.v; renderPage(); },
  'clear-filters': () => {
    state.materials.filters = materialList(state.filters.view).filters;
    state.materials.page = 1;
    reloadLibrary();
    toast('已清除全部筛选');
  },
  'star': async (el) => {
    const id = el.dataset.id;
    const list = state.materials;
    const m = list.byId[id];
    if (!m) return;
    let next;
    try {
      const res = await API.patch(`/materials/${id}/star`, { starred: !m.starred });
      next = res && res.id != null ? res : { ...m, starred: res ? !!res.starred : !m.starred };
    } catch (e) { return; }
    if (![state.library, state.viral].includes(list)) return;
    for (const cache of [state.library, state.viral]) {
      if (cache.byId[id]) cache.byId[id].starred = next.starred;
      const row = cache.items.find((x) => String(x.id) === id);
      if (row) row.starred = next.starred;
    }
    if (el.closest('.drawer') && el.isConnected) {
      el.classList.toggle('btn-terra', next.starred);
      el.setAttribute('aria-pressed', String(next.starred));
      el.innerHTML = `${icon('star')} ${next.starred ? '已加入个人收藏' : '个人收藏'}`;
    }
    updateMaterialResults();
    toast(next.starred ? '已加入收藏' : '已取消收藏');
  },
  'copy-link': (el) => {
    const m = state.materials.byId[el.dataset.id];
    if (!m) return;
    copyText(m.url);
    toast('原文链接已复制');
  },
  'page-jump': async (el) => {
    const m = state.materials;
    const pages = Math.max(1, Math.ceil(m.total / m.size));
    const v = el.dataset.v;
    const next = v === 'prev' ? Math.max(1, m.page - 1) : v === 'next' ? Math.min(pages, m.page + 1) : (Number(v) || m.page);
    if (next === m.page) return;
    m.page = next;
    await reloadLibrary();
  }
});

let matSearchTimer = null;
INPUT_HANDLERS['mat-search'] = (el) => {
  state.filters.q = el.value.trim();
  state.materials.page = 1;
  clearTimeout(matSearchTimer);
  const list = state.materials;
  const request = ++list.request;
  const route = currentRoute();
  matSearchTimer = setTimeout(() => {
    if (currentRoute() === route && state.materials === list && request === list.request) fetchMaterials().then(updateMaterialResults);
  }, 300);
};
CHANGE_HANDLERS['mat-decomposition'] = (el) => { state.filters.decomposition = el.value; state.materials.page = 1; fetchMaterials().then(updateMaterialResults, () => {}); };
CHANGE_HANDLERS['mat-tag'] = (el) => { state.filters.tag = el.value; state.materials.page = 1; fetchMaterials().then(updateMaterialResults, () => {}); };
CHANGE_HANDLERS['mat-batch'] = (el) => { state.filters.batch = el.value; state.materials.page = 1; fetchMaterials().then(updateMaterialResults, () => {}); };
CHANGE_HANDLERS['mat-sort'] = (el) => { state.filters.sort = el.value; state.materials.page = 1; fetchMaterials().then(updateMaterialResults, () => {}); };
