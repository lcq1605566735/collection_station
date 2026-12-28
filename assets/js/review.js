/* =========================================================
   GLINT · 条件预设 / 采集审核
   ========================================================= */

/* ---------------- 条件预设 ---------------- */
const PRESET_SCOPES = { article: '文章', comment: '评论' };
const PRESET_ICONS = ['filter', 'spark', 'radar', 'layers', 'tag', 'star', 'search', 'bot'];
const PRESET_COLORS = ['#3b82f6', '#ff2442', '#2e9e63', '#d99a1e', '#6b5bd6', '#2a7f95', '#d92d20', '#5b616b'];
const PRESET_DEFAULT_COLOR = '#3b82f6';
const PRESET_INT_LABELS = { likes: '点赞下限', views: '播放下限', upvotes: '赞同下限' };
const PRESET_LIMIT_DEFAULT = 20;
const PRESET_LIMIT_MAX = 200;

/* @doc REQ-025 R1/R7：每次采集条数，历史预设没有该键时按缺省显示 */
function presetLimitOf(f) {
  const raw = f ? f.limit : null;
  return Number.isInteger(raw) && raw >= 1 && raw <= PRESET_LIMIT_MAX ? raw : PRESET_LIMIT_DEFAULT;
}

let presetDraft = null;

async function loadPresets() {
  const data = await API.get('/presets');
  state.presets.items = (data && data.items) || [];
  state.presets.loaded = true;
}
ROUTE_LOADERS.presets = loadPresets;

function presetById(id) {
  return state.presets.items.find((p) => String(p.id) === String(id));
}

function presetChannelChips(channels) {
  return (channels || []).map((id) => {
    const p = platformOf(id);
    return `<span class="pc-channel" style="background:${p.tint};color:${p.color}">${esc(p.name)}</span>`;
  }).join('');
}

/* @doc REQ-032 R10：预设卡片与执行弹窗展示规则条数与名称 */
function presetRulesText(f) {
  const rules = matchRulesPayload(f && f.rules);
  if (!rules.length) return '未配置（不过滤）';
  return `${rules.length} 条：${rules.map((rule) => rule.name || '未命名').join('、')}`;
}

function presetCondText(f) {
  const parts = [];
  if (f.keyword) parts.push(`关键词 ${f.keyword}`);
  if (f.publish) parts.push(`时间 ${f.publish}`);
  if (f.likes != null) parts.push(`赞 ≥ ${fmt(f.likes)}`);
  if (f.views != null) parts.push(`播放 ≥ ${fmt(f.views)}`);
  if (f.upvotes != null) parts.push(`赞同 ≥ ${fmt(f.upvotes)}`);
  if (f.zone) parts.push(`分区 ${f.zone}`);
  return parts.join(' · ');
}

/* @doc REQ-013 R26：预设卡片列表、新建/修改弹窗、删除确认、执行后跳采集批次 */
function presetCardHtml(p, canRun) {
  const f = p.filter || {};
  const actions = canRun ? `<div class="pc-actions">
      <button class="icon-btn" data-act="preset-edit" data-id="${p.id}" aria-label="编辑预设" title="编辑">${icon('edit')}</button>
      <button class="icon-btn" data-act="preset-del" data-id="${p.id}" aria-label="删除预设" title="删除">${icon('trash')}</button>
    </div>` : '';
  return `<article class="preset-card" style="--pc:${esc(p.color || PRESET_DEFAULT_COLOR)}"${canRun ? ` data-act="preset-run-open" data-id="${p.id}" role="button" tabindex="0" aria-label="执行预设 ${esc(p.name)}"` : ''}>
    ${actions}
    <span class="pc-icon" style="background:${esc(p.color || PRESET_DEFAULT_COLOR)}">${icon(p.icon || 'filter')}</span>
    <div class="pc-t" title="${esc(p.name || '')}">${esc(p.name)}</div>
    <p class="pc-s" title="${esc(p.desc || '未填写说明')}">${esc(p.desc || '未填写说明')}</p>
    <p class="pc-s" title="${esc(presetCondText(f) || '未设置筛选条件')}">${esc(presetCondText(f) || '未设置筛选条件')}</p>
    <div class="pc-channels">${presetChannelChips(p.channels)}<span class="pc-channel" style="background:var(--surface-2);color:var(--muted)">${esc(PRESET_SCOPES[p.scope] || '文章')}</span><span class="pc-channel" style="background:var(--surface-2);color:var(--muted)">每次采集 ${fmt(presetLimitOf(f))} 条</span>${matchRulesPayload(f.rules).length ? `<span class="pc-channel" style="background:var(--surface-2);color:var(--muted)">匹配规则 ${fmt(matchRulesPayload(f.rules).length)} 条</span>` : ''}</div>
    <div class="pc-foot"><span>${esc(p.author || '—')}</span><span>已执行 ${fmt(p.runs)} 次</span><span class="pc-meta">${fmtDay(p.createdAt)}</span></div>
  </article>`;
}

function presetsView() {
  const ps = state.presets;
  const canRun = can('collect.run');
  const head = `<div class="page-head">
    <div><p class="eyebrow">Presets</p><h1>条件预设</h1>
    <p class="sub">把常用渠道组合与筛选条件存成预设；执行时按渠道逐个建批次并立即开始采集。</p></div>
    <div class="head-actions">${canRun ? `<button class="btn btn-primary" data-act="preset-new">${icon('plus')} 新建预设</button>` : ''}</div>
  </div>`;
  if (state.loadError.presets) return head + errorHtml(state.loadError.presets);
  if (!ps.loaded) return head + loadingHtml();
  const cards = ps.items.map((p) => presetCardHtml(p, canRun)).join('');
  const add = canRun ? `<button type="button" class="preset-card add" data-act="preset-new">${icon('plus')}<span class="pc-t">新建预设</span><span class="pc-s">渠道组合 + 关键词 + 阈值 + 条数</span></button>` : '';
  const body = ps.items.length || canRun
    ? `<div class="preset-grid">${cards}${add}</div>`
    : `<div class="empty">${icon('spark')}<h4>还没有条件预设</h4><p>新建一个预设，把常用渠道与筛选条件存下来。</p></div>`;
  return head + body;
}

