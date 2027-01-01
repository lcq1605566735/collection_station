/* 爆款拆解与模板库 */
const BD_COMMON = [['topic','选题层'], ['hook','钩子层'], ['structure','结构层'], ['spread','传播层'], ['conversion','转化层'], ['data','数据层']];
const BD_VIDEO = [['first3','开头 3 秒'], ['density','信息密度曲线'], ['emotion','情绪曲线与爽点位置'], ['editing','节奏与剪辑'], ['audiovisual','视听语言'], ['persona','人设与出镜'], ['ending','结尾设计']];
const BD_ARTICLE = [['headline','标题与首图'], ['layout','排版与扫读路径'], ['density','信息结构与密度'], ['images','图片的信息功能'], ['value','获得感与收藏价值'], ['search','搜索与长尾'], ['comments','评论区与正文关系']];
const BD_TABS = { tasks: '拆解任务列表', results: '拆解结果', templates: '模板库' };
/* REQ-037：视频拆解阶段进度，与后端 STAGE_LABELS 对应 */
const BD_STAGES = { parse: '解析', download: '下载', analyze: '分析', frames: '抽帧', model: '模型', persist: '落库' };
const bdStage = task => (task?.stage && BD_STAGES[task.stage] ? ` · ${BD_STAGES[task.stage]}` : '');
function bdRoute() {
  const [, , name, id, page] = location.hash.split('/');
  return { tab: Object.hasOwn(BD_TABS, name) ? name : 'tasks', id: /^\d+$/.test(id) ? id : null,
    page: /^[1-9]\d*$/.test(page) ? Number(page) : 1 };
}
const BD_HOME = {
  douyin: 'www.douyin.com', xhs: 'www.xiaohongshu.com', bili: 'www.bilibili.com', weibo: 'weibo.com',
  wx: 'mp.weixin.qq.com', toutiao: 'www.toutiao.com', zhihu: 'www.zhihu.com', baidu: 'www.baidu.com', google: 'www.google.com'
};

function bdOriginal(item, video = false) {
  const original = sourceUrl(item.url);
  const home = BD_HOME[item.platform];
  const url = original || (home ? `https://${home}/` : '');
  const label = (video ? '打开原视频' : '打开原始内容') + (!original && home ? '（平台首页）' : '');
  return sourceLink(url, label, 'btn btn-sm', label, 'tab');
}

function bdDuration(url) {
  return new Promise(resolve => {
    const video = document.createElement('video');
    const finish = () => {
      clearTimeout(timer);
      video.onloadedmetadata = video.onerror = null;
      resolve(Number.isFinite(video.duration) && video.duration > 0 ? video.duration : null);
      video.removeAttribute('src');
      video.load();
    };
    const timer = setTimeout(finish, 3000);
    video.onloadedmetadata = video.onerror = finish;
    video.preload = 'metadata';
    video.src = url;
  });
}

ROUTE_LOADERS.breakdown = async () => {
  if (!can('library.view')) return;
  const seq = routeSeq;
  const { tab, id, page } = bdRoute();
  const s = state.breakdown = { hash: location.hash, page };
  delete state.loadError.breakdown;
  renderPage();
  if (tab === 'templates') {
    const templates = await API.get('/templates', {}, { silent: true });
    if (seq === routeSeq) s.templates = templates;
  } else if (!id) {
    s.list = await bdFetchList(tab, s.page);
  } else {
    const path = `/materials/${id}`;
    const [item, result] = await Promise.all([API.get(path), API.get(`${path}/breakdown`)]);
    if (seq !== routeSeq) return;
    if (tab === 'tasks' && result.fields && !result.task) { location.hash = `#/breakdown/results/${id}`; return; }
    const url = mediaUrl(item.videoUrl);
    const duration = result.clips?.duration || (!result.fields && url ? await bdDuration(url) : null);
    Object.assign(s, { item, result, duration });
  }
  if (seq === routeSeq) bdPoll();
};

