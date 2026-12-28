/* =========================================================
   GLINT · 拾光采集台 — 接口层（统一请求 / token / 错误提示）
   ========================================================= */

const API_BASE = '/api/v1';
const API_TOKEN_KEY = 'glint_token';
const API_USER_KEY = 'glint_user';

class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

function apiQuery(params) {
  const usp = new URLSearchParams();
  Object.keys(params || {}).forEach((k) => {
    const v = params[k];
    if (v !== undefined && v !== null && v !== '') usp.set(k, v);
  });
  const s = usp.toString();
  return s ? `?${s}` : '';
}

function apiToast(msg, kind) {
  if (typeof toast === 'function') toast(msg, kind);
}

function apiGoLogin(msg) {
  API.clearSession();
  if (typeof state !== 'undefined') state.user = null;
  if (location.hash !== '#/login') location.hash = '#/login';
  if (typeof render === 'function') render();
  apiToast(msg || '登录已失效，请重新登录', 'err');
}

const API = {
  lastMessage: '',

  token() {
    try { return localStorage.getItem(API_TOKEN_KEY) || ''; } catch (e) { return ''; }
  },
  setToken(token) {
    try { localStorage.setItem(API_TOKEN_KEY, token || ''); } catch (e) {}
  },
  setUser(user) {
    try { localStorage.setItem(API_USER_KEY, JSON.stringify(user || null)); } catch (e) {}
  },
  clearSession() {
    try { localStorage.removeItem(API_TOKEN_KEY); localStorage.removeItem(API_USER_KEY); } catch (e) {}
  },

  /* 返回包络里的 data；非 0 code / 非 2xx 统一提示后抛出，401 回到登录页 */
  async request(method, path, body, opts = {}) {
    const url = API_BASE + path + apiQuery(opts.params);
    const headers = { Accept: 'application/json' };
    const token = API.token();
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined) headers['Content-Type'] = 'application/json';

    let res;
    try {
      res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch (e) {
      apiToast('网络异常，请确认后端服务已启动', 'err');
      throw new ApiError('网络异常', 0, null);
    }

    let payload = null;
    try { payload = await res.json(); } catch (e) {}
    const message = (payload && (payload.message || payload.detail)) || `请求失败（HTTP ${res.status}）`;
    API.lastMessage = (payload && payload.message) || '';

    if (res.status === 401) {
      if (path !== '/auth/login') apiGoLogin(message);
      throw new ApiError(message, 401, payload);
    }
    if (!res.ok || (payload && payload.code !== 0)) {
      if (!opts.silent) apiToast(message, 'err');
      throw new ApiError(message, res.status, payload);
    }
    return payload ? payload.data : null;
  },

  get(path, params, opts = {}) { return API.request('GET', path, undefined, { ...opts, params }); },
  post(path, body, opts) { return API.request('POST', path, body, opts); },
  patch(path, body, opts) { return API.request('PATCH', path, body, opts); },
  put(path, body, opts) { return API.request('PUT', path, body, opts); },
  del(path, opts) { return API.request('DELETE', path, undefined, opts); }
};