function presetModal(preset) {
  const p = preset || { name: '', desc: '', scope: 'article', channels: [], icon: 'filter', color: PRESET_DEFAULT_COLOR, filter: {} };
  const f = p.filter || {};
  matchRulesSet('preset', f.rules || []);
  presetDraft = { channels: (p.channels || []).slice(), icon: p.icon || 'filter', color: p.color || PRESET_DEFAULT_COLOR };
  const channelPicks = state.meta.platforms.map((pl) => `<button type="button" class="tag-pick${presetDraft.channels.includes(pl.id) ? ' on' : ''}" data-act="preset-pick-channel" data-v="${esc(pl.id)}">${esc(pl.name)}${pl.status === 'reserved' ? '（待接入）' : ''}</button>`).join('');
  const iconPicks = PRESET_ICONS.map((name) => `<button type="button" class="tag-pick${presetDraft.icon === name ? ' on' : ''}" data-act="preset-pick-icon" data-v="${name}" aria-label="图标 ${name}"><span style="display:inline-flex;width:14px;height:14px">${icon(name)}</span></button>`).join('');
  const colorPicks = PRESET_COLORS.map((c) => `<button type="button" class="tag-pick${presetDraft.color === c ? ' on' : ''}" data-act="preset-pick-color" data-v="${c}" style="background:${c};border-color:${c};width:26px;padding:0" aria-label="颜色 ${c}"></button>`).join('');
  const intVal = (k) => (f[k] == null ? '' : f[k]);
  const body = `<div class="form-grid">
    <div class="field"><label for="pm-name">预设名称 <span class="req">*</span></label><input class="input" id="pm-name" maxlength="64" value="${esc(p.name || '')}" placeholder="例如：医美赛道速扫"></div>
    <div class="field"><label for="pm-scope">采集范围</label><select class="select" id="pm-scope"><option value="article"${p.scope === 'comment' ? '' : ' selected'}>文章</option><option value="comment"${p.scope === 'comment' ? ' selected' : ''}>评论</option></select></div>
    <div class="field full"><label for="pm-desc">说明</label><input class="input" id="pm-desc" value="${esc(p.desc || '')}" placeholder="这个预设在什么场景下用"></div>
    <div class="field full"><label>渠道（可多选） <span class="req">*</span></label><div class="tag-picker" id="pm-channels">${channelPicks}</div><span class="hint">执行时按渠道逐个建批次；没有关键词列表查询接口的渠道会跳过并写明原因</span></div>
    <div class="field full"><label for="pm-keyword">关键词</label><input class="input" id="pm-keyword" value="${esc(f.keyword || '')}" placeholder="多个关键词用 || 分隔，执行时逐个轮询"><span class="hint">执行预设必须有关键词</span></div>
    <div class="field full">${matchRulesHtml('preset')}</div>
    <div class="field"><label for="pm-limit">每次采集条数 <span class="req">*</span></label><input class="input" type="number" min="1" max="200" step="1" id="pm-limit" value="${presetLimitOf(f)}"><span class="hint">1–200，每个渠道一个批次；执行预设时默认带出，可临时修改</span></div>
    <div class="field"><label for="pm-publish">发布时间</label><input class="input" id="pm-publish" value="${esc(f.publish || '')}" placeholder="例如：近 7 天"></div>
    <div class="field"><label for="pm-zone">分区 / 垂类</label><input class="input" id="pm-zone" value="${esc(f.zone || '')}" placeholder="渠道支持的分区名"></div>
    <div class="field"><label for="pm-likes">点赞下限</label><input class="input" type="number" min="0" step="1" id="pm-likes" value="${intVal('likes')}"></div>
    <div class="field"><label for="pm-views">播放下限</label><input class="input" type="number" min="0" step="1" id="pm-views" value="${intVal('views')}"></div>
    <div class="field"><label for="pm-upvotes">赞同下限</label><input class="input" type="number" min="0" step="1" id="pm-upvotes" value="${intVal('upvotes')}"></div>
    <div class="field"><label for="pm-notes">筛选备注</label><input class="input" id="pm-notes" value="${esc(f.notes || '')}" placeholder="只给人看的说明"></div>
    <div class="field"><label>图标</label><div class="tag-picker" id="pm-icons">${iconPicks}</div></div>
    <div class="field"><label>颜色</label><div class="tag-picker" id="pm-colors">${colorPicks}</div></div>
  </div>`;
  openModal(modalShell(preset ? '编辑预设' : '新建预设', '渠道组合与筛选条件，执行时按渠道逐个建批次', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="preset-save" data-id="${preset ? preset.id : ''}">${preset ? '保存修改' : '创建预设'}</button>`, true));
}

function presetRunModal(preset) {
  const f = preset.filter || {};
  const body = `<div class="form-grid">
    <div class="field full"><label>渠道（${preset.channels.length} 个）</label><div style="display:flex;flex-wrap:wrap;gap:6px">${presetChannelChips(preset.channels)}</div></div>
    <div class="field"><label for="pr-limit">每次采集条数（每个渠道）</label><input class="input" type="number" min="1" max="200" step="1" id="pr-limit" value="${presetLimitOf(f)}"><span class="hint">1–200，来自预设，可临时修改</span></div>
    <div class="field"><label>关键词</label><input class="input" value="${esc(f.keyword || '未配置')}" disabled></div>
    <div class="field full"><label>匹配规则</label><input class="input" value="${esc(presetRulesText(f))}" disabled></div>
  </div>
  <p class="sec-hint">执行后按渠道逐个建批次并立即在后台采集；起不来的渠道会写明原因。</p>`;
  openModal(modalShell(`执行预设「${esc(preset.name)}」`, '每个渠道生成一个批次', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="preset-run" data-id="${preset.id}">${icon('play')} 开始执行</button>`));
}

async function presetSave(el) {
  const id = el.dataset.id;
  const val = (sel) => { const node = $(sel); return node ? node.value.trim() : ''; };
  const name = val('#pm-name');
  if (!name) { toast('请先填写预设名称', 'err'); return; }
  if (!presetDraft || !presetDraft.channels.length) { toast('请至少选择一个渠道', 'err'); return; }
  const rulesError = matchRulesCheck(matchRulesGet('preset'));
  if (rulesError) { toast(rulesError, 'err'); return; }
  const payload = {
    name,
    desc: val('#pm-desc'),
    scope: $('#pm-scope').value,
    channels: presetDraft.channels.slice(),
    icon: presetDraft.icon,
    color: presetDraft.color,
    keyword: val('#pm-keyword'),
    publish: val('#pm-publish'),
    zone: val('#pm-zone'),
    notes: val('#pm-notes'),
    rules: matchRulesPayload(matchRulesGet('preset'))
  };
  const limitRaw = val('#pm-limit');
  const limitNum = Number(limitRaw);
  if (!limitRaw || !Number.isInteger(limitNum) || limitNum < 1 || limitNum > PRESET_LIMIT_MAX) { toast('每次采集条数需为 1–200 的整数', 'err'); return; }
  payload.limit = limitNum;
  for (const key of ['likes', 'views', 'upvotes']) {
    const raw = val(`#pm-${key}`);
    if (raw === '') continue;
    const num = Number(raw);
    if (!Number.isInteger(num) || num < 0) { toast(`${PRESET_INT_LABELS[key]}需为非负整数`, 'err'); return; }
    payload[key] = num;
  }
  try {
    if (id) await API.put(`/presets/${id}`, payload);
    else await API.post('/presets', payload);
  } catch (e) { return; }
  closeModal();
  toast(id ? '预设已保存' : '预设已创建');
  try { await loadPresets(); } catch (e) { state.presets.loaded = false; }
  if (currentRoute() === 'presets') renderPage();
}