const bdFetchList = (tab, page) => API.get('/materials', { decomposition: tab === 'tasks' ? 'running' : 'done', page, size: 12 }, { silent: true });

function bdElapsed(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return `${hours ? hours + '小时' : ''}${hours || minutes ? minutes + '分' : ''}${seconds % 60}秒`;
}

function bdTiming(record) {
  const timing = record.timing;
  if (!timing) return record.fields || record.decomposed ? '<p>历史记录 · 未记录拆解用时</p>' : '';
  const { startedAt, completedAt, elapsedSeconds } = timing;
  const stamp = v => `${fmtFull(v)}:${pad2(parseTime(v).getSeconds())}`;
  const start = `<span>开始时间 <b>${stamp(startedAt)}</b></span>`;
  const end = completedAt ? `<span>完成时间 <b>${stamp(completedAt)}</b></span>` : '';
  const live = completedAt ? '' : `data-bd-elapsed="${elapsedSeconds}"`;
  return `<div class="bd-timing">${start}${end}<span>${completedAt ? '拆解总耗时' : '实际已耗时'} <b ${live}>${bdElapsed(elapsedSeconds)}</b></span></div>`;
}

let bdTimer = 0, bdClock = 0;
function bdPoll() {
  clearTimeout(bdTimer);
  clearInterval(bdClock);
  const s = state.breakdown;
  if (!s || currentRoute() !== 'breakdown') return;
  const running = s.list ? s.list.items.some(m => m.task?.status === 'running') : s.result?.task?.status === 'running';
  if (!running) return;
  const hash = s.hash;
  const syncedAt = performance.now();
  bdClock = setInterval(() => {
    if (state.breakdown !== s || location.hash !== hash) return clearInterval(bdClock);
    const delta = Math.floor((performance.now() - syncedAt) / 1000);
    document.querySelectorAll('[data-bd-elapsed]').forEach(el => {
      el.textContent = bdElapsed(Number(el.dataset.bdElapsed) + delta);
    });
  }, 1000);
  bdTimer = setTimeout(async () => {
    if (state.breakdown !== s || location.hash !== hash) return;
    try {
      if (s.list) s.list = await bdFetchList(bdRoute().tab, s.page);
      else s.result = await API.get(`/materials/${encodeURIComponent(s.item.id)}/breakdown`, {}, { silent: true });
    } catch (e) { /* 下次轮询重试 */ }
    if (state.breakdown !== s || location.hash !== hash) return;
    if (s.result?.fields && !s.result.task && bdRoute().tab === 'tasks') { location.hash = `#/breakdown/results/${s.item.id}`; return; }
    renderPage();
    bdPoll();
  }, 3000);
}

function bdTime(seconds) {
  const t = Math.round(seconds * 100) / 100;
  return `${pad2(Math.floor(t / 60))}:${(t % 60).toFixed(2).padStart(5, '0').replace(/\.00$/, '')}`;
}

function bdRange(s, key) {
  const clips = s.result.clips;
  const total = clips.duration;
  const label = key === 'first3' ? '开头 3 秒' : `第 ${Number(key) + 1} 段`;
  const [start, end] = key === 'first3' ? clips.first3 : clips.segments[key];
  const text = `${bdTime(start)}–${bdTime(end)} · 时长 ${bdTime(end - start)}`;
  return { start, end, total, text, label };
}

function bdClip(s, row) {
  const { start, end, total, text, label } = bdRange(s, row);
  const cover = mediaUrl(s.item.coverUrl);
  // @doc REQ-039 R5：只有登记了文件的片段才能播放
  const ready = !!s.result.clips.files?.[row];
  return `<button class="bd-clip" data-act="bd-clip" data-key="${row}" aria-label="${ready ? `播放${label}原视频片段 ${text}` : `${label}片段未截取`}">
    <span class="bd-cover">${cover ? `<img src="${esc(cover)}" alt="" referrerpolicy="no-referrer">` : ''}<span>${ready ? '▶' : '未截取'} ${bdTime(start)} · ${bdTime(end - start)}</span></span>
    <span>${ready ? '原视频片段' : '片段未截取'}<br>${text}</span><span class="bd-track"><i style="left:${100 * start / total}%;width:${100 * (end - start) / total}%"></i></span>
  </button>`;
}

