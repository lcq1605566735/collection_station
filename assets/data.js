/* GLINT · 拾光采集台 — 原型模拟数据（仅前端演示，不会发出真实请求） */

/* AI 初筛 Prompt 版本快照 —— 每次 AI 初筛会记录所用模型 + 当时的 Prompt 文本，
   便于后续回溯"这条内容是哪个模型、哪个版本的提示词筛出来的"，从而对比调优准确率。 */
const AI_PROMPTS = {
  v12: '你是内容初筛助手。根据任务关键词判断内容是否相关、信息密度如何、是否存在敏感风险。输出 JSON：{pass, score, reason, suggestedTags}。',
  v13: '你是内容初筛助手 v1.3。判断标准：①与任务关键词相关 ②信息密度达标（非纯促销/纯情绪）③无版权/侵权风险 ④适合做选题参考；「直播回放/促销」类直接判 fail。输出 JSON：{pass, score, reason, suggestedTags}。'
};

window.DB = {
  brand: {
    name: 'GLINT',
    cn: '拾光采集台',
    tagline: '灵感素材采集与归档'
  },

  platforms: [
    { id: 'xhs',     name: '小红书',    short: '红',  color: '#cf3b4a', tint: '#fbe9eb', kinds: ['文章', '评论'] },
    { id: 'douyin',  name: '抖音',      short: '抖',  color: '#1b1a22', tint: '#ececef', kinds: ['文章', '评论'] },
    { id: 'bili',    name: 'B 站',      short: 'B',   color: '#1a8cbf', tint: '#e4f2f8', kinds: ['文章', '评论'] },
    { id: 'weibo',   name: '微博',      short: '微',  color: '#d98a1e', tint: '#fbf0dd', kinds: ['文章', '评论'] },
    { id: 'zhihu',   name: '知乎',      short: '知',  color: '#1f6fd0', tint: '#e5eefb', kinds: ['文章', '评论'] },
    { id: 'wx',      name: '公众号',    short: '公',  color: '#2b8a5c', tint: '#e3f2e9', kinds: ['文章'] }
  ],

  tags: [
    { name: '视觉灵感', count: 186 }, { name: '用户洞察', count: 142 }, { name: '情绪文案', count: 118 },
    { name: '长文', count: 96 },      { name: '选题参考', count: 88 },  { name: '排版', count: 74 },
    { name: '品牌观察', count: 61 },  { name: '影像分析', count: 57 },  { name: '生活方式', count: 48 },
    { name: '独立出版', count: 33 },  { name: '叙事方法', count: 29 },  { name: '英文素材', count: 26 },
    { name: '手作', count: 22 },      { name: '配色', count: 21 },      { name: '春日企划', count: 18 },
    { name: '观点', count: 16 },      { name: '用户语言', count: 14 },  { name: '访谈', count: 11 }
  ],

  materials: [
    {
      id: 'm1', platform: 'xhs', type: 'article', cover: 0,
      title: '把春天装进玻璃瓶｜植物标本手作全过程',
      author: '苔藓与光',
      tags: ['手作', '春日企划', '视觉灵感'],
      content: '第一层铺干燥剂，第二层按叶脉走向摆放，最后封上软木塞。整个过程安静得像在给季节做一次存档，光透过玻璃瓶的时候，连影子都是绿色的。',
      url: 'https://www.xiaohongshu.com/explore/spring-herbarium',
      note: '封面留白节奏很好，可以借来做春季专题的头图版式；标题里的「装进」很有画面感。',
      batch: 'b1', stats: { likes: 12800, comments: 342, shares: 1204 }, collectedAt: '2026-12-09 09:58', starred: true
    },
    {
      id: 'm2', platform: 'douyin', type: 'comment', cover: 4,
      title: '刷到这条的时候正好在地铁上，突然就想辞职去看海。',
      author: '夜航船_',
      tags: ['情绪文案', '用户洞察'],
      content: '评论原文：刷到这条的时候正好在地铁上，突然就想辞职去看海。结果下一站到站还是老老实实去上班了，成年人的浪漫大概只有三分钟。',
      url: 'https://www.douyin.com/video/7319xxxxx',
      note: '高赞评论的情绪浓度很高，「三分钟浪漫」这个说法可以直接做一组海报文案。',
      batch: 'b4', stats: { likes: 46200, comments: 1180, shares: 8900 }, collectedAt: '2026-12-09 09:41', starred: false
    },
    {
      id: 'm3', platform: 'bili', type: 'article', cover: 1,
      title: '一支视频讲透赛博朋克的视觉语法',
      author: '胶片放映厅',
      tags: ['视觉灵感', '影像分析', '长文'],
      content: '霓虹不是为了好看，而是为了制造「信息过载」的压迫感。高饱和的广告牌、永远在下雨的街道、以及被资本包裹的身体，构成了赛博朋克最核心的三件套。',
      url: 'https://www.bilibili.com/video/BV1xx411c7xx',
      note: '第三分钟转场用了三种景别的硬切，值得逐帧拆解。',
      batch: 'b5', stats: { likes: 96200, comments: 4200, shares: 23100 }, collectedAt: '2026-12-09 08:12', starred: true
    },
    {
      id: 'm4', platform: 'weibo', type: 'article', cover: 2,
      title: '国产设计品牌的十年：从代工到自研',
      author: '设计手记',
      tags: ['品牌观察', '长文', '选题参考'],
      content: '十年前我们讨论的是「像不像」，现在讨论的是「值不值」。这句话背后，是供应链、审美与消费者三方同时发生的位移。',
      url: 'https://weibo.com/ttarticle/p/show?id=2309xxxx',
      note: '文章结构清晰：现象—拆解—案例—判断，适合拿来套写品牌观察类选题。',
      batch: 'b2', stats: { likes: 3400, comments: 268, shares: 1120 }, collectedAt: '2026-12-08 22:36', starred: false
    },
    {
      id: 'm5', platform: 'zhihu', type: 'comment', cover: 3,
      title: '不是广告变难看了，是广告不再需要好看了。',
      author: '路过的策划',
      tags: ['观点', '用户洞察'],
      content: '评论原文：不是广告变难看了，是广告不再需要好看了。当投放可以精准到人，创意就只是填充物。这句话有点悲观，但我暂时找不到反驳的理由。',
      url: 'https://www.zhihu.com/question/xxxx/answer/xxxx',
      note: '一句就能撑起一篇评论选题的观点句。',
      batch: 'b2', stats: { likes: 28600, comments: 964, shares: 3400 }, collectedAt: '2026-12-08 21:05', starred: true
    },
    {
      id: 'm6', platform: 'wx', type: 'article', cover: 6,
      title: '一个人的编辑部：独立杂志的生存样本',
      author: '纸面 Zine',
      tags: ['独立出版', '长文', '访谈'],
      content: '没有办公室，没有固定截稿日，选题会就是和自己开一次会。她说，独立杂志最难的不是做出来，而是每次都想清楚为什么要做。',
      url: 'https://mp.weixin.qq.com/s/xxxx',
      note: '访谈的提问方式很克制，几乎不抢受访者的话，可以学这个节奏。',
      batch: 'b3', stats: { likes: 2100, comments: 86, shares: 640 }, collectedAt: '2026-12-08 16:48', starred: false
    },
    {
      id: 'm9', platform: 'xhs', type: 'comment', cover: 0,
      title: '求链接！这个配色也太温柔了吧，是奶油杏吗？',
      author: '小满不加糖',
      tags: ['用户语言', '配色'],
      content: '评论原文：求链接！这个配色也太温柔了吧，是奶油杏吗？还是燕麦色？我家里正好有一面白墙想刷。',
      url: 'https://www.xiaohongshu.com/explore/spring-herbarium',
      note: '用户自己会造词，比如「奶油杏」。评论区是配色词库的富矿。',
      batch: 'b1', stats: { likes: 1240, comments: 34, shares: 88 }, collectedAt: '2026-12-09 09:52', starred: false
    },
    {
      id: 'm10', platform: 'bili', type: 'comment', cover: 1,
      title: 'UP 的镜头语言真的绝，第三分钟那个转场我反复看了五遍。',
      author: '半格胶片',
      tags: ['影像分析', '用户语言'],
      content: '评论原文：UP 的镜头语言真的绝，第三分钟那个转场我反复看了五遍。从特写直接拉到全景，情绪是断的，但正因为断了才有点恍惚。',
      url: 'https://www.bilibili.com/video/BV1xx411c7xx',
      note: '用户能准确描述「情绪断掉」的观感，这类评论可用于内容复盘。',
      batch: 'b5', stats: { likes: 5800, comments: 96, shares: 420 }, collectedAt: '2026-12-09 08:20', starred: false
    },
    {
      id: 'm11', platform: 'douyin', type: 'article', cover: 2,
      title: '月薪三千也能有的生活质感',
      author: '阿屋的日常',
      tags: ['生活方式', '选题参考'],
      content: '不是买更多，而是把已经有的东西放对位置。一盏灯、一块桌布、一个固定的吃饭时间，质感是秩序感的外化。',
      url: 'https://www.douyin.com/video/7308xxxxx',
      note: '「质感是秩序感的外化」这句可以做封面文案。',
      batch: 'b4', stats: { likes: 88200, comments: 3120, shares: 15600 }, collectedAt: '2026-12-08 20:14', starred: false
    },
    {
      id: 'm12', platform: 'zhihu', type: 'article', cover: 3,
      title: '极简主义是不是一种新的消费陷阱？',
      author: '物与秩序',
      tags: ['观点', '选题参考', '长文'],
      content: '当你需要购买一整套「极简风格」的家居来证明自己极简时，极简就已经变成了另一种消费主义。真正的克制，往往是不需要被展示的。',
      url: 'https://www.zhihu.com/question/xxxx/answer/yyyy',
      note: '反常识切入，适合做一期「消费观察」的引子。',
      batch: 'b2', stats: { likes: 21400, comments: 1860, shares: 4200 }, collectedAt: '2026-12-08 18:33', starred: false
    }
  ],

  batches: [
    {
      id: 'br1', name: '医美赛道速扫 · 全渠道', platform: 'all', type: 'article', mode: 'api',
      status: 'done', collected: 8, total: 8, startedAt: '今天 10:40', duration: '12 分',
      owner: '林墨', filters: '关键词=医美||轻医美；点赞 ≥ 500；近 7 天',
      aiModel: 'glint-gpt-4-ai', promptVersion: 'v1.2'
    },
    {
      id: 'b1', name: '春日手作灵感 · 小红书', platform: 'xhs', type: 'article', mode: 'api',
      status: 'running', collected: 128, total: 300, startedAt: '今天 09:42', duration: '运行中',
      owner: '陈屿', filters: '关键词=春日手作；点赞 ≥ 500；近 30 天',
      aiModel: 'glint-gpt-4-ai', promptVersion: 'v1.2'
    },
    {
      id: 'b2', name: '竞品广告评论洞察', platform: 'all', type: 'comment', mode: 'api',
      status: 'done', collected: 1240, total: 1240, startedAt: '12-07 14:10', duration: '1 小时 12 分',
      owner: '陈屿', filters: '关键词=广告/投放；评论点赞 ≥ 50；全渠道',
      aiModel: 'glint-gpt-4-ai', promptVersion: 'v1.2'
    },
    {
      id: 'b3', name: '视觉灵感周采 #49', platform: 'all', type: 'article', mode: 'crawler',
      status: 'done', collected: 486, total: 486, startedAt: '12-06 10:00', duration: '48 分',
      owner: '林墨', filters: '关键词=排版/配色；收藏 ≥ 1000；近 7 天',
      aiModel: 'glint-gpt-4-ai', promptVersion: 'v1.2'
    },
    {
      id: 'b4', name: 'Z 世代文案库 · 抖音', platform: 'douyin', type: 'article', mode: 'api',
      status: 'failed', collected: 210, total: 500, startedAt: '12-05 20:30', duration: '中断',
      owner: '周野', filters: '关键词=生活质感；点赞 ≥ 10000',
      aiModel: 'glint-gpt-4-ai', promptVersion: 'v1.2'
    },
    {
      id: 'b5', name: '播客选题池 · B 站', platform: 'bili', type: 'article', mode: 'crawler',
      status: 'paused', collected: 88, total: 200, startedAt: '12-04 11:05', duration: '已暂停 2 天',
      owner: '苏晚', filters: '关键词=影像/叙事；播放 ≥ 50000',
      aiModel: 'glint-claude-review', promptVersion: 'v1.0'
    }
  ],

  tools: [
    {
      id: 't1', name: '小红书开放平台 API', vendor: '小红书 · 官方', kind: 'api', platform: 'xhs',
      status: 'ok', success: 99.2, calls: '128.4k', lastRun: '3 分钟前', enabled: true,
      note: '官方接口，限流 60 次/分钟，支持笔记与评论分页。',
      config: { baseUrl: 'https://open.xiaohongshu.com/api', key: 'xhs_live_••••••8f2a', limit: 60, concurrency: 4, proxy: false }
    },
    {
      id: 't2', name: '抖音数据 API', vendor: '蝉妈妈 · 第三方', kind: 'api', platform: 'douyin',
      status: 'ok', success: 97.8, calls: '96.2k', lastRun: '12 分钟前', enabled: true,
      note: '第三方聚合接口，评论字段较全，注意配额消耗。',
      config: { baseUrl: 'https://api.chanmama.com/v3', key: 'cm_live_••••••21bc', limit: 120, concurrency: 6, proxy: false }
    },
    {
      id: 't3', name: '微博热搜采集器', vendor: '自建 · Playwright', kind: 'crawler', platform: 'weibo',
      status: 'ok', success: 94.1, calls: '41.7k', lastRun: '1 小时前', enabled: true,
      note: '无头浏览器采集，已接入住宅代理池，夜间成功率更高。',
      config: { baseUrl: 'https://s.weibo.com', key: 'cookie_••••••9d31', limit: 30, concurrency: 2, proxy: true }
    },
    {
      id: 't4', name: 'B 站视频解析器', vendor: '自建 · Playwright', kind: 'crawler', platform: 'bili',
      status: 'warn', success: 88.4, calls: '27.3k', lastRun: '26 分钟前', enabled: true,
      note: '验证码拦截率上升，建议降低并发或更换代理节点。',
      config: { baseUrl: 'https://www.bilibili.com', key: 'cookie_••••••4a07', limit: 20, concurrency: 2, proxy: true }
    },
    {
      id: 't5', name: '住宅代理池', vendor: 'IPIDEA', kind: 'infra', platform: 'all',
      status: 'ok', success: 99.9, calls: '312.5k', lastRun: '实时', enabled: true,
      note: '全球节点 42 个，当前可用率 99.9%，按流量计费。',
      config: { baseUrl: 'https://proxy.ipidea.io', key: 'ipidea_••••••7c55', limit: 0, concurrency: 32, proxy: true }
    },
    {
      id: 't6', name: '通用正文抽取器', vendor: 'Readability + LLM', kind: 'parser', platform: 'all',
      status: 'ok', success: 98.6, calls: '88.1k', lastRun: '5 分钟前', enabled: true,
      note: '负责把网页正文、作者、发布时间结构化，失败自动重试。',
      config: { baseUrl: 'internal://parser', key: '—', limit: 0, concurrency: 8, proxy: false }
    }
  ],

  users: [
    { id: 'u1', name: '林墨', email: 'lin.mo@glint.studio', role: 'admin', status: 'active', lastLogin: '在线', online: true }
  ],

  roles: {
    admin:    { label: '超级管理员', desc: '全部权限，可管理用户与工具', perms: ['library.view', 'library.write', 'collect.view', 'collect.run', 'batch.view', 'tools.manage', 'users.manage'] },
    operator: { label: '采集运营',   desc: '负责采集任务与工具配置',     perms: ['library.view', 'library.write', 'collect.view', 'collect.run', 'batch.view', 'tools.manage'] },
    editor:   { label: '内容编辑',   desc: '整理与标注素材',             perms: ['library.view', 'library.write', 'batch.view'] },
    viewer:   { label: '只读访客',   desc: '仅浏览素材与批次',           perms: ['library.view', 'batch.view'] }
  },

  permDefs: [
    { key: 'library.view', label: '查看素材库',        hint: '检索、筛选、查看素材详情' },
    { key: 'library.write', label: '维护素材',          hint: '新增素材、编辑标签与备注' },
    { key: 'collect.view', label: '配置采集任务',      hint: '选择渠道、设置筛选条件' },
    { key: 'collect.run',  label: '执行采集与调度',    hint: '启动批次、暂停或重跑任务' },
    { key: 'batch.view',   label: '查看采集批次',      hint: '查看批次进度与明细' },
    { key: 'tools.manage', label: '配置采集工具',      hint: '管理 API、爬虫与代理设置' },
    { key: 'users.manage', label: '管理用户与权限',    hint: '添加、修改与删除用户，分配角色' }
  ],

  platformDist: [
    { id: 'xhs', count: 428 }, { id: 'douyin', count: 312 }, { id: 'bili', count: 206 },
    { id: 'weibo', count: 118 }, { id: 'zhihu', count: 96 }, { id: 'wx', count: 52 }
  ],

  weekly: [
    { label: '12-03', value: 86 }, { label: '12-04', value: 124 }, { label: '12-05', value: 168 },
    { label: '12-06', value: 144 }, { label: '12-07', value: 212 }, { label: '12-08', value: 196 },
    { label: '12-09', value: 236 }
  ],

  totalMaterials: 1248,

  /* 各渠道可用的筛选维度：不同平台关注点不同，采集时按需增删 */
  filterSchema: {
    xhs: {
      article: [
        { key: 'keyword',  label: '关键词',     type: 'text',   ph: '如：春日手作', required: true },
        { key: 'noteType', label: '笔记类型',   type: 'select', options: ['不限', '图文', '视频'] },
        { key: 'likes',    label: '点赞数 ≥',   type: 'number', unit: '赞' },
        { key: 'collects', label: '收藏数 ≥',   type: 'number', unit: '藏' },
        { key: 'comments', label: '评论数 ≥',   type: 'number', unit: '评' },
        { key: 'publish',  label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '评论关键词', type: 'text',   ph: '如：求链接', required: true },
        { key: 'likes',   label: '评论点赞 ≥', type: 'number', unit: '赞' },
        { key: 'publish', label: '评论时间',   type: 'daterange' },
        { key: 'sub',     label: '包含子评论', type: 'select', options: ['包含', '不包含'] }
      ]
    },
    douyin: {
      article: [
        { key: 'keyword', label: '关键词',     type: 'text',   ph: '如：生活质感', required: true },
        { key: 'likes',   label: '点赞数 ≥',   type: 'number', unit: '赞' },
        { key: 'comments',label: '评论数 ≥',   type: 'number', unit: '评' },
        { key: 'shares',  label: '转发量 ≥',   type: 'number', unit: '转' },
        { key: 'duration',label: '视频时长',   type: 'select', options: ['不限', '15 秒内', '15–60 秒', '1–3 分钟', '3 分钟以上'] },
        { key: 'publish', label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '评论关键词', type: 'text',   ph: '如：想辞职', required: true },
        { key: 'likes',   label: '评论点赞 ≥', type: 'number', unit: '赞' },
        { key: 'shares',  label: '转发量 ≥',   type: 'number', unit: '转' },
        { key: 'publish', label: '评论时间',   type: 'daterange' }
      ]
    },
    bili: {
      article: [
        { key: 'keyword', label: '关键词',     type: 'text',   ph: '如：赛博朋克', required: true },
        { key: 'views',   label: '播放量 ≥',   type: 'number', unit: '播' },
        { key: 'likes',   label: '点赞数 ≥',   type: 'number', unit: '赞' },
        { key: 'coins',   label: '投币数 ≥',   type: 'number', unit: '币' },
        { key: 'zone',    label: '分区',       type: 'select', options: ['不限', '影视', '知识', '生活', '设计·创意'] },
        { key: 'publish', label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '评论关键词', type: 'text',   ph: '如：镜头语言', required: true },
        { key: 'likes',   label: '评论点赞 ≥', type: 'number', unit: '赞' },
        { key: 'publish', label: '评论时间',   type: 'daterange' }
      ]
    },
    weibo: {
      article: [
        { key: 'keyword', label: '关键词',     type: 'text',   ph: '如：国产设计', required: true },
        { key: 'topic',   label: '话题',       type: 'text',   ph: '如：#设计观察#' },
        { key: 'reposts', label: '转发量 ≥',   type: 'number', unit: '转' },
        { key: 'comments',label: '评论数 ≥',   type: 'number', unit: '评' },
        { key: 'likes',   label: '点赞数 ≥',   type: 'number', unit: '赞' },
        { key: 'publish', label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '评论关键词', type: 'text',   ph: '如：审美', required: true },
        { key: 'likes',   label: '评论点赞 ≥', type: 'number', unit: '赞' },
        { key: 'reposts', label: '转发量 ≥',   type: 'number', unit: '转' },
        { key: 'publish', label: '评论时间',   type: 'daterange' }
      ]
    },
    zhihu: {
      article: [
        { key: 'keyword', label: '关键词',     type: 'text',   ph: '如：极简主义', required: true },
        { key: 'form',    label: '内容形式',   type: 'select', options: ['不限', '回答', '文章', '想法'] },
        { key: 'upvotes', label: '赞同数 ≥',   type: 'number', unit: '赞' },
        { key: 'comments',label: '评论数 ≥',   type: 'number', unit: '评' },
        { key: 'publish', label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '评论关键词', type: 'text',   ph: '如：消费陷阱', required: true },
        { key: 'upvotes', label: '评论赞同 ≥', type: 'number', unit: '赞' },
        { key: 'publish', label: '评论时间',   type: 'daterange' }
      ]
    },
    wx: {
      article: [
        { key: 'account', label: '公众号',     type: 'text',   ph: '如：纸面 Zine' },
        { key: 'keyword', label: '关键词',     type: 'text',   ph: '如：独立杂志', required: true },
        { key: 'reads',   label: '阅读量 ≥',   type: 'number', unit: '读' },
        { key: 'wows',    label: '在看数 ≥',   type: 'number', unit: '看' },
        { key: 'publish', label: '发布时间',   type: 'daterange' }
      ],
      comment: [
        { key: 'keyword', label: '留言关键词', type: 'text',   ph: '如：订阅', required: true },
        { key: 'likes',   label: '留言点赞 ≥', type: 'number', unit: '赞' },
        { key: 'publish', label: '留言时间',   type: 'daterange' }
      ]
    }
  },

  /* ============= 条件预设 ============= */
  presets: [
    {
      id: 'p1', name: '医美赛道速扫', icon: 'plus', color: '#d0755f',
      scope: 'article', channels: ['xhs', 'douyin', 'weibo'],
      desc: '锁定医美/轻医美/皮肤管理相关内容，跑 7 天窗口',
      filter: { keyword: '医美||轻医美||皮肤管理', likes: 500, publish: '近 7 天' },
      author: '陈屿', createdAt: '2026-12-06', runs: 14
    },
    {
      id: 'p2', name: '高赞情绪评论库', icon: 'plus', color: '#5d7d6f',
      scope: 'comment', channels: ['douyin', 'weibo', 'xhs'],
      desc: '抓取高赞评论里的用户语言，用于文案参考',
      filter: { keyword: '', likes: 2000, publish: '近 30 天', notes: '关键词留空抓全场' },
      author: '林墨', createdAt: '2026-11-22', runs: 32
    },
    {
      id: 'p3', name: 'B 站热门选题池', icon: 'plus', color: '#2c5f8a',
      scope: 'article', channels: ['bili'],
      desc: '单分区 + 高播放门槛，快速得到可做播客/短视频的选题',
      filter: { keyword: '', zone: '设计·创意', views: 50000, publish: '近 14 天' },
      author: '苏晚', createdAt: '2026-12-01', runs: 9
    },
    {
      id: 'p4', name: '国货品牌观察', icon: 'plus', color: '#a9772a',
      scope: 'article', channels: ['zhihu', 'weibo', 'wx'],
      desc: '围绕国货/新消费/供应链三条主线收集深度长文',
      filter: { keyword: '国货||新消费||供应链', publish: '近 30 天', upvotes: 300 },
      author: '周野', createdAt: '2026-11-15', runs: 21
    },
    {
      id: 'p6', name: 'Z 世代生活质感', icon: 'plus', color: '#4e7a4e',
      scope: 'article', channels: ['douyin', 'xhs'],
      desc: '高质量短视频：月薪三千也能有的生活质感',
      filter: { keyword: '质感||生活方式', likes: 10000, publish: '近 7 天' },
      author: '顾青', createdAt: '2026-12-07', runs: 3
    }
  ],

  /* ============= 采集审核：原始结果队列 ============= */
  /* 状态流转：queued → ai_pass / ai_fail → human_ok / human_drop → library */
  reviewQueue: [
    { id: 'r1', title: '医美科普要做的第一件事：把风险说清楚', platform: 'xhs',  type: 'article', author: '皮肤科医生陈', cover: 1,
      content: '任何医美项目的第一步都不是选项目，而是清楚地知道它的风险在哪里。打玻尿酸之前，至少要了解这三件事：注射层次、血管位置、以及医生的回抽习惯。',
      url: 'https://xhs.com/explore/abc', stats: { likes: 42100, comments: 612, shares: 342 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 11:02',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.93, reason: '与医美赛道高度匹配，内容有信息密度，适合入素材库。', suggestedTags: ['医美', '风险提示', '专业科普'], ranAt: '2026-12-09 11:02' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r2', title: '玻尿酸翻车现场，这些照片能发朋友圈吗？', platform: 'douyin', type: 'article', author: '阿喵的变美日记', cover: 4,
      content: '第三次打玻尿酸，这次翻车了。第一天肿成发面馒头，医生说这是正常的「组织反应」，可我看着镜子里的自己真的吓一跳。想提醒所有女生：打完立刻冰敷，不要揉，不要平躺。',
      url: 'https://douyin.com/video/xxx', stats: { likes: 88200, comments: 1120, shares: 980 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 11:01',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.88, reason: '真实体验 + 风险提醒，评论区话题度高。', suggestedTags: ['医美', '翻车案例', '真实体验'], ranAt: '2026-12-09 11:01' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r3', title: '医美机构员工内部培训资料流出', platform: 'weibo',  type: 'article', author: '匿名爆料人', cover: 3,
      content: '某医美连锁集团的一线销售话术 PDF 被泄露。里面明确提到：「高客单价客户要先做信任铺垫，不要上来就讲价格」「让客户觉得你比她懂美」。',
      url: 'https://weibo.com/xxxxx', stats: { likes: 12400, comments: 220, shares: 680 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 11:00',
      ai: { status: 'fail', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.41, reason: '疑似侵权/爆料类内容，版权风险较高，建议不入库。', suggestedTags: [], ranAt: '2026-12-09 11:00' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r4', title: '想做医美又怕踩坑？先看完这 10 条行业真相', platform: 'xhs',  type: 'article', author: '医美说', cover: 2,
      content: '1. 没有「永久」效果；2. 医生比项目重要；3. 贵不一定好，但便宜大概率有坑；4. 面诊看三证：医师执业证、机构执业证、营业执照……',
      url: 'https://xhs.com/explore/def', stats: { likes: 56800, comments: 980, shares: 1820 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 10:58',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.91, reason: '结构化清单 + 覆盖全面，适合做选题参考。', suggestedTags: ['医美', '避坑指南', '长文'], ranAt: '2026-12-09 10:58' },
      human: { status: 'ok',     tags: ['医美', '避坑指南', '长文'], note: '结构非常清晰，可以做专栏第 1 期。' }
    },
    { id: 'r5', title: '今天分享我做热玛吉的第 30 天', platform: 'douyin', type: 'article', author: '美乐蒂变美日记', cover: 5,
      content: '第 30 天，明显觉得法令纹浅了一点，但痛感真的超预期。给同样纠结的姐妹一个参考：如果你怕疼，考虑射频；如果你怕恢复期，考虑 Fotona。',
      url: 'https://douyin.com/video/yyy', stats: { likes: 66200, comments: 760, shares: 1200 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 10:55',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.84, reason: '时间序列记录 + 竞品对比，用户视角真实。', suggestedTags: ['医美', '热玛吉', '真实体验'], ranAt: '2026-12-09 10:55' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r6', title: '【直播回放】XX 医美周年庆大促', platform: 'douyin', type: 'article', author: 'XX医美直播间', cover: 7,
      content: '本场直播包含：玻尿酸 399、热玛吉 2999、光子嫩肤 199，全程 3 小时，回放有效 7 天。',
      url: 'https://douyin.com/live/zzz', stats: { likes: 9800, comments: 320, shares: 180 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 10:50',
      ai: { status: 'fail', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.22, reason: '纯促销直播回放，无实质信息密度。', suggestedTags: [], ranAt: '2026-12-09 10:50' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r7', title: '刷到这条的时候正好在地铁上，突然就想做医美了。', platform: 'douyin', type: 'comment', author: '不吃饭的小仙女', cover: 4,
      content: '评论原文：刷到这条的时候正好在地铁上，突然就想做医美了。结果下一站到站还是老老实实去上班了，成年人的变美勇气大概只有三分钟。',
      url: 'https://douyin.com/video/xxx', stats: { likes: 22600, comments: 412, shares: 560 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 10:45',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.86, reason: '高赞评论 + 情绪浓度高，可做情绪文案参考。', suggestedTags: ['情绪文案', '医美', '用户语言'], ranAt: '2026-12-09 10:45' },
      human: { status: 'pending', tags: [], note: '' }
    },
    { id: 'r8', title: '医美机构获客成本调研：小红书 420/人，抖音 680/人', platform: 'zhihu', type: 'article', author: 'Maggie 观察局', cover: 3,
      content: '通过三家头部医美机构的采购后台数据交叉验证，2026 Q3 平均线索成本：小红书 420，抖音 680，知乎 1100，公众号 320。线索到店转化率约 18%。',
      url: 'https://zhihu.com/question/xxx/answer/yyy', stats: { likes: 32100, comments: 480, shares: 1200 },
      presetId: 'p1', batchId: 'br1', createdAt: '2026-12-09 10:40',
      ai: { status: 'pass', model: 'glint-gpt-4-ai', provider: 'OpenAI', modelVersion: 'gpt-4o-mini-2024-07-18', promptVersion: 'v1.2', promptSnapshot: AI_PROMPTS.v12, score: 0.95, reason: '有数据来源、有横向对比，非常适合做行业洞察。', suggestedTags: ['医美', '数据洞察', '获客'], ranAt: '2026-12-09 10:40' },
      human: { status: 'ok',     tags: ['医美', '数据洞察', '获客', '长文'], note: '数据来源要备注，避免被质疑。' }
    }
  ],

  /* ============= 模型管理 ============= */
  models: [
    {
      id: 'm1', name: 'glint-gpt-4-ai', vendor: 'OpenAI', kind: 'ai-screen',
      baseUrl: 'https://api.openai.com/v1/chat/completions',
      key: 'sk-proj••••••••••a1f3',
      modelName: 'gpt-4o-mini',
      status: 'ok', success: 99.1, calls: '12.8k', cost: '¥236.2', lastRun: '2 分钟前',
      enabled: true,
      purpose: 'AI 初筛：判断是否与任务相关、信息密度是否达标',
      systemPrompt: '你是内容初筛助手。根据任务关键词判断内容是否相关、信息密度如何、是否存在敏感风险。输出 JSON：{pass, score, reason, suggestedTags}。',
      params: { temperature: 0.3, maxTokens: 320 }
    },
    {
      id: 'm2', name: 'glint-claude-review', vendor: 'Anthropic', kind: 'human-assist',
      baseUrl: 'https://api.anthropic.com/v1/messages',
      key: 'sk-ant••••••••••f7b8',
      modelName: 'claude-3-5-sonnet',
      status: 'ok', success: 98.4, calls: '6.2k', cost: '¥412.7', lastRun: '12 分钟前',
      enabled: false,
      purpose: '人工复筛辅助：自动生成标签建议与备注草稿',
      systemPrompt: '你是内容编辑助手。根据一条素材的标题、正文、互动数据，建议 3-5 个标签，以及一句 40 字以内的编辑备注。',
      params: { temperature: 0.7, maxTokens: 200 }
    },
    {
      id: 'm4', name: 'glint-qwen-local', vendor: '阿里 · 本地部署', kind: 'ai-screen',
      baseUrl: 'http://127.0.0.1:11434/api/chat',
      key: '—',
      modelName: 'qwen2.5:7b',
      status: 'offline', success: 0, calls: '—', cost: '¥0.0', lastRun: '—',
      enabled: false,
      purpose: '本地兜底模型，内网环境可用',
      systemPrompt: '你是内容初筛助手……',
      params: { temperature: 0.3 }
    }
  ],

  /* ============= 开放 API 管理 ============= */
  apiKeys: [
    {
      id: 'ak1', name: '产品团队 · 周野的 BI 报表', key: 'glint_live_8f2a7c91',
      owner: '周野', createdAt: '2026-11-18', lastUsed: '2026-12-09 10:32',
      status: 'active', rateLimit: '60/分钟', scope: ['materials.read', 'materials.count'],
      requests: '3,412', errors: 7, quota: { total: 18000, used: 6240 }
    },
    {
      id: 'ak2', name: '外部合作方 · 小红书 MCN', key: 'glint_live_c4a8f0e2',
      owner: '对外 · 渠道合作', createdAt: '2026-12-01', lastUsed: '2026-12-09 08:10',
      status: 'active', rateLimit: '30/分钟', scope: ['materials.read'],
      requests: '960', errors: 23, quota: { total: 5000, used: 960 }
    },
    {
      id: 'ak3', name: '废弃 · 旧 BI 仪表盘', key: 'glint_live_deadbeef',
      owner: '林墨', createdAt: '2026-09-10', lastUsed: '2026-10-28 17:14',
      status: 'revoked', rateLimit: '30/分钟', scope: ['materials.read'],
      requests: '21,480', errors: 412, quota: { total: 0, used: 21480 }
    }
  ],

  apiEndpoints: [
    { method: 'GET',  path: '/api/v1/materials',          scope: 'materials.read',   desc: '分页查询素材库', params: 'keyword, platform, tag, page, size' },
    { method: 'GET',  path: '/api/v1/materials/{id}',      scope: 'materials.read',   desc: '获取单条素材详情', params: '-' },
    { method: 'GET',  path: '/api/v1/materials/count',     scope: 'materials.count',  desc: '统计素材数量（按平台/标签/时间）', params: 'platform, tag, start, end' }
  ]
};