async function presetRun(el) {
  const preset = presetById(el.dataset.id);
  if (!preset) return;
  const limit = Number($('#pr-limit').value);
  if (!Number.isInteger(limit) || limit < 1 || limit > PRESET_LIMIT_MAX) { toast('每次采集条数需为 1–200 的整数', 'err'); return; }
  el.disabled = true;
  let data;
  try {
    data = await API.post(`/presets/${preset.id}/run?limit=${limit}`);
  } catch (e) {
    el.disabled = false;
    return;
  }
  closeModal();
  const started = (data && data.batches) || [];
  const skipped = (data && data.skipped) || [];
  state.batches.notice = {
    title: `预设「${preset.name}」已启动 ${started.length} 个批次`,
    lines: skipped.map((s) => `${platformOf(s.channel).name}：${s.reason}`)
  };
  toast(started.length ? `已启动 ${started.length} 个批次` : '没有可启动的渠道', started.length ? 'ok' : 'err');
  if (can('batch.view')) {
    if (currentRoute() === 'batches') loadRoute('batches');
    else location.hash = '#/batches';
  }
}

/* ---------------- 采集审核 ---------------- */
const REV_TABS = [
  ['all', '全部'], ['ai_pass', 'AI 通过'], ['ai_fail', 'AI 不通过'], ['ai_timeout', 'AI 超时']
];
const AI_STATUS = { pending: { label: '待初筛', cls: 'idle' }, pass: { label: 'AI 通过', cls: 'ok' }, fail: { label: 'AI 不通过', cls: 'fail' }, timeout: { label: 'AI 超时', cls: 'warn' } };
const HUMAN_STATUS = { pending: { label: '待审核', cls: 'idle' }, ok: { label: '通过', cls: 'ok' }, drop: { label: '丢弃', cls: 'fail' } };
const FINAL_STATUS = { queued: { label: '待审核', cls: 'idle' }, in_review: { label: '待入库', cls: 'warn' }, dropped: { label: '已丢弃', cls: 'fail' }, library: { label: '已入库', cls: 'ok' } };

let revQueryTimer = null;