function bdEvidence(result) {
  const clips = result?.clips;
  const analysis = clips?.analysis;
  if (!analysis) return '';
  const meta = analysis['视频元数据'] || {};
  const video = meta['视频'] || {};
  const audio = meta['音频'];
  const loudness = analysis['音量（dB）'] || {};
  const cuts = analysis['场景切点（秒）'] || [];
  const times = analysis['抽帧时间点（秒）'] || [];
  const parts = [
    video['编码'] ? `${esc(video['编码'])} ${esc(video['宽'])}×${esc(video['高'])} ${esc(video['帧率'])}fps` : '',
    audio ? `${esc(audio['编码'])} ${esc(audio['采样率'])}Hz` : '无音轨',
    `切点 ${cuts.length} 个`,
    loudness['平均'] != null ? `音量 ${loudness['平均']} / ${loudness['最大']} dB` : '',
    `抽帧 ${times.length} 帧`,
  ].filter(Boolean);
  const visual = clips.visual === false
    ? `<p role="alert">未做画面分析：${esc(analysis['画面分析'] || '拆解模型不支持图片输入')}</p>` : '';
  return `<section class="card bd-preview"><div class="bd-info"><strong>本地分析证据</strong><p>${parts.join(' · ')}</p>
    <p>${esc(analysis['画面拼图'] || '')}</p>${visual}</div></section>`;
}

