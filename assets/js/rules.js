/* =========================================================
   GLINT · 匹配规则（新建采集与条件预设共用）
   ========================================================= */

/* @doc REQ-032 R2/R3/R6：规则可选；规则内任一词条命中即命中该规则，命中任一规则即保留 */
const MATCH_RULE_LIMITS = { rules: 20, terms: 30, termLen: 30, nameLen: 30 };
const matchRuleStores = {};

function matchRulesStore(scope) {
  if (!matchRuleStores[scope]) matchRuleStores[scope] = [];
  return matchRuleStores[scope];
}

function matchRulesClone(rules) {
  return (Array.isArray(rules) ? rules : []).map((rule) => ({
    name: String((rule && rule.name) || ''),
    terms: (Array.isArray(rule && rule.terms) ? rule.terms : []).map((term) => String(term))
  }));
}

function matchRulesSet(scope, rules) {
  matchRuleStores[scope] = matchRulesClone(rules);
}

function matchRulesGet(scope) {
  return matchRuleStores[scope] || [];
}

/* 与后端 normalize_rules 同一口径：去首尾空白、丢弃空词条与没有词条的规则 */
function matchRulesPayload(rules) {
  const result = [];
  (rules || []).forEach((rule) => {
    const terms = ((rule && rule.terms) || []).map((term) => String(term).trim()).filter(Boolean);
    if (!terms.length) return;
    result.push({ name: String((rule && rule.name) || '').trim(), terms });
  });
  return result;
}

/* 返回错误文案，空串表示通过 */
function matchRulesCheck(rules) {
  const list = rules || [];
  if (list.length > MATCH_RULE_LIMITS.rules) return `匹配规则最多 ${MATCH_RULE_LIMITS.rules} 条`;
  for (let i = 0; i < list.length; i += 1) {
    const rule = list[i] || {};
    if (String(rule.name || '').trim().length > MATCH_RULE_LIMITS.nameLen) {
      return `第 ${i + 1} 条规则名称不能超过 ${MATCH_RULE_LIMITS.nameLen} 字`;
    }
    const terms = rule.terms || [];
    if (terms.length > MATCH_RULE_LIMITS.terms) return `第 ${i + 1} 条规则最多 ${MATCH_RULE_LIMITS.terms} 个词条`;
    for (const term of terms) {
      if (String(term).trim().length > MATCH_RULE_LIMITS.termLen) {
        return `第 ${i + 1} 条规则的词条不能超过 ${MATCH_RULE_LIMITS.termLen} 字`;
      }
    }
  }
  return '';
}

function matchRulesAddTerm(scope, index, raw) {
  const rule = matchRulesStore(scope)[index];
  if (!rule) return;
  const term = String(raw || '').trim();
  if (!term) { toast('请先输入词条', 'err'); return; }
  if (term.length > MATCH_RULE_LIMITS.termLen) { toast(`词条不能超过 ${MATCH_RULE_LIMITS.termLen} 字`, 'err'); return; }
  if (rule.terms.length >= MATCH_RULE_LIMITS.terms) { toast(`每条规则最多 ${MATCH_RULE_LIMITS.terms} 个词条`, 'err'); return; }
  rule.terms.push(term);
  matchRulesRefresh(scope);
}

function matchRulesHtml(scope) {
  const rules = matchRulesGet(scope);
  const cards = rules.map((rule, i) => `<div class="rule-card">
      <div class="rule-head"><span class="rule-no">规则 ${String(i + 1).padStart(2, '0')}</span>
        <button type="button" class="btn btn-sm btn-danger" data-act="rules-del" data-scope="${scope}" data-i="${i}">删除此规则</button></div>
      <div class="field"><label for="rule-name-${scope}-${i}">规则名称</label>
        <input class="input" id="rule-name-${scope}-${i}" maxlength="${MATCH_RULE_LIMITS.nameLen}" data-input="rules-name" data-scope="${scope}" data-i="${i}" value="${esc(rule.name || '')}" placeholder="例如：Retens 核心词"></div>
      <div class="rule-terms">${(rule.terms || []).map((term, j) => `<span class="rule-chip">${esc(term)}<button type="button" class="rule-x" data-act="rules-term-del" data-scope="${scope}" data-i="${i}" data-j="${j}" aria-label="删除词条 ${esc(term)}">×</button></span>`).join('') || '<span class="hint">还没有词条</span>'}</div>
      <div class="rule-add">
        <input class="input" maxlength="${MATCH_RULE_LIMITS.termLen}" data-input="rules-term" data-scope="${scope}" data-i="${i}" placeholder="添加核心词或同义变体">
        <button type="button" class="btn btn-sm" data-act="rules-term-add" data-scope="${scope}" data-i="${i}">加入</button>
      </div>
    </div>`).join('');
  return `<div class="rules-box" id="rules-box-${scope}">
    <div class="rules-head"><span class="rules-title">匹配规则（可选）</span>
      <span class="hint">不填规则则不过滤；规则内任一词条命中标题或正文即命中该规则，命中任一规则即保留，忽略大小写与空格。最多 ${MATCH_RULE_LIMITS.rules} 条规则、每条 ${MATCH_RULE_LIMITS.terms} 个词条、每词 ${MATCH_RULE_LIMITS.termLen} 字。</span></div>
    ${cards}
    <button type="button" class="btn btn-sm" data-act="rules-add" data-scope="${scope}"${rules.length >= MATCH_RULE_LIMITS.rules ? ' disabled' : ''}>添加匹配规则</button>
  </div>`;
}

function matchRulesRefresh(scope) {
  const box = document.getElementById(`rules-box-${scope}`);
  if (box) box.outerHTML = matchRulesHtml(scope);
}

Object.assign(H, {
  'rules-add': (el) => {
    const scope = el.dataset.scope;
    const rules = matchRulesStore(scope);
    if (rules.length >= MATCH_RULE_LIMITS.rules) { toast(`匹配规则最多 ${MATCH_RULE_LIMITS.rules} 条`, 'err'); return; }
    rules.push({ name: '', terms: [] });
    matchRulesRefresh(scope);
  },
  'rules-del': (el) => {
    const scope = el.dataset.scope;
    matchRulesStore(scope).splice(Number(el.dataset.i), 1);
    matchRulesRefresh(scope);
  },
  'rules-term-add': (el) => {
    const scope = el.dataset.scope;
    const index = Number(el.dataset.i);
    const input = document.querySelector(`[data-input="rules-term"][data-scope="${scope}"][data-i="${index}"]`);
    matchRulesAddTerm(scope, index, input ? input.value : '');
  },
  'rules-term-del': (el) => {
    const scope = el.dataset.scope;
    const rule = matchRulesStore(scope)[Number(el.dataset.i)];
    if (rule) rule.terms.splice(Number(el.dataset.j), 1);
    matchRulesRefresh(scope);
  }
});

INPUT_HANDLERS['rules-name'] = (el) => {
  const rule = matchRulesStore(el.dataset.scope)[Number(el.dataset.i)];
  if (rule) rule.name = el.value;
};

document.addEventListener('keydown', (e) => {
  const el = e.target;
  if (e.key !== 'Enter' || !el || !el.dataset || el.dataset.input !== 'rules-term') return;
  e.preventDefault();
  matchRulesAddTerm(el.dataset.scope, Number(el.dataset.i), el.value);
});