const revBadge = (def) => `<span class="badge ${def.cls}">${def.label}</span>`;
const revTags = (tags) => (tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join('');
const revSplitTags = (text) => String(text || '').split(/[,，、\s]+/).map((t) => t.trim()).filter(Boolean);
const revScore = (ai) => (ai && ai.score == null ? null : Math.round(ai.score * 100));

function revCover(it, cls = 'media-thumb') {
  return coverImage(it, cls);
}

function revIngestButton(it) {
  if (!can('library.write')) return '';
  const locked = it.finalStatus === 'library';
  const reason = locked ? '已入库' : state.review.ingesting ? '入库提交中…' : '';
  return `<span class="ingest-action"><button class="btn btn-sm btn-terra" data-act="rev-ingest-open" data-id="${it.id}"${reason ? ` disabled title="${reason}"` : ''}>${icon('layers')} ${locked ? '已入库' : '入素材库'}</button>${reason && !locked ? `<small>${reason}</small>` : ''}</span>`;
}

/* @doc REQ-013 R20：按模型与提示词版本展示初筛效果 */
function revModelDistHtml() {
  const rows = state.review.modelDistribution || [];
  if (!rows.length) return '';
  const cards = rows.map((g) => `<div class="mdist-card">
      <div class="mdist-model">${esc(g.model)}${g.provider ? `<span class="mdist-sub">${esc(g.provider)}</span>` : ''}</div>
      <div class="mdist-stat">共 ${fmt(g.total)} 条 · 通过 ${fmt(g.pass)} · 不通过 ${fmt(g.fail)} · 超时 ${fmt(g.timeout)}</div>
      <div class="mdist-stat">通过率 ${g.passRate == null ? '—' : `${Math.round(g.passRate * 100)}%`}<span class="mdist-sub">提示词 ${esc(g.promptVersion)}</span></div>
    </div>`).join('');
  return `<div class="model-dist-bar"><span class="mdist-label">${icon('bot')} 初筛模型分布（按模型 + 提示词版本）</span><div class="mdist-row">${cards}</div></div>`;
}

function revTipHtml() {
  if (!state.review.loaded) return '';
  const c = state.review.counts || {};
  return `<div class="review-tip"><span class="rt-dot"></span>
    <div>待审批入库 <span class="rt-human">${fmt(c.all)}</span> 条：AI 初筛通过 <span class="rt-ai">${fmt(c.ai_pass)}</span> 条，不通过 <span class="rt-ai">${fmt(c.ai_fail)}</span> 条，超时 <span class="rt-ai">${fmt(c.ai_timeout)}</span> 条；确认入库即记为人工通过，删除后不可恢复。</div>
  </div>`;
}

function revTabsHtml() {
  const r = state.review;
  return `<div class="segmented" role="group" aria-label="审核状态">${REV_TABS.map(([key, label]) => {
    const n = r.counts[key];
    return `<button class="${r.status === key ? 'on' : ''}" data-act="rev-tab" data-v="${key}">${label}${n == null ? '' : ` ${fmt(n)}`}</button>`;
  }).join('')}</div>`;
}

function revBarHtml() {
  const r = state.review;
  const presetOpts = ['<option value="all">全部预设</option>']
    .concat(state.presets.items.map((p) => `<option value="${p.id}"${String(r.presetId) === String(p.id) ? ' selected' : ''}>${esc(p.name)}</option>`)).join('');
  return `<div class="library-bar">
    <div class="search">${icon('search')}<input id="rev-q" data-input="rev-q" placeholder="搜索标题、作者、内容、AI 理由或备注…" value="${esc(r.q)}" aria-label="搜索审核项"></div>
    ${can('collect.view') ? `<select class="select" id="rev-preset" data-change="rev-preset" aria-label="按预设筛选">${presetOpts}</select>` : ''}
    <input class="input" id="rev-batch" data-change="rev-batch" value="${esc(r.batchId)}" placeholder="批次 ID" inputmode="numeric" style="max-width:120px" aria-label="按批次 ID 筛选">
    <button class="btn btn-sm" data-act="rev-refresh">${icon('refresh')} 刷新</button>
  </div>`;
}

function revToolbarHtml() {
  const r = state.review;
  if (!can('library.write')) return '';
  const selected = revSelectedItems();
  const deletable = revDeletable(selected).length;
  const eligible = revIngestable(selected).length;
  const busy = r.ingesting || r.deleting;
  const reason = r.ingesting ? '入库提交中…' : r.deleting ? '删除提交中…' : !r.selected.length ? '请先选择审核项'
    : [!eligible ? '无可入库项：已入库项不可重复提交' : `其中 ${eligible} 条可入库，确认入库即记为人工通过`, !deletable ? '无可删除项：已入库项不能删除' : ''].filter(Boolean).join('；');
  return `<div class="review-tip review-toolbar"><span class="rt-dot"></span>
    <div>已选 <b>${r.selected.length}</b> 条<span class="ingest-hint">${reason}</span></div>
    <div style="margin-left:auto;display:flex;gap:8px;flex-wrap:wrap">
      <button class="btn btn-sm" data-act="rev-delete-open"${!deletable || busy ? ` disabled title="${reason}"` : ''}>${icon('trash')} 批量删除</button>
      <button class="btn btn-sm" data-act="rev-ingest-open"${!eligible || busy ? ` disabled title="${reason}"` : ''}>${icon('layers')} 入素材库</button>
      <button class="btn btn-sm btn-ghost" data-act="rev-clear-sel">取消选择</button>
    </div>
  </div>`;
}

function revMetaHtml() {
  const r = state.review;
  const active = r.status !== 'all' || r.presetId !== 'all' || r.batchId || r.q;
  return `<span>当前显示 <span class="rm-count">${r.loaded ? fmt(r.total) : '—'}</span> 条匹配结果</span>
    ${active ? `<button class="btn btn-ghost btn-sm" data-act="rev-clear-filters">${icon('x')} 清除筛选</button>` : ''}`;
}

function revRowHtml(it) {
  const r = state.review;
  const p = platformOf(it.platform);
  const ai = it.ai || {};
  const st = it.stats || {};
  const locked = it.finalStatus === 'library';
  const canWrite = can('library.write') && !locked;
  const score = revScore(ai);
  const aiDef = AI_STATUS[ai.status] || AI_STATUS.pending;
  return `<tr class="rev-row" data-act="rev-open" data-id="${it.id}">
    <td><label class="chk-label"><input type="checkbox" data-change="rev-check" data-id="${it.id}" ${r.selected.includes(it.id) ? 'checked' : ''} aria-label="选择审核项 ${esc(it.title)}"></label></td>
    <td><span class="badge no-dot" style="background:${p.tint};color:${p.color};border-color:transparent">${esc(p.name)}</span><div class="t-meta" style="margin-top:4px;white-space:nowrap">${typeLabel(it.type)} · 批次 #${esc(it.batchId)}</div></td>
    <td>
      <div class="t-main">${revCover(it)}
        <div style="min-width:0">
          <div class="t-title">${sourceLink(it, esc(it.title), '', `打开原文：${it.title}`)}</div>
          <div class="t-meta">${esc(it.author || '未标注作者')} · ${fmtDay(it.publishAt)} 发布</div>
          ${engagementHtml(st)}
          ${it.content ? `<div class="rev-content">${esc(it.content)}</div>` : ''}
        </div>
      </div>
    </td>
    <td style="padding-right:24px">
      ${revBadge(aiDef)}
      ${score == null ? '' : `<div class="ai-score"><span>匹配</span><span class="ai-score-bar"><b style="width:${score}%;background:${score >= 60 ? 'var(--forest)' : 'var(--terra)'}"></b></span><span>${score}</span></div>`}
      ${ai.reason ? `<div class="ai-reason">${esc(ai.reason)}</div>` : ''}
      ${(ai.suggestedTags || []).length ? `<div class="hum-tags" style="margin-top:6px">${revTags(ai.suggestedTags)}</div>` : ''}
      <div class="ai-model">${esc([ai.model || '未记录模型', ai.promptVersion ? `提示词 ${ai.promptVersion}` : ''].filter(Boolean).join(' · '))}</div>
    </td>
    <td>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        <button class="btn btn-sm" data-act="rev-open" data-id="${it.id}">详情</button>
        ${canWrite ? `<button class="btn btn-sm btn-ghost" data-act="rev-delete-open" data-id="${it.id}">${icon('trash')} 删除</button>` : ''}
        ${revIngestButton(it)}
      </div>
    </td>
  </tr>`;
}

function revPagerHtml() {
  const r = state.review;
  const pages = Math.max(1, Math.ceil(r.total / r.size));
  const nums = [];
  for (let i = Math.max(1, r.page - 2); i <= Math.min(pages, r.page + 2); i += 1) nums.push(i);
  return `<div class="pager">
    <span class="pg-info">第 ${r.page} / ${pages} 页 · 每页 ${r.size} 条</span>
    <span class="pg-sep"></span>
    <button class="pg" data-act="rev-page" data-v="prev" aria-label="上一页" ${r.page <= 1 ? 'disabled' : ''}>${icon('left')}</button>
    ${nums.map((n) => `<button class="pg ${n === r.page ? 'on' : ''}" data-act="rev-page" data-v="${n}">${n}</button>`).join('')}
    <button class="pg" data-act="rev-page" data-v="next" aria-label="下一页" ${r.page >= pages ? 'disabled' : ''}>${icon('right')}</button>
  </div>`;
}

function revResultsHtml() {
  if (state.loadError.review) return errorHtml(state.loadError.review);
  const r = state.review;
  if (!r.loaded) return loadingHtml();
  if (!r.items.length) return `<div class="empty">${icon('edit')}<h4>没有匹配的审核项</h4><p>换个状态或筛选条件再看看。</p></div>`;
  const allChecked = r.items.every((it) => r.selected.includes(it.id));
  return `<div class="rev-table"><table class="tbl">
      <thead><tr>
        <th style="width:34px"><label class="chk-label"><input type="checkbox" data-change="rev-check-all" ${allChecked ? 'checked' : ''} aria-label="全选本页"></label></th>
        <th style="width:140px">渠道</th><th style="width:520px">内容</th><th style="padding-right:24px;width:700px">AI 初筛</th><th style="width:170px">操作</th>
      </tr></thead>
      <tbody>${r.items.map(revRowHtml).join('')}</tbody>
    </table></div>
    ${revPagerHtml()}
    ${revModelDistHtml()}`;
}

function reviewView() {
  const head = `<div class="page-head">
    <div><p class="eyebrow">Review</p><h1>采集审核</h1>
    <p class="sub">采集落库后先过 AI 初筛，再由人工复筛；这里只显示待审批入库的素材，确认入库即记为人工通过，删除后不可恢复。</p></div>
  </div>`;
  return `${head}
  <div id="rev-notice">${revNoticeHtml()}</div>
  <div id="rev-tip">${revTipHtml()}</div>
  <div id="rev-bar">${revBarHtml()}</div>
  <div id="rev-toolbar">${revToolbarHtml()}</div>
  <div id="rev-tabs">${revTabsHtml()}</div>
  <div class="results-meta" id="rev-meta">${revMetaHtml()}</div>
  <div id="rev-results">${revResultsHtml()}</div>`;
}

async function fetchReviewItems() {
  const r = state.review;
  const params = { status: r.status, presetId: r.presetId, page: r.page, size: r.size };
  if (r.batchId) params.batchId = Number(r.batchId);
  if (r.q) params.q = r.q;
  const data = await API.get('/review/items', params);
  r.items = (data && data.items) || [];
  r.total = (data && data.total) || 0;
  r.page = (data && data.page) || r.page;
  r.size = (data && data.size) || r.size;
  r.counts = (data && data.counts) || {};
  r.modelDistribution = (data && data.modelDistribution) || [];
  r.loaded = true;
  const alive = new Set(r.items.map((it) => it.id));
  r.selected = r.selected.filter((id) => alive.has(id));
}

async function loadReview() {
  const jobs = [fetchReviewItems()];
  if (can('collect.view') && !state.presets.loaded) {
    jobs.push(API.get('/presets', undefined, { silent: true })
      .then((data) => { state.presets.items = (data && data.items) || []; state.presets.loaded = true; })
      .catch(() => {}));
  }
  await Promise.all(jobs);
}
ROUTE_LOADERS.review = loadReview;

/* 整页重绘：切页、切筛选、增删改后都走这里 */
async function revReload() {
  try {
    await fetchReviewItems();
    delete state.loadError.review;
  } catch (e) {
    state.loadError.review = (e && e.message) || '接口请求失败';
  }
  if (currentRoute() === 'review') renderPage();
}

/* 只换结果区：搜索框输入时保持焦点 */
async function revPatch() {
  try {
    await fetchReviewItems();
    delete state.loadError.review;
  } catch (e) {
    state.loadError.review = (e && e.message) || '接口请求失败';
  }
  if (currentRoute() !== 'review') return;
  const parts = { 'rev-notice': revNoticeHtml, 'rev-tip': revTipHtml, 'rev-toolbar': revToolbarHtml, 'rev-tabs': revTabsHtml, 'rev-meta': revMetaHtml, 'rev-results': revResultsHtml };
  Object.keys(parts).forEach((id) => { const node = document.getElementById(id); if (node) node.innerHTML = parts[id](); });
}

function revReplace(item) {
  const r = state.review;
  const i = r.items.findIndex((x) => x.id === item.id);
  if (i >= 0) r.items[i] = item;
  if (r.detail && r.detail.id === item.id) r.detail = item;
}

function revSelectedItems() {
  const r = state.review;
  return r.items.filter((it) => r.selected.includes(it.id));
}

/* @doc REQ-023 R1：未入库的审核项都能直接入库 */
function revIngestable(items) {
  return items.filter((it) => it.finalStatus !== 'library');
}

/* @doc REQ-024 R5：已入库的审核项不能删除 */
function revDeletable(items) {
  return items.filter((it) => it.finalStatus !== 'library');
}

/* @doc REQ-024 R10：抽屉只保留标签与备注（入库时沿用），删除走确认框；已入库的不能再改 */
function revDrawerHtml(it) {
  const p = platformOf(it.platform);
  const ai = it.ai || {};
  const hu = it.human || {};
  const st = it.stats || {};
  const locked = it.finalStatus === 'library';
  const canWrite = can('library.write') && !locked;
  const score = revScore(ai);
  const aiDef = AI_STATUS[ai.status] || AI_STATUS.pending;
  const huDef = HUMAN_STATUS[hu.status] || HUMAN_STATUS.pending;
  const finDef = FINAL_STATUS[it.finalStatus] || FINAL_STATUS.queued;
  const aiBlock = `<div class="rev-block">
      <div class="rb-head"><h4>${icon('bot')} AI 初筛</h4>${revBadge(aiDef)}</div>
      ${score == null ? '' : `<div class="ai-score"><span>匹配</span><span class="ai-score-bar"><b style="width:${score}%;background:${score >= 60 ? 'var(--forest)' : 'var(--terra)'}"></b></span><span>${score}</span></div>`}
      ${ai.reason ? `<div class="ai-reason">${esc(ai.reason)}</div>` : ''}
      ${(ai.suggestedTags || []).length ? `<div class="hum-tags" style="margin-top:6px">${revTags(ai.suggestedTags)}</div>` : ''}
      <div class="batch-ai" style="margin-top:8px">${esc([ai.model || '未记录模型', ai.provider].filter(Boolean).join(' · '))}${ai.promptVersion ? `<span class="ai-pv">${esc(ai.promptVersion)}</span>` : ''}${ai.modelVersion ? `<span class="ai-pv">${esc(ai.modelVersion)}</span>` : ''}</div>
      ${ai.ranAt ? `<p class="sec-hint">初筛时间 ${fmtFull(ai.ranAt)}</p>` : ''}
      ${ai.promptSnapshot ? `<details class="ai-prompt-snap"><summary>提示词快照${ai.promptVersion ? ` · ${esc(ai.promptVersion)}` : ''}</summary><pre>${esc(ai.promptSnapshot)}</pre></details>` : ''}
      ${it.aiOverride && it.aiOverride.reason ? `<div class="hum-note" style="margin-top:8px">人工改判：${esc(it.aiOverride.reason)}（${fmtFull(it.aiOverride.at)}）</div>` : ''}
    </div>`;
  const humanBlock = canWrite
    ? `<div class="rev-block">
      <div class="rb-head"><h4>${icon('edit')} 人工复筛</h4>${revBadge(huDef)}</div>
      <div class="form-grid">
        <div class="field full"><label for="rh-tags">标签</label><input class="input" id="rh-tags" value="${esc((hu.tags || []).join('，'))}" placeholder="多个标签用逗号分隔"></div>
        <div class="field full"><label for="rh-note">备注</label><textarea class="textarea" id="rh-note" style="min-height:64px" placeholder="为什么保留这条素材，入库时沿用">${esc(hu.note || '')}</textarea></div>
      </div>
      <div class="rev-actions"><button class="btn btn-terra" data-act="rev-human-save" data-id="${it.id}">${icon('check')} 保存标签与备注</button>
      <button class="btn" data-act="rev-delete-open" data-id="${it.id}">${icon('trash')} 删除</button></div>
    </div>`
    : `<div class="rev-block">
      <div class="rb-head"><h4>${icon('edit')} 人工复筛</h4>${revBadge(huDef)}</div>
      ${(hu.tags || []).length ? `<div class="hum-tags">${revTags(hu.tags)}</div>` : '<p class="sec-hint">未打标签</p>'}
      ${hu.note ? `<div class="hum-note">${esc(hu.note)}</div>` : '<p class="sec-hint">无备注</p>'}
      <p class="sec-hint">${hu.actorId ? `审核人 #${esc(hu.actorId)} · ${fmtFull(hu.ranAt)}` : '尚未人工复筛'}${hu.aiOverride ? ' · 已覆盖 AI 结论' : ''}${locked ? ' · 已入库，不能再修改' : ''}</p>
    </div>`;
  return `<div class="scrim" data-act="close-drawer"></div>
  <div class="drawer" role="dialog" aria-modal="true" aria-label="审核项详情">
    <div class="drawer-head">
      <span class="dh-title">审核项详情</span>
      <span class="badge no-dot" style="margin-left:8px;background:${p.tint};color:${p.color};border-color:transparent">${esc(p.name)}</span>
      ${revBadge(finDef)}
      <button class="icon-btn dh-close" data-act="close-drawer" aria-label="关闭">${icon('x')}</button>
    </div>
    <div class="drawer-body">
      ${revCover(it, 'media-detail')}
      <h2 class="detail-title">${sourceLink(it, esc(it.title), '', `打开原文：${it.title}`)}</h2>
      <div class="detail-sub"><span>${esc(it.author || '未标注作者')}</span><span>·</span><span>${fmtFull(it.publishAt)} 发布</span><span>·</span><span>批次 #${esc(it.batchId)}</span></div>
      ${engagementHtml(st, true)}
      <dl class="detail-grid">
        <div><dt>播放 / 赞同</dt><dd>${fmt(st.views)} / ${fmt(st.upvotes)}</dd></div>
        <div><dt>内容类型</dt><dd>${typeLabel(it.type)}</dd></div>
        <div><dt>采集时间</dt><dd>${fmtFull(it.createdAt)}</dd></div>
      </dl>
      <section class="detail-sec"><h4>内容</h4><p>${esc(it.content || '（无正文摘录）')}</p></section>
      ${it.url ? `<section class="detail-sec"><h4>原始链接</h4><div class="url-box">${icon('link')}<span>${esc(it.url)}</span></div></section>` : ''}
      <div class="rev-detail-blocks">${aiBlock}${humanBlock}</div>
    </div>
    <div class="drawer-foot source-actions">
      ${sourceLink(it, `${icon('external')} 打开原文`, 'btn btn-terra', '打开原文')}
      ${canWrite ? `<button class="btn" data-act="rev-ai-rerun" data-id="${it.id}">${icon('refresh')} AI 重跑</button>
      <button class="btn" data-act="rev-ai-override-open" data-id="${it.id}">${icon('bot')} 改判 AI</button>` : ''}
      ${revIngestButton(it)}
      <button class="btn btn-ghost" data-act="close-drawer" style="margin-left:auto">关闭</button>
    </div>
  </div>`;
}

function revOpenDrawer(it) {
  state.review.detail = it;
  const prev = $('#drawer-root .drawer-body');
  const top = prev ? prev.scrollTop : 0;
  openDrawer(revDrawerHtml(it));
  const next = $('#drawer-root .drawer-body');
  if (next) next.scrollTop = top;
}

/* @doc BUG-008：提交结果与跳过原因常驻在审核页顶部，直到点「知道了」 */
function revNoticeHtml() {
  const n = state.review.notice;
  if (!n) return '';
  return `<div class="review-tip"><span class="rt-dot"></span>
    <div><b>${esc(n.title)}</b>${(n.lines || []).map((t) => `<div>${esc(t)}</div>`).join('')}</div>
    <button class="btn btn-sm btn-ghost" data-act="rev-notice-clear" style="margin-left:auto">${icon('x')} 知道了</button>
  </div>`;
}

function revPatchNotice() {
  const node = document.getElementById('rev-notice');
  if (node) node.innerHTML = revNoticeHtml();
}

function revSetNotice(title, lines) {
  state.review.notice = { title, lines: lines || [] };
  revPatchNotice();
}

function revSkipLines(skipped) {
  const groups = {};
  (skipped || []).forEach((s) => { (groups[s.reason] = groups[s.reason] || []).push(s.id); });
  return Object.keys(groups).map((reason) => {
    const ids = groups[reason];
    return `跳过 ${ids.length} 条：${reason}（#${ids.slice(0, 5).join('、#')}${ids.length > 5 ? ' 等' : ''}）`;
  });
}