function breakdownView() {
  const s = state.breakdown;
  const { tab, id, page: originPage } = bdRoute();
  const head = `<div class="page-head"><div><p class="eyebrow">Breakdown</p><h1>爆款拆解</h1></div>
    <div class="head-actions">${id ? `<a class="btn" href="#/breakdown/${tab}${originPage > 1 ? `/page/${originPage}` : ''}">← 返回列表</a>` : ''}<a class="btn" href="#/library">去素材库选择</a><a class="btn" href="#/viral">去爆款库选择</a></div></div>
    <nav class="bd-tabs" aria-label="爆款拆解">${Object.entries(BD_TABS).map(([key, label]) => `<a href="#/breakdown/${key}" ${tab === key ? 'aria-current="page"' : ''}>${label}</a>`).join('')}</nav>`;
  if (state.loadError.breakdown) return head + errorHtml(state.loadError.breakdown);
  if (s?.hash !== location.hash || !(s.item || s.list || s.templates)) return head + '<div class="card empty" role="status">加载中…</div>';
  if (s.templates) return head + templatesView();
  if (s.list) {
    const { items, total, page, size } = s.list;
    const pending = tab === 'tasks';
    if (!items.length && page > 1) return head + `<div class="card empty"><a class="btn" href="#/breakdown/${tab}">本页已无记录，返回首页</a></div>`;
    if (!items.length) return head + `<div class="card empty"><h4>${pending ? '暂无拆解中的任务' : '暂无拆解结果'}</h4><p>${pending ? '在素材库或爆款库点击「一键爆款拆解」并开始拆解后，任务会显示在这里。' : '拆解完成后，结果会出现在这里，可查看分析并提炼模板。'}</p></div>`;
    const rows = items.map(m => {
      const [color, label] = pending ? ['warn', '拆解中' + bdStage(m.task)] : ['ok', '已拆解'];
      const remove = !pending && can('library.write') ? `<button class="btn btn-sm" data-act="bd-delete" data-id="${esc(m.id)}" data-title="${esc(m.title || '无标题')}">删除</button>` : '';
      return `<div class="bd-row"><div class="bd-info"><strong>${esc(m.title || '无标题')}</strong>
      <p>${esc(platformOf(m.platform).name)} · ${esc(m.author || '未知账号')} · ${m.isVideo || m.videoUrl ? '视频' : '图文'} · ${m.viral ? '爆款库' : '素材库'}</p>${bdTiming(m)}</div>
      <div class="bd-actions"><span class="badge ${color}">${label}</span><a class="btn btn-sm" href="#/breakdown/${tab}/${encodeURIComponent(m.id)}${page > 1 ? `/${page}` : ''}">${pending ? '查看进度' : '查看结果'}</a>${remove}</div></div>`;
    }).join('');
    const link = (n, label) => `<a class="btn btn-sm" href="#/breakdown/${tab}/page/${n}">${label}</a>`;
    return head + `<section class="card bd-list">${rows}<div class="bd-row"><span>共 ${fmt(total)} 条</span><div class="bd-actions">${page > 1 ? link(page-1,'上一页') : ''}${page * size < total ? link(page+1,'下一页') : ''}</div></div></section>`;
  }
  const { item, result, busy } = s;
  const task = result.task;
  const video = item.isVideo || mediaUrl(item.videoUrl);
  const remove = result.fields && task?.status !== 'running' && can('library.write')
    ? `<button class="btn btn-sm" data-act="bd-delete" data-id="${esc(item.id)}" data-title="${esc(item.title || '无标题')}">删除拆解结果</button>` : '';
  const source = `<section class="card bd-source"><div class="bd-info"><p class="eyebrow">${esc(platformOf(item.platform).name)} · ${esc(item.author || '未知账号')}</p>
    <strong>${esc(item.title || '无标题')}</strong><p>${item.viral || s.route === 'viral' ? '爆款库外部导入，已关联素材' : '素材库关联素材'} #${esc(item.id)}</p>${bdTiming(result)}</div>
    <div class="bd-actions">${bdOriginal(item)}<button class="btn btn-sm" data-act="trace-material" data-title="${esc(item.title)}">在台账指标中查看</button>${remove}</div></section>`;
  const manual = video && (!result.fields || s.upgrade) && task?.status !== 'running' ? `<div class="card bd-source"><label for="bd-duration">视频时长（秒） · 用于定位前 3 秒及每 5 秒片段，留空则不分段。</label>
    <input class="input" style="width:130px" id="bd-duration" type="number" min="0.01" step="any" placeholder="视频秒数" value="${s.duration || ''}" ${busy ? 'disabled' : ''}></div>` : '';
  const preview = item.content || item.coverUrl || item.images?.length || video ? `<details class="card bd-preview"><summary>查看原始素材</summary>${item.content ? `<p>${esc(item.content)}</p>` : ''}${detailMedia(item)}</details>` : '';
  const top = head + source + preview + manual + bdEvidence(result);
  const fields = result.fields;
  const disabled = busy || !can('library.write') ? 'disabled' : '';
  const focus = video ? '视频 · 时间维度' : '图文 · 空间维度';
  if (task?.status === 'running') return top + `<section class="card empty" role="status"><h4>拆解中…</h4><p>当前阶段${bdStage(task) || '：排队中'}。</p><p>模型正在分析，完成后会自动进入拆解结果，也可返回列表稍后查看。</p></section>`;
  if (!fields || s.upgrade) return top + `<section class="card bd-source"><div class="bd-info"><h3>通用六层 + ${focus}</h3>
    ${task?.status === 'failed' ? `<p role="alert">上次拆解失败：${esc(task.error || '未知原因')}，可重新提交。</p>` : ''}
    ${s.upgrade ? '<p>重新拆解成功后将替换旧结果，已保存的模板不会改变。</p>' : ''}
    <p>${BD_COMMON.map(r => r[1]).join(' / ')}</p><p>${(video ? BD_VIDEO : BD_ARTICLE).map(r => r[1]).join(' / ')}</p>
    <textarea id="bd-evidence" class="input bd-input" maxlength="20000" aria-label="补充材料" placeholder="${video ? '可补充带时间戳的逐字稿、镜头、字幕和声音说明，例如 00:00–00:03 …' : '可按顺序补充首图、各页图文、排版及评论区信息'}" ${disabled}>${esc(s.evidence || '')}</textarea>
    <p>${can('library.write') ? '仅分析文字、已有数据及补充材料，不直接读取音视频或图片。开始拆解会调用模型，可能产生费用。' : '需要素材库写入权限才能开始拆解。'}</p></div>
    <button class="btn btn-primary" data-act="bd-start" ${disabled}>${icon('spark')} ${busy ? '提交中…' : task ? '重新拆解' : '开始拆解'}</button></section>`;
  const info = ([key, label]) => `<div class="bd-info"><strong>${label}</strong><p>${esc(fields[key] || '暂无依据')}</p></div>`;
  const save = `<button class="btn btn-primary" data-act="bd-save" ${result.tplId != null ? 'disabled' : disabled}>${result.tplId != null ? '已加入模板库' : busy ? '加入中…' : '加入模板库'}</button>`;
  if (!fields.topic) return top + `<section class="card"><div class="bd-source"><h3>历史拆解 · 旧版</h3><div class="bd-actions"><button class="btn" data-act="bd-upgrade" ${disabled}>按六层重新拆解</button>${save}</div></div><div class="bd-pack">${Object.values(fields).map(v => `<div class="bd-info">${esc(v)}</div>`).join('')}</div></section>`;
  const rows = (video ? BD_VIDEO : BD_ARTICLE).map(row => {
    const clip = video && row[0] === 'first3' && result.clips?.first3 ? bdClip(s, 'first3') : '';
    const segments = video && row[0] === 'density' && result.clips?.segments ? `<div class="bd-segments">${result.clips.segments.map((_, i) => `<div class="bd-row"><div class="bd-info"><strong>第 ${i+1} 段</strong><p>${esc(fields.segments?.[i] || '暂无分段依据')}</p></div>${bdClip(s, i)}</div>`).join('')}</div>` : '';
    return `<div class="bd-row">${info(row)}${clip}</div>${segments}`;
  }).join('');
  return top + `<section class="card bd-preview"><div class="bd-source"><h3>通用六层</h3>${save}</div><div class="bd-pack">${BD_COMMON.map(info).join('')}</div></section>
    <section class="card"><div class="bd-source"><h3>${focus}</h3></div>${rows}</section>`;
}