/* @doc BUG-008：弹窗默认焦点在关闭按钮上，键盘确认会误关弹窗，改到确认按钮 */
function revFocusConfirm(act) {
  const btn = $(`#modal-root [data-act="${act}"]`);
  if (btn) btn.focus({ preventScroll: true });
}

/* @doc REQ-024 R8：行内、批量、抽屉三处删除入口共用确认框，焦点落在确认按钮 */
function revDeleteModal(ids) {
  const r = state.review;
  if (!can('library.write') || r.deleting) return;
  const all = ids.map((id) => r.items.find((it) => it.id === Number(id)) || (r.detail && r.detail.id === Number(id) ? r.detail : null)).filter(Boolean);
  const items = revDeletable(all);
  if (!items.length) { revSetNotice(`所选 ${all.length} 条均已入库，不能删除`, ['已入库的审核项不能删除']); return; }
  const blocked = all.length - items.length;
  const body = `<div class="batch-summary-box">
      <div class="batch-summary"><div class="bsum"><span class="bs-n">${items.length}</span><span class="bs-l">条待删除</span></div></div>
    </div>
    ${blocked ? `<div class="batch-warn">${icon('alert')} 已入库的 ${blocked} 条不能删除，不会提交。</div>` : ''}
    <div class="batch-list">${items.slice(0, 8).map((it) => `<div class="batch-item"><div class="batch-item-title">${esc(it.title)}</div><div class="batch-item-sub">${esc(platformOf(it.platform).name)} · ${esc(it.author || '未标注作者')} · ${(AI_STATUS[(it.ai || {}).status] || AI_STATUS.pending).label}</div></div>`).join('')}</div>
    ${items.length > 8 ? `<div class="batch-item-more">… 共 ${items.length} 条</div>` : ''}
    <p class="sec-hint">删除后不可恢复：审核项与人工复筛记录会从数据库移除，已入库的素材不受影响，批次「已采」条数不变；同一链接之后可再次采集。</p>`;
  openModal(modalShell(items.length > 1 ? '批量删除' : '删除审核项', `确认删除 ${items.length} 条审核项`, body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="rev-delete-submit">确认删除</button>`));
  r.deleteIds = items.map((it) => it.id);
  revFocusConfirm('rev-delete-submit');
}

function revIngestModal(ids) {
  const r = state.review;
  if (!can('library.write') || r.ingesting) return;
  const all = ids.map((id) => r.items.find((it) => it.id === Number(id)) || (r.detail && r.detail.id === Number(id) ? r.detail : null)).filter(Boolean);
  const ok = revIngestable(all);
  const blocked = all.length - ok.length;
  const warns = blocked ? `已入库的 ${blocked} 条不会提交` : '';
  const body = `<div class="batch-summary-box">
      <div class="batch-summary"><div class="bsum"><span class="bs-n">${ok.length}</span><span class="bs-l">条可入库</span></div></div>
    </div>
    ${warns ? `<div class="batch-warn">${icon('alert')} ${warns}。</div>` : ''}
    <div class="batch-list">${ok.slice(0, 8).map((it) => `<div class="batch-item"><div class="batch-item-title">${esc(it.title)}</div><div class="batch-item-sub">${esc(platformOf(it.platform).name)} · ${esc(it.author || '未标注作者')}</div></div>`).join('')}</div>
    ${ok.length > 8 ? `<div class="batch-item-more">… 共 ${ok.length} 条</div>` : ''}
    <p class="sec-hint">确认入库即记为人工通过（写审核人与时间），沿用已保存的标签与备注；入库会带上审核项、批次、预设、模型与分数来源，入库后审核项不能再修改。</p>`;
  openModal(modalShell('入素材库', `${ok.length} 条审核项写入素材库`, body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="rev-ingest"${ok.length ? '' : ' disabled'}>${icon('layers')} 确认入库</button>`));
  r.ingestIds = ok.map((it) => it.id);
  revFocusConfirm('rev-ingest');
}

function revOverrideModal(it) {
  const ai = it.ai || {};
  const score = revScore(ai);
  const body = `<div class="form-grid">
    <div class="field"><label for="ao-status">覆盖后的 AI 结论</label><select class="select" id="ao-status"><option value="pass"${ai.status === 'fail' ? '' : ' selected'}>通过</option><option value="fail"${ai.status === 'fail' ? ' selected' : ''}>不通过</option></select></div>
    <div class="field"><label for="ao-score">匹配分（0–100）</label><input class="input" type="number" min="0" max="100" step="1" id="ao-score" value="${score == null ? '' : score}"></div>
    <div class="field full"><label for="ao-reason">覆盖原因 <span class="req">*</span></label><textarea class="textarea" id="ao-reason" placeholder="为什么改判？会写进 AI 理由并单独留痕">${esc(ai.reason || '')}</textarea></div>
    <div class="field full"><label for="ao-tags">建议标签</label><input class="input" id="ao-tags" value="${esc((ai.suggestedTags || []).join('，'))}" placeholder="多个标签用逗号分隔"></div>
  </div>`;
  openModal(modalShell('改判 AI 结论', '模型快照保留，覆盖原因与时间单独留痕', body,
    `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="rev-ai-override" data-id="${it.id}">确认覆盖</button>`));
}