async function bdSubmit(save) {
  const s = state.breakdown;
  if (currentRoute() !== 'breakdown' || !can('library.write') || !s?.result || s.busy || s.loading || s.error) return;
  if (save ? !s.result.fields || s.result.tplId != null : s.result.task?.status === 'running' || s.result.fields && !s.upgrade) return;
  const path = `/materials/${encodeURIComponent(s.item.id)}`;
  s.busy = true;
  renderPage();
  try {
    if (save) {
      const tpl = await API.post(`${path}/template`, {});
      s.result.tplId = tpl.id;
    } else {
      s.result = await API.post(`${path}/breakdown`, { duration: s.duration || null, evidence: s.evidence, upgrade: !!s.upgrade });
      s.upgrade = false;
      if (state.breakdown === s && s.hash === location.hash) location.hash = s.result.task?.status === 'running' ? '#/breakdown/tasks' : `#/breakdown/results/${s.item.id}`;
    }
    if (state.breakdown === s && currentRoute() === 'breakdown') toast(save ? '已加入模板库，当前为草稿' : '已开始拆解，完成后将进入拆解结果');
  } catch (e) { /* API 已提示请求错误 */ }
  finally {
    s.busy = false;
    if (state.breakdown === s && currentRoute() === 'breakdown') renderPage();
  }
}