Object.assign(H, {
  /* ---- 条件预设 ---- */
  'preset-new': () => presetModal(null),
  'preset-edit': (el) => { const p = presetById(el.dataset.id); if (p) presetModal(p); },
  'preset-del': (el) => {
    const p = presetById(el.dataset.id);
    if (!p) return;
    openModal(modalShell('删除预设', `「${esc(p.name)}」`, `<p class="sub">删除后已生成的批次与审核项保留，只是不再关联该预设。</p>`,
      `<button class="btn" data-act="close-modal">取消</button><button class="btn btn-terra" data-act="preset-del-confirm" data-id="${p.id}">确认删除</button>`));
  },
  'preset-del-confirm': async (el) => {
    try { await API.del(`/presets/${el.dataset.id}`); } catch (e) { return; }
    closeModal();
    toast('预设已删除');
    try { await loadPresets(); } catch (e) { state.presets.loaded = false; }
    if (currentRoute() === 'presets') renderPage();
  },
  'preset-pick-channel': (el) => {
    const v = el.dataset.v;
    const i = presetDraft.channels.indexOf(v);
    if (i >= 0) presetDraft.channels.splice(i, 1); else presetDraft.channels.push(v);
    el.classList.toggle('on', i < 0);
  },
  'preset-pick-icon': (el) => {
    presetDraft.icon = el.dataset.v;
    $$('#pm-icons .tag-pick').forEach((b) => b.classList.toggle('on', b === el));
  },
  'preset-pick-color': (el) => {
    presetDraft.color = el.dataset.v;
    $$('#pm-colors .tag-pick').forEach((b) => b.classList.toggle('on', b === el));
  },
  'preset-save': (el) => presetSave(el),
  'preset-run-open': (el) => { const p = presetById(el.dataset.id); if (p) presetRunModal(p); },
  'preset-run': (el) => presetRun(el),

  /* ---- 采集审核 ---- */
  'rev-refresh': () => loadRoute('review'),
  'rev-tab': (el) => {
    state.review.status = el.dataset.v;
    state.review.page = 1;
    revReload();
  },
  'rev-page': (el) => {
    const r = state.review;
    const pages = Math.max(1, Math.ceil(r.total / r.size));
    const v = el.dataset.v;
    const next = v === 'prev' ? r.page - 1 : v === 'next' ? r.page + 1 : Number(v);
    if (next < 1 || next > pages || next === r.page) return;
    r.page = next;
    revReload();
  },
  'rev-clear-filters': () => {
    const r = state.review;
    r.status = 'all'; r.presetId = 'all'; r.batchId = ''; r.q = ''; r.page = 1;
    revReload();
  },
  'rev-clear-sel': () => { state.review.selected = []; renderPage(); },
  'rev-open': async (el, e) => {
    if (e && e.target.closest('input,label,a')) return;
    const r = state.review;
    const id = Number(el.dataset.id);
    const local = r.items.find((it) => it.id === id);
    if (local) { revOpenDrawer(local); return; }
    let item;
    try { item = await API.get(`/review/items/${id}`); } catch (err) { return; }
    revOpenDrawer(item);
  },
  'rev-human-save': async (el) => {
    const id = Number(el.dataset.id);
    const body = { status: 'pending', tags: revSplitTags($('#rh-tags').value), note: $('#rh-note').value };
    let item;
    try { item = await API.patch(`/review/items/${id}/human`, body); } catch (e) { return; }
    revReplace(item);
    toast('标签与备注已保存');
    revOpenDrawer(item);
    revReload();
  },
  'rev-notice-clear': () => { state.review.notice = null; revPatchNotice(); },
  'rev-delete-open': (el) => {
    const r = state.review;
    if (!can('library.write') || r.deleting || el.disabled) return;
    revDeleteModal(el.dataset.id ? [Number(el.dataset.id)] : r.selected.slice());
  },
  'rev-delete-submit': async (el) => {
    const r = state.review;
    if (r.deleting) return;
    const ids = (r.deleteIds || []).slice();
    if (!ids.length) { toast('没有可删除的审核项', 'err'); return; }
    r.deleting = true;
    el.disabled = true;
    el.textContent = '提交中…';
    try {
      const data = await API.post('/review/items/delete', { ids });
      closeModal();
      const deleted = (data && data.deleted) || 0;
      const skipped = (data && data.skipped) || [];
      r.notice = { title: `已删除 ${deleted} 条`, lines: revSkipLines(skipped) };
      toast(`已删除 ${deleted} 条${skipped.length ? `，跳过 ${skipped.length} 条` : ''}`, skipped.length ? 'warn' : 'ok');
      r.selected = r.selected.filter((id) => !ids.includes(id));
      r.deleteIds = [];
      if (r.detail && ids.includes(r.detail.id)) closeDrawer();
      await revReload();
    } catch (e) {
      toast('删除失败，已保留弹窗与选择，可重试', 'err');
    } finally {
      r.deleting = false;
      if (el.isConnected) { el.disabled = false; el.textContent = '确认删除'; }
      const toolbar = document.getElementById('rev-toolbar');
      if (toolbar) toolbar.innerHTML = revToolbarHtml();
    }
  },
  'rev-ai-rerun': async (el) => {
    const id = Number(el.dataset.id);
    el.disabled = true;
    let item;
    try { item = await API.post(`/review/items/${id}/ai-rerun`); } catch (e) { el.disabled = false; return; }
    revReplace(item);
    if ((item.ai || {}).status === 'timeout') toast((item.ai || {}).reason || '模型不可用，已标记超时', 'err');
    else toast('AI 初筛已重跑');
    revOpenDrawer(item);
    revReload();
  },
  'rev-ai-override-open': (el) => {
    const r = state.review;
    const it = r.items.find((x) => x.id === Number(el.dataset.id)) || r.detail;
    if (it) revOverrideModal(it);
  },
  'rev-ai-override': async (el) => {
    const id = Number(el.dataset.id);
    const raw = $('#ao-score').value.trim();
    const reason = $('#ao-reason').value.trim();
    if (!reason) { toast('请填写覆盖原因', 'err'); return; }
    const body = { status: $('#ao-status').value, reason, suggestedTags: revSplitTags($('#ao-tags').value) };
    if (raw !== '') {
      const num = Number(raw);
      if (!Number.isInteger(num) || num < 0 || num > 100) { toast('匹配分需为 0–100 的整数', 'err'); return; }
      body.score = num / 100;
    }
    let item;
    try { item = await API.post(`/review/items/${id}/ai-override`, body); } catch (e) { return; }
    closeModal();
    revReplace(item);
    toast('AI 结论已覆盖');
    revOpenDrawer(item);
    revReload();
  },
  'rev-ingest-open': (el) => {
    const r = state.review;
    if (!can('library.write') || r.ingesting || el.disabled) return;
    const ids = el.dataset.id ? [Number(el.dataset.id)] : r.selected.slice();
    revIngestModal(ids);
  },
  'rev-ingest': async (el) => {
    const r = state.review;
    if (!can('library.write') || r.ingesting) return;
    const ids = (r.ingestIds || []).slice();
    if (!ids.length) { toast('没有可入库的审核项', 'err'); return; }
    r.ingesting = true;
    const modal = $('#modal-root .modal');
    const lockedButtons = $$('[data-act="rev-ingest"],[data-act="rev-ingest-open"]');
    const disabled = lockedButtons.map((button) => button.disabled);
    lockedButtons.forEach((button) => { button.disabled = true; });
    if (el) { el.textContent = '入库提交中…'; el.setAttribute('aria-busy', 'true'); }
    try {
      const data = await API.post('/review/items/ingest', { ids });
      if (state.review !== r) return;
      if (modal && modal === $('#modal-root .modal')) closeModal();
      const ingested = (data && data.ingested) || 0;
      const skipped = (data && data.skipped) || [];
      r.notice = { title: `已入库 ${ingested} 条，已记为人工通过`, lines: revSkipLines(skipped) };
      toast(`已入库 ${ingested} 条${skipped.length ? `，跳过 ${skipped.length} 条` : ''}`);
      r.selected = r.selected.filter((id) => !ids.includes(id));
      r.ingestIds = [];
      if (r.detail && ids.includes(r.detail.id)) closeDrawer();
      state.materials.loaded = false;
      state.materials.byId = {};
      state.overview = null;
      state.metaLoaded = false;
      await Promise.all([revReload(), reloadLibrary()]);
    } catch (e) {
      if (state.review === r) toast('入库失败，已保留选择，可重试', 'err');
    } finally {
      r.ingesting = false;
      lockedButtons.forEach((button, i) => { if (button.isConnected) button.disabled = disabled[i]; });
      if (el && el.isConnected) { el.innerHTML = `${icon('layers')} 确认入库`; el.removeAttribute('aria-busy'); }
      if (state.review === r) {
        const toolbar = $('#rev-toolbar');
        if (toolbar) toolbar.innerHTML = revToolbarHtml();
        $$('[data-act="rev-ingest-open"][data-id]').forEach((button) => {
          const item = r.items.find((it) => it.id === Number(button.dataset.id)) || r.detail;
          if (item && button.parentElement.classList.contains('ingest-action')) button.parentElement.outerHTML = revIngestButton(item);
        });
      }
    }
  }
});

Object.assign(window.CHANGE_HANDLERS, {
  'rev-check': (el) => {
    const r = state.review;
    const id = Number(el.dataset.id);
    if (el.checked) { if (!r.selected.includes(id)) r.selected.push(id); }
    else r.selected = r.selected.filter((x) => x !== id);
    const toolbar = document.getElementById('rev-toolbar');
    if (toolbar) toolbar.innerHTML = revToolbarHtml();
    const head = $('input[data-change="rev-check-all"]');
    if (head) head.checked = r.items.length > 0 && r.items.every((it) => r.selected.includes(it.id));
  },
  'rev-check-all': (el) => {
    const r = state.review;
    r.selected = el.checked ? r.items.map((it) => it.id) : [];
    renderPage();
  },
  'rev-preset': (el) => {
    state.review.presetId = el.value || 'all';
    state.review.page = 1;
    revReload();
  },
  'rev-batch': (el) => {
    const raw = el.value.trim();
    if (raw && !/^\d+$/.test(raw)) { toast('批次 ID 需为数字', 'err'); return; }
    state.review.batchId = raw;
    state.review.page = 1;
    revReload();
  }
});

Object.assign(window.INPUT_HANDLERS, {
  'rev-q': (el) => {
    const r = state.review;
    r.q = el.value.trim();
    r.page = 1;
    clearTimeout(revQueryTimer);
    revQueryTimer = setTimeout(revPatch, 320);
  }
});