H['bd-upgrade'] = () => {
  state.breakdown.upgrade = true;
  renderPage();
};
H['bd-start'] = () => {
  const input = $('#bd-duration');
  if (input && !input.reportValidity()) return;
  state.breakdown.duration = input?.valueAsNumber || null;
  state.breakdown.evidence = $('#bd-evidence').value.trim();
  return bdSubmit(false);
};
H['bd-save'] = () => bdSubmit(true);
H['bd-delete'] = el => {
  if (currentRoute() !== 'breakdown' || !can('library.write')) return;
  openModal(modalShell('删除拆解结果', `确认删除「${esc(el.dataset.title)}」的拆解结果？`,
    '<p class="sub">仅删除拆解结果与用时记录，原素材、已加入模板库的模板和一句话总结保留；删除后素材回到待拆解，可重新拆解。此操作不可恢复。</p>',
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="bd-delete-confirm" data-id="${esc(el.dataset.id)}">删除拆解结果</button>`));
};
H['bd-delete-confirm'] = async el => {
  const s = state.breakdown;
  if (currentRoute() !== 'breakdown' || !can('library.write') || !s) return;
  el.disabled = true;
  try { await API.del(`/materials/${encodeURIComponent(el.dataset.id)}/breakdown`); } catch (e) { el.disabled = false; return; }
  closeModal();
  if (state.breakdown !== s) return;
  if (s.list) {
    const i = s.list.items.findIndex(item => String(item.id) === el.dataset.id);
    if (i >= 0) { s.list.items.splice(i, 1); s.list.total -= 1; }
    renderPage();
  } else {
    const { tab, page } = bdRoute();
    location.hash = `#/breakdown/${tab}${page > 1 ? `/page/${page}` : ''}`;
  }
  toast('拆解结果已删除，素材已回到待拆解');
};
H['bd-clip'] = async el => {
  const s = state.breakdown;
  const row = el.dataset.key;
  if (currentRoute() !== 'breakdown' || !s?.result?.clips) return;
  const { label, text } = bdRange(s, row);
  // @doc REQ-039 R4：带登录令牌取已截好的片段文件再播放；没有文件就只说明原因，不再模拟
  const file = s.result.clips.files?.[row];
  const body = file
    ? `<video class="bd-player" id="bd-video" playsinline preload="auto" poster="${esc(mediaUrl(s.item.coverUrl))}" aria-label="${label}片段"></video>
    <p id="bd-position" class="mono" role="status">片段加载中…</p>`
    : `<p class="sub" role="alert">该片段没有可播放的文件${s.result.clips.clipNote ? `（${esc(s.result.clips.clipNote)}）` : ''}，重新拆解后会重新截取。</p>`;
  openModal(modalShell(`原视频片段 · ${label}`, text, body,
    `${bdOriginal(s.item, true)}${file ? '<button id="bd-toggle" class="btn btn-primary" disabled>加载中</button>' : ''}`, true));
  if (!file) return;
  const video = $('#bd-video');
  const button = $('#bd-toggle');
  const position = $('#bd-position');
  const paint = () => {
    position.textContent = `${bdTime(video.currentTime)} / ${bdTime(video.duration || 0)}`;
  };
  const pause = () => {
    video.pause();
    button.textContent = video.ended ? '重播' : '播放';
  };
  const play = () => {
    if (video.ended) video.currentTime = 0;
    button.textContent = '暂停';
    video.play().catch(() => pause());
  };
  let url;
  try {
    const res = await fetch(`${API_BASE}/materials/${encodeURIComponent(s.item.id)}/breakdown/clips/${encodeURIComponent(row)}`,
      { headers: { Authorization: `Bearer ${API.token()}` } });
    if (!res.ok) throw new Error(String(res.status));
    url = URL.createObjectURL(await res.blob());
  } catch (e) {
    if (video.isConnected) {
      position.textContent = '片段加载失败，请关闭后重试';
      button.remove();
    }
    return;
  }
  if (!video.isConnected) {
    URL.revokeObjectURL(url);
    return;
  }
  const release = setInterval(() => {
    if (!video.isConnected) {
      URL.revokeObjectURL(url);
      clearInterval(release);
    }
  }, 1000);
  video.onloadedmetadata = () => {
    button.disabled = false;
    paint();
    play();
  };
  video.ontimeupdate = paint;
  video.onended = pause;
  video.onerror = () => {
    position.textContent = '片段文件无法播放';
    button.disabled = true;
  };
  button.onclick = () => (video.paused ? play() : pause());
  video.src = url;
};

function templatesView() {
  const templates = state.breakdown.templates;
  if (!templates.length) return '<div class="card empty"><h4>暂无模板</h4><p>在拆解结果中点击「加入模板库」创建草稿。</p></div>';
  const status = { draft: '草稿', enabled: '已启用', disabled: '已停用' };
  const rows = templates.map(t => {
    const enabled = t.status === 'enabled';
    const tags = Array.isArray(t.tags) ? t.tags.join(' · ') : t.tags;
    const action = (name, text, disabled = false) => `<button class="btn btn-sm" data-act="tpl-action" data-id="${esc(t.id)}" data-action="${name}" ${t.busy || disabled ? 'disabled' : ''}>${text}</button>`;
    return `<article class="card tpl-card"><header><h3>${esc(t.name)}</h3><span class="badge ${enabled ? 'ok' : 'idle'}">${status[t.status]}</span></header>
      <div class="bd-info"><strong>可复用结构</strong><p>${esc(t.formula)}</p></div>
      <p>适用场景：${esc(tags || '暂无标签')}</p><p>已复用 ${fmt(t.uses)} 次</p>
      <div class="bd-actions">${action('trace', `溯源 #${esc(t.materialId)}`)}${can('library.write') ?
        (enabled ? action('disable', '停用') : action('enable', '启用')) + action('use', '用于新内容', !enabled) + action('delete', '删除') : ''}</div></article>`;
  }).join('');
  return `<div class="tpl-grid">${rows}</div>`;
}

H['tpl-delete-confirm'] = async el => {
  const list = state.breakdown?.templates;
  const t = list?.find(item => String(item.id) === el.dataset.id);
  if (!t || !can('library.write') || currentRoute() !== 'breakdown') return;
  el.disabled = true;
  try { await API.del(`/templates/${encodeURIComponent(t.id)}`); } catch (e) { el.disabled = false; return; }
  closeModal();
  const i = list.indexOf(t);
  if (i >= 0) list.splice(i, 1);
  if (currentRoute() === 'breakdown') renderPage();
  toast('模板已删除');
};

H['tpl-action'] = async el => {
  const { id, action } = el.dataset;
  const t = state.breakdown?.templates?.find(item => String(item.id) === id);
  if (currentRoute() !== 'breakdown' || !can('library.view') || !t || t.busy) return;
  if (action !== 'trace' && (!can('library.write') || !['enable', 'disable', 'use', 'delete'].includes(action))) return;
  if (action === 'use' && t.status !== 'enabled') return;
  if (action === 'delete') {
    openModal(modalShell('删除模板', `确认删除「${esc(t.name)}」？`,
      '<p class="sub">仅删除模板，拆解结果和原素材保留，之后可重新加入模板库。</p>',
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="tpl-delete-confirm" data-id="${esc(t.id)}">删除模板</button>`));
    return;
  }
  const seq = routeSeq;
  const active = () => routeSeq === seq && currentRoute() === 'breakdown' && state.breakdown?.templates?.includes(t);
  t.busy = true;
  renderPage();
  try {
    if (action === 'trace') {
      location.hash = `#/breakdown/results/${encodeURIComponent(t.materialId)}`;
    } else {
      const updated = await API.patch(`/templates/${encodeURIComponent(id)}`, { action });
      if (!active()) return;
      Object.assign(t, updated);
      if (action === 'use') toast('已记录复用。模板将作为模块 2「素材与文案」的生成结构约束，当前仅演示，未传入或生成内容。');
    }
  } catch (e) { /* API 已提示请求错误 */ }
  finally {
    t.busy = false;
    if (active()) renderPage();
  }
};
