"use strict";

const icons = {
  chart: '<path d="M3 18h18M5 15l4-5 4 2 6-7M16 5h3v3"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  scan: '<path d="M4 8V5a1 1 0 0 1 1-1h3m8 0h3a1 1 0 0 1 1 1v3m0 8v3a1 1 0 0 1-1 1h-3m-8 0H5a1 1 0 0 1-1-1v-3m3-4h10m-8-3h6m-5 6h4"/>',
  radar: '<path d="M20.2 7A9 9 0 1 1 17 3.7M16.5 10A5 5 0 1 1 13 7l-.9 4.9L20 4"/><circle cx="12" cy="12" r="1"/>',
  clipboard: '<rect x="5" y="5" width="14" height="16" rx="2"/><rect x="8" y="3" width="8" height="4" rx="1" fill="var(--surface)"/><path d="m8 14 2 2 5-5"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .35 1.9l.06.06-1.8 1.8-.06-.06a1.7 1.7 0 0 0-1.9-.35 1.7 1.7 0 0 0-1 1.53V20.9H9.6v-1a1.7 1.7 0 0 0-1.06-1.55 1.7 1.7 0 0 0-1.88.36l-.05.05-1.8-1.8.05-.05a1.7 1.7 0 0 0 .35-1.9 1.7 1.7 0 0 0-1.52-1H3V9.6h.7a1.7 1.7 0 0 0 1.54-1.04 1.7 1.7 0 0 0-.35-1.88l-.07-.07 1.8-1.8.06.06a1.7 1.7 0 0 0 1.9.35A1.7 1.7 0 0 0 9.6 3.7V3H15v.7a1.7 1.7 0 0 0 1.04 1.55 1.7 1.7 0 0 0 1.88-.35l.07-.07 1.8 1.8-.07.07a1.7 1.7 0 0 0-.35 1.9A1.7 1.7 0 0 0 20.9 9.6h.1V14h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  database: '<ellipse cx="12" cy="5" rx="7" ry="3"/><path d="M5 5v14c0 1.7 3.1 3 7 3s7-1.3 7-3V5M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/>',
  chevronRight: '<path d="m9 6 6 6-6 6"/>',
  arrowRight: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  arrowLeft: '<path d="M20 12H5m6 6-6-6 6-6"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
  trend: '<path d="m3 17 6-6 4 4 7-8m-5 0h5v5"/>',
  pulse: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5"/>',
  bell: '<path d="M18 9a6 6 0 0 0-12 0c0 6-2 6-2 8h16c0-2-2-2-2-8m-8 11a2 2 0 0 0 4 0"/>',
  star: '<path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="m6 6 12 12M18 6 6 18"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2 6m2-11v5h-5"/>',
  spark: '<path d="m12 2 2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4L12 2Z"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 3v6m4-6v6"/>',
  external: '<path d="M13 5h6v6m0-6-9 9m7 0v5H5V7h5"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 8v5l3 2"/>',
};

const pages = {overview: "行情总览", screener: "选股评估", stock: "个股详情", watchlist: "自选与提醒", review: "信号复盘", settings: "设置"};
const signals = {entry: "关注买入", watch: "继续观察", exit: "减仓复核", unrated: "待分析"};
const boardLabels = {all: "全部 A 股", sh: "沪市", sz: "深市主板", cy: "创业板", bj: "北交所", etf: "ETF"};
const boardIndices = {
  sh: {name: "沪市", indexName: "上证指数", indexCode: "000001"},
  sz: {name: "深市主板", indexName: "深证成指", indexCode: "399001"},
  cy: {name: "创业板", indexName: "创业板指", indexCode: "399006"},
};
const pageSize = 40;
const refreshInterval = 45000;
const alertKinds = {above: "价格达到", below: "价格跌至"};
const planLines = {
  entry: {name: "入场", color: "#3f49b8", background: "#eeedff", dash: [6, 3]},
  target: {name: "目标", color: "#15755b", background: "#e8f6f0", dash: [3, 3]},
  stop: {name: "止损", color: "#a13852", background: "#fdf0f4", dash: [8, 3, 2, 3]},
};
const planStates = {ready: "条件计划", watch: "观察中", invalid: "条件失效", insufficient: "数据不足", unavailable: "暂不可用"};
const sizingStates = {ready: "样本达到门槛", insufficient: "样本不足", no_edge: "历史优势不足"};
const keyPortals = {
  openai: "https://platform.openai.com/api-keys",
  gemini: "https://aistudio.google.com/apikey",
  deepseek: "https://platform.deepseek.com/api_keys",
  qwen: {
    cn: "https://modelstudio.console.alibabacloud.com/cn-beijing/model/settings/api-key",
    intl: "https://modelstudio.console.alibabacloud.com/ap-southeast-1/model/settings/api-key",
  },
};
const dateTime = new Intl.DateTimeFormat("zh-CN", {dateStyle: "short", timeStyle: "medium", timeZone: "Asia/Shanghai", hour12: false});
const app = document.getElementById("app");
const dialog = document.getElementById("stock-search");
const publicView = document.querySelector('meta[name="stocl-public"]')?.content === "true";
const requestToken = document.querySelector('meta[name="stocl-request-token"]')?.content;
const state = {
  page: "overview", symbol: "", routeToken: 0, settings: null, screener: null, etfScreener: null, watch: null, screenerRequests: new Map(), quoteRequest: null,
  chart: {style: "line", range: 60, symbol: "", stock: null, showPlan: true},
  filters: {search: "", sector: "", etfExchange: "", signal: "", sort: "amount", board: "all", page: 1},
  seenEvents: new Set(), eventBaseline: false, browserAlerts: !publicView && localStorage.getItem("stocl-browser-alerts") === "on",
  analysis: new Map(), watchLoaded: false, chartCleanups: new Map(), stockStream: null, intradayRequest: null,
  pendingPlanAlerts: new Set(),
  search: {token: 0, addWatch: false, pending: false, unavailable: []},
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[char]);
}

function svg(name) {
  return '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    (icons[name] || "") + '</svg>';
}

function icon(name) { return svg(name); }
function hydrateIcons(root) {
  root.querySelectorAll("[data-icon]").forEach((target) => { target.innerHTML = icon(target.dataset.icon); });
}

function number(value, decimals = 2) {
  return isNumber(value) ? Number(value).toLocaleString("en-US", {minimumFractionDigits: decimals, maximumFractionDigits: decimals}) : "—";
}
function isEtf(...sources) {
  return sources.some((source) => source?.assetType === "etf" || source?.board === "etf" || source?.priceDecimals === 3);
}
function priceDecimals(...sources) {
  return isEtf(...sources) ? 3 : 2;
}
function price(value, ...sources) { return number(value, priceDecimals(...sources)); }
function exchangeLabel(exchange) {
  return {sh: "沪市", sse: "沪市", sz: "深市", szse: "深市", bj: "北交所", bse: "北交所"}[String(exchange ?? "").toLowerCase()] || exchange || "";
}
function isNumber(value) {
  return value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
}
function percent(value, signed = false) {
  if (!isNumber(value)) return "—";
  const v = Number(value);
  return (signed && v > 0 ? "+" : "") + number(v) + "%";
}
function direction(value) { return Number(value) > 0 ? "up" : Number(value) < 0 ? "down" : ""; }
function signed(value) { return '<span class="number ' + direction(value) + '">' + percent(value, true) + '</span>'; }
function amount(value) {
  if (!isNumber(value)) return "—";
  if (Math.abs(value) >= 1e8) return number(value / 1e8) + " 亿";
  if (Math.abs(value) >= 1e4) return number(value / 1e4) + " 万";
  return number(value, 0);
}
function time(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? escapeHtml(value) : escapeHtml(dateTime.format(date));
}

async function api(path, method = "GET", data) {
  const headers = {};
  if (data !== undefined) headers["Content-Type"] = "application/json";
  if (requestToken && method !== "GET") headers["X-Stocl-Request-Token"] = requestToken;
  const response = await fetch("/api" + path, {
    method, cache: "no-store", headers,
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const payload = response.status === 204 ? {} : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "请求失败（" + response.status + "）");
  return payload;
}

function toast(message, error = false) {
  const element = document.createElement("p");
  element.className = "toast" + (error ? " error" : "");
  element.textContent = message;
  document.getElementById("toasts").append(element);
  setTimeout(() => element.remove(), 4600);
}

function button(label, attrs = "", symbol = "", emphasis = "") {
  return '<button type="button" class="button ' + emphasis + '" ' + attrs + '>' + (symbol ? icon(symbol) : "") + escapeHtml(label) + '</button>';
}
function dateLabel(value, label = "数据日期") {
  return value ? '<span class="context-date">' + icon("calendar") + escapeHtml(label) + " " + escapeHtml(value) + '</span>' : "";
}
function heading(title, note, action = "") {
  return '<div class="page-heading"><div><h1>' + escapeHtml(title) + '</h1><p>' + escapeHtml(note) + '</p></div>' +
    (action ? '<div class="heading-actions">' + action + '</div>' : "") + '</div>';
}
function metric(label, value, note, symbol, extraClass = "") {
  return '<article class="metric"><div class="metric-top"><span>' + escapeHtml(label) + '</span><span class="metric-icon">' + icon(symbol) +
    '</span></div><strong class="number ' + extraClass + '">' + value + '</strong><p>' + escapeHtml(note) + '</p></article>';
}
function textLink(href, label, imageName = "arrowRight") {
  return '<a class="text-link" href="' + href + '">' + icon(imageName) + escapeHtml(label) + '</a>';
}
function stockHref(symbol) { return "#stock/" + encodeURIComponent(symbol); }
function boardHref(board) { return board && board !== "all" ? "#screener/" + encodeURIComponent(board) : "#screener"; }
function badge(status) {
  return '<span class="badge ' + (status === "unrated" ? "neutral" : signals[status] ? status : "neutral") + '">' + escapeHtml(signals[status] || status || "—") + '</span>';
}
function stockLink(row) {
  return '<a class="stock-link" href="' + stockHref(row.symbol) + '"><strong>' + escapeHtml(row.name || row.symbol) + '</strong><small>' + escapeHtml(row.symbol) + (isEtf(row) ? " · ETF" : "") + '</small></a>';
}
function selectOptions(entries, selected) {
  return entries.map(([value, label]) => '<option value="' + escapeHtml(value) + '"' + (String(selected) === String(value) ? " selected" : "") + '>' + escapeHtml(label) + '</option>').join("");
}
function message(text, error = false) {
  return '<p class="notice' + (error ? ' error' : '') + '" role="status">' + escapeHtml(text) + '</p>';
}

function updateMarketStatus(snapshot) {
  const session = snapshot.market?.session;
  const node = document.getElementById("top-market");
  const label = {open: "交易中", break: "午间休市", closed: "已休市"}[session] || "在线行情";
  node.classList.toggle("live", session === "open" && !snapshot.market?.stale);
  node.innerHTML = "<i></i>" + label;
  document.getElementById("sidebar-status").textContent = snapshot.market?.stale ? "使用最近可用行情" : "在线行情数据";
}

function disposeChart(id) {
  if (id) {
    state.chartCleanups.get(id)?.();
    state.chartCleanups.delete(id);
  } else {
    state.chartCleanups.forEach((close) => close());
    state.chartCleanups.clear();
  }
}

function show(content, token = state.routeToken) {
  if (token !== state.routeToken) return false;
  disposeChart();
  app.innerHTML = content;
  app.setAttribute("aria-busy", "false");
  hydrateIcons(app);
  return true;
}

function screenerCache(board) { return board === "etf" ? "etfScreener" : "screener"; }

async function getScreener(refresh = false, board = "all") {
  const store = screenerCache(board);
  const cached = state[store];
  if (!refresh && cached && Date.now() - cached.receivedAt < refreshInterval) return cached;
  if (state.screenerRequests.has(store)) return state.screenerRequests.get(store);
  const request = api(board === "etf" ? "/screener?board=etf" : "/screener").then((result) => {
    state[store] = {...result, receivedAt: Date.now()};
    if (board !== "etf" || (state.page === "screener" && state.filters.board === "etf")) updateMarketStatus(result);
    return state[store];
  }).finally(() => { state.screenerRequests.delete(store); });
  state.screenerRequests.set(store, request);
  return request;
}

function notifyEvents(data) {
  const events = data.events || [];
  for (const event of events) {
    const key = String(event.id);
    if (state.seenEvents.has(key)) continue;
    state.seenEvents.add(key);
    if (!state.eventBaseline || !state.browserAlerts || !("Notification" in window) || Notification.permission !== "granted") continue;
    try {
      new Notification("Stocl · 行情提醒", {body: (event.symbol || "") + " " + (event.reason || ""), tag: key});
    } catch {
      toast((event.symbol || "") + " " + (event.reason || ""));
    }
  }
  state.eventBaseline = true;
}

async function requestWatch(check = false) {
  if (publicView) return null;
  const snapshot = await api("/watchlist" + (check ? "/check" : ""), check ? "POST" : "GET");
  state.watch = snapshot;
  notifyEvents(snapshot);
  state.watchLoaded = true;
  return snapshot;
}

function tableRows(rows, empty = "当前股票池没有匹配的结果。", watchActions = false) {
  if (rows.length === 0) return '<tr><td colspan="' + (watchActions ? 9 : 8) + '" class="table-empty">' + escapeHtml(empty) + '</td></tr>';
  return rows.map((row) => '<tr><td>' + stockLink(row) + '</td><td>' + escapeHtml(isEtf(row) ? exchangeLabel(row.exchange) || row.boardLabel || "ETF" : row.boardLabel || boardLabels[row.board] || row.sector || "—") + '</td><td class="number">' + price(row.price, row) +
    (row.stale && isNumber(row.price) ? '<small class="table-quote-state">最近可用</small>' : '') + '</td><td>' + signed(row.changePct) + '</td><td class="number">' + amount(row.amount) +
    '</td><td class="score">' + number(row.score, 1) + '</td><td>' + badge(row.status || "unrated") +
    '</td><td>' + textLink(stockHref(row.symbol), "详情", "chevronRight") + '</td>' +
    (watchActions ? '<td>' + watchToggle(row.symbol, true) + '</td>' : "") + '</tr>').join("");
}
const tableHeaders = '<th scope="col">股票</th><th scope="col">市场</th><th scope="col">最新价</th><th scope="col">涨跌幅</th><th scope="col">成交额（元）</th><th scope="col">日线评分</th><th scope="col">策略信号</th><th scope="col">分析</th>';
function watchToggle(symbol, compact = false) {
  const isWatched = state.watch?.items?.some((item) => item.symbol === symbol);
  const label = isWatched ? "移除自选" : "加入自选";
  const attrs = 'data-watch-symbol="' + escapeHtml(symbol) + '" data-watched="' + Boolean(isWatched) + '"';
  return compact
    ? '<button type="button" class="icon-button' + (isWatched ? ' active' : '') + '" aria-label="' + label + '" title="' + label + '" ' + attrs + '>' + icon("star") + '</button>'
    : button(label, attrs, "star");
}

function watchPreview(data, error) {
  if (error) return '<div class="watch-preview">' + message(error, true) + '</div>';
  const watchRows = data?.items || [];
  if (!watchRows.length) return '<div class="watch-preview"><p class="empty-small">添加股票或 ETF 到自选后，可在这里查看报价和提醒。</p>' +
    textLink("#watchlist", "前往自选") + '</div>';
  return '<div class="watch-preview">' + watchRows.slice(0, 4).map((item) => {
    const quote = data.quotes?.[item.symbol];
    return '<a href="' + stockHref(item.symbol) + '"><span><strong>' + escapeHtml(item.name || item.symbol) + '</strong><small>' + escapeHtml(item.symbol) +
      '</small></span><span class="right"><strong class="number">' + price(quote?.price, watchAsset(data, item.symbol)) + '</strong><small>' + signed(quote?.changePct) +
      (quote?.stale ? " · 延迟" : "") + '</small></span></a>';
  }).join("") + '</div>';
}

function usablePlanLines(plan) {
  return (plan?.lines || []).filter((line) => Object.hasOwn(planLines, line.kind) && isNumber(line.price) && Number(line.price) > 0);
}

function chartBarsOnPlanBasis(snapshot) {
  const bars = snapshot.bars || [];
  if (snapshot.pricePlan?.swing?.basis !== "adjusted_to_latest") return {bars, caption: ""};
  const latest = bars.at(-1);
  const anchor = latest?.close > 0 && latest?.adjustedClose > 0 ? Number(latest.close) / Number(latest.adjustedClose) : null;
  if (!anchor) return {bars, caption: "缺少最新复权因子，图表沿用原始价格。"};
  let rawFallback = false;
  const converted = bars.map((bar) => {
    const factor = bar.close > 0 && bar.adjustedClose > 0 ? Number(bar.adjustedClose) / Number(bar.close) * anchor : null;
    if (!factor || ![bar.open, bar.high, bar.low, bar.close].every(isNumber)) {
      rawFallback = true;
      return bar;
    }
    return {...bar, open: bar.open * factor, high: bar.high * factor, low: bar.low * factor, close: bar.close * factor};
  });
  return {bars: converted, caption: rawFallback ? "历史行情对齐至最新价格口径；缺少复权数据的交易日沿用原始价。" : "历史行情已对齐至最新价格口径。"};
}

function chartButtons(showPlanControl = false) {
  return '<div class="chart-controls"><div class="segments" aria-label="图表区间">' +
    [[20, "20 日"], [60, "60 日"], [120, "120 日"], [0, "全部"]].map(([value, label]) => '<button type="button" data-range="' + value +
      '" aria-pressed="' + (state.chart.range === value) + '">' + label + '</button>').join("") +
    '</div><div class="segments" aria-label="图表类型">' + [["line", "走势"], ["candle", "K 线"]].map(([value, label]) => '<button type="button" data-style="' + value +
      '" aria-pressed="' + (state.chart.style === value) + '">' + label + '</button>').join("") + '</div>' +
    (showPlanControl ? button("计划线", 'data-action="toggle-plan" aria-pressed="' + state.chart.showPlan + '"', "layers", "plan-toggle") : "") + '</div>';
}
function chartMarkup(stock, detail = false) {
  const row = stock?.stock;
  if (!row || !stock.bars?.length) return '<div class="panel-body"><p class="empty-small">暂时没有可绘制的历史行情。</p></div>';
  const last = stock.bars.at(-1);
  const priceLabel = detail ? "" : '<div class="chart-price"><strong>' + price(row.dailyClose ?? last.close, row, stock) + '</strong>' + signed(row.dailyChangePct) + '<span class="fine-print">日线收盘</span></div>';
  const levels = detail ? usablePlanLines(stock.pricePlan) : [];
  const legend = levels.length ? '<div class="plan-legend" id="plan-legend"' + (state.chart.showPlan ? '' : ' hidden') + '>' +
    levels.map((line) => '<span class="plan-color ' + escapeHtml(line.kind) + '"><i aria-hidden="true"></i>' +
      planLines[line.kind].name + ' <strong class="number">' + price(line.price, stock.pricePlan, row, stock) + ' 元</strong></span>').join("") +
    '<p class="fine-print" id="chart-plan-note" hidden></p></div>' : "";
  return '<div class="panel-body">' + priceLabel + '<div class="chart-wrap"><canvas id="main-chart" role="img" aria-label="' + escapeHtml(row.name || row.symbol) +
    '的历史价格图' + (levels.length ? '" aria-describedby="plan-legend' : '') + '"></canvas><output class="chart-tooltip" id="chart-tooltip" hidden></output></div>' + legend +
    (detail && state.chart.basisCaption ? '<p class="fine-print chart-basis">' + escapeHtml(state.chart.basisCaption) + '</p>' : '') + '</div>';
}

async function overview(token) {
  const [listed, watched] = await Promise.allSettled([getScreener(), requestWatch()]);
  if (listed.status === "rejected") throw listed.reason;
  if (token !== state.routeToken) return;
  const data = listed.value;
  const watch = watched.status === "fulfilled" ? watched.value : null;
  const watchError = watched.status === "rejected" ? watched.reason.message : "";
  const sorted = sortedRows(data.rows || [], "amount");
  const sentry = sorted.find((row) => isNumber(row.price));
  state.chart.stock = null;
  state.chart.symbol = sentry?.symbol || "";
  state.chart.basisBars = null;
  state.chart.basisCaption = "";
  const marketDescription = publicView ? "查看沪深京 A 股行情和主要指数走势。" : "跟踪沪深京 A 股行情、主要指数走势和自选提醒。";
  const watchPanel = publicView ? "" :
    '<section class="panel"><div class="panel-head"><div><h2>我的自选</h2><p>查看报价和盯价规则</p></div>' + textLink("#watchlist", "管理自选") + '</div>' +
    '<div id="overview-watch">' + watchPreview(watch, watchError) + '</div></section>';
  show(heading("行情总览", marketDescription,
    '<span class="context-date" id="market-as-of">' + marketStamp(data.quoteTime || data.asOf) + '</span>' + button("刷新行情", 'data-action="refresh-market"', "refresh")) +
    '<p class="notice market-notice" id="market-message" role="status"></p><section class="board-grid" id="board-overview" aria-label="主要市场指数">' + boardCards(data.boards) + '</section>' +
    '<section class="metric-grid' + (publicView ? ' market-metrics-public' : '') + '" id="market-metrics" aria-label="全 A 行情概况">' + overviewMetrics(data, watch) + '</section>' +
    (publicView ? "" : '<div class="overview-grid">') +
    '<section class="panel" id="overview-chart"><div class="panel-head"><h2>个股历史价格</h2></div><div class="panel-body"><p class="empty-small">' +
    (sentry ? '正在读取最新已完成日线…' : '等待可用个股行情。') + '</p></div></section>' + watchPanel + (publicView ? "" : '</div>') +
    '<section class="panel"><div class="panel-head"><div><h2>成交额排行</h2><p>当前市场快照</p></div>' + textLink("#screener", "查看全 A 股") +
    '</div><div class="table-wrap"><table><thead><tr>' + tableHeaders + '</tr></thead><tbody id="market-ranking">' + tableRows(sorted.slice(0, 6)) + '</tbody></table></div></section>', token);
  if (!sentry) return;
  let snapshot = null;
  let historyError = "";
  try { snapshot = await api("/stocks/" + encodeURIComponent(sentry.symbol)); }
  catch (err) { historyError = err.message; }
  if (token !== state.routeToken) return;
  const chart = document.getElementById("overview-chart");
  if (!chart) return;
  state.chart.stock = snapshot;
  const title = '<span class="chart-title"><h2>' + escapeHtml(sentry.name || sentry.symbol) + '</h2><small>' + escapeHtml(sentry.symbol) + '</small></span><p>' + escapeHtml(snapshot?.historySource || "已完成日线") + '</p>';
  chart.innerHTML = '<div class="panel-head"><div>' + title + '</div>' + (snapshot?.bars?.length ? chartButtons() : '') + '</div>' +
    (historyError ? '<div class="panel-body">' + message(historyError, true) + '</div>' : chartMarkup(snapshot));
  renderPriceChart();
}

function marketStamp(value) {
  return value ? icon("clock") + (String(value).includes("T") ? time(value) : escapeHtml(value)) : "行情时间暂无";
}

function quoteCaption(quote) {
  if (!isNumber(quote?.price)) return "暂无可用报价";
  return [quote.stale ? "最近可用" : "", quote.source, quote.quoteTime ? time(quote.quoteTime) : "行情时间暂无"].filter(Boolean).map(escapeHtml).join(" · ");
}

function boardCards(boards = []) {
  return Object.entries(boardIndices).map(([id, definition]) => {
    const row = (Array.isArray(boards) ? boards.find((board) => board.id === id) : boards?.[id]) || {};
    return '<a class="panel board-card" href="' + boardHref(id) + '"><div class="board-card-top"><div><h2>' +
      escapeHtml(row.indexName || row.name || definition.indexName) + '</h2><p>' + escapeHtml(row.label || definition.name) + ' · ' + escapeHtml(row.indexCode || row.symbol || definition.indexCode) +
      '</p></div><span class="board-card-icon">' + icon("trend") + '</span></div><div class="board-quote"><strong class="number">' + number(row.price) + '</strong>' +
      signed(row.changePct) + '</div><div class="board-card-foot"><small>' + quoteCaption(row) + '</small>' + icon("chevronRight") + '</div></a>';
  }).join("");
}

function overviewMetrics(data, watch) {
  const {rows = [], market = {}} = data;
  const available = rows.filter((row) => isNumber(row.price));
  const upCount = market.up ?? available.filter((row) => row.changePct > 0).length;
  const downCount = market.down ?? available.filter((row) => row.changePct < 0).length;
  const valueRows = available.filter((row) => isNumber(row.amount));
  const turnover = market.amount ?? (valueRows.length ? valueRows.reduce((sum, row) => sum + Number(row.amount), 0) : null);
  const watchCount = watch?.items?.length;
  const alertCount = watch?.alerts?.filter((alert) => alert.enabled).length;
  return metric("有报价／共收录", number(available.length, 0) + ' <span class="muted">/ ' + number(market.poolSize ?? rows.length, 0) + '</span>', "沪深京 A 股股票", "layers") +
    metric("上涨／下跌", '<span class="up">' + number(upCount, 0) + '</span><span class="muted"> / </span><span class="down">' + number(downCount, 0) + '</span>', "按有涨跌幅的股票统计", "trend") +
    metric("市场成交额", amount(turnover), "有成交额数据的股票汇总", "pulse") +
    (publicView ? "" : metric("自选股", number(watchCount, 0), isNumber(alertCount) ? alertCount + " 条启用的提醒" : "提醒暂不可用", "star"));
}

async function refreshMarket(token) {
  const data = await getScreener(true, state.page === "screener" ? state.filters.board : "all");
  if (token !== state.routeToken) return;
  const stamp = document.getElementById("market-as-of");
  if (stamp) stamp.innerHTML = marketStamp(data.quoteTime || data.asOf);
  setNotice("market-message");
  if (state.page === "overview") {
    const boards = document.getElementById("board-overview");
    const metrics = document.getElementById("market-metrics");
    const ranking = document.getElementById("market-ranking");
    if (boards) boards.innerHTML = boardCards(data.boards);
    if (metrics) metrics.innerHTML = overviewMetrics(data, state.watch);
    if (ranking) ranking.innerHTML = tableRows(sortedRows(data.rows || [], "amount").slice(0, 6));
  } else if (state.page === "screener") updateTable();
  if (dialog.open) showSearchResults(document.getElementById("global-search").value);
}

const sessionLabel = {open: "交易中", break: "午间休市", closed: "已休市"};
const sessionTime = new Intl.DateTimeFormat("en-GB", {timeZone: "Asia/Shanghai", weekday: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23"});

function inTradingWindow(date = new Date()) {
  const fields = Object.fromEntries(sessionTime.formatToParts(date).map(({type, value}) => [type, value]));
  if (fields.weekday === "Sat" || fields.weekday === "Sun") return false;
  const minute = Number(fields.hour) * 60 + Number(fields.minute);
  return (minute >= 570 && minute <= 690) || (minute >= 780 && minute <= 900);
}

function planLineLayout(lines, yPos, gutter, bottom) {
  const minimumGap = 19;
  const marks = lines.map((line) => ({...line, anchor: yPos(line.price), labelY: yPos(line.price)}))
    .sort((first, second) => first.anchor - second.anchor);
  let minimumY = gutter.top + 8;
  for (const mark of marks) {
    mark.labelY = Math.max(mark.anchor, minimumY);
    minimumY = mark.labelY + minimumGap;
  }
  let maximumY = bottom - 8;
  for (let index = marks.length - 1; index >= 0; index--) {
    const mark = marks[index];
    mark.labelY = Math.min(mark.labelY, maximumY);
    maximumY = mark.labelY - minimumGap;
  }
  return marks;
}

function drawPlanLines(ctx, marks, gutter, right, decimals) {
  ctx.font = '600 11px system-ui, sans-serif';
  for (const mark of marks) {
    const appearance = planLines[mark.kind];
    ctx.strokeStyle = appearance.color;
    ctx.lineWidth = 1.25;
    ctx.setLineDash(appearance.dash);
    ctx.beginPath();
    ctx.moveTo(gutter.left, mark.anchor);
    ctx.lineTo(right, mark.anchor);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(right, mark.anchor);
    ctx.lineTo(right + 5, mark.labelY);
    ctx.lineTo(right + 8, mark.labelY);
    ctx.stroke();

    const label = appearance.name + " " + Number(mark.price).toFixed(decimals);
    ctx.fillStyle = appearance.background;
    ctx.fillRect(right + 8, mark.labelY - 8, ctx.measureText(label).width + 8, 16);
    ctx.fillStyle = appearance.color;
    ctx.fillText(label, right + 12, mark.labelY + 0.5);
  }
}

function chartCanvas(canvas, series, {candles = [], suffix = "", referenceLines = [], xLabel, tooltipId = "chart-tooltip", decimals = 2} = {}) {
  const tooltip = document.getElementById(tooltipId);
  const allValues = series.flatMap(({values}) => values).concat(candles.flatMap((row) => [row.high, row.low])).filter(isNumber).map(Number);
  if (!canvas || !allValues.length) return;
  const count = series[0].values.length;
  const labels = series[0].labels;
  const dataLow = Math.min(...allValues);
  const dataHigh = Math.max(...allValues);
  const chartPadding = Math.max(dataHigh - dataLow, Math.abs(dataHigh) * .08) * 1.5;
  const visibleLines = referenceLines.filter((line) => line.price >= dataLow - chartPadding && line.price <= dataHigh + chartPadding);
  const note = canvas.id === "main-chart" ? document.getElementById("chart-plan-note") : null;
  if (note) {
    const outside = referenceLines.length - visibleLines.length;
    note.hidden = outside === 0;
    note.textContent = outside ? '有 ' + outside + ' 条计划线超出当前图表范围，图例保留其价位。' : '';
  }
  const gutter = {top: 12, right: 53, bottom: 26, left: 8};
  let active = null;
  let chartWidth;
  let chartHeight;
  let yPos;
  let xPos;
  let plotWidth;
  const draw = () => {
    const box = canvas.getBoundingClientRect();
    if (!box.width || !box.height) return;
    const scale = window.devicePixelRatio || 1;
    chartWidth = box.width;
    chartHeight = box.height;
    if (canvas.width !== Math.round(chartWidth * scale) || canvas.height !== Math.round(chartHeight * scale)) {
      canvas.width = Math.round(chartWidth * scale);
      canvas.height = Math.round(chartHeight * scale);
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, chartWidth, chartHeight);
    ctx.font = '600 11px system-ui, sans-serif';
    gutter.right = visibleLines.reduce((width, line) => Math.max(width, Math.ceil(ctx.measureText(planLines[line.kind].name + " " + Number(line.price).toFixed(decimals)).width) + 19), 53);
    plotWidth = chartWidth - gutter.left - gutter.right;
    const baseline = chartHeight - gutter.bottom;
    const plotHeight = baseline - gutter.top;
    const low = Math.min(dataLow, ...visibleLines.map((line) => Number(line.price)));
    const high = Math.max(dataHigh, ...visibleLines.map((line) => Number(line.price)));
    const spread = high - low || Math.abs(high) * .05 || 1;
    const min = low - spread * .1;
    const max = high + spread * .1;
    yPos = (value) => gutter.top + (max - value) / (max - min) * plotHeight;
    xPos = (index) => gutter.left + (count === 1 ? plotWidth / 2 : index / (count - 1) * plotWidth);

    const marks = planLineLayout(visibleLines, yPos, gutter, baseline);
    ctx.font = '11px system-ui, sans-serif';
    ctx.textBaseline = "middle";
    ctx.lineWidth = 1;
    for (let idx = 0; idx <= 4; idx++) {
      const y = gutter.top + plotHeight * idx / 4;
      ctx.strokeStyle = "#e7ecf4";
      ctx.beginPath();
      ctx.moveTo(gutter.left, y);
      ctx.lineTo(chartWidth - gutter.right, y);
      ctx.stroke();
      if (!marks.some((mark) => Math.abs(mark.labelY - y) < 12)) {
        ctx.fillStyle = "#637189";
        ctx.fillText(number(max - (max - min) * idx / 4, decimals) + suffix, chartWidth - gutter.right + 7, y);
      }
    }
    const tickCount = Math.min(count, chartWidth > 470 ? 6 : 4);
    for (let tick = 0; tick < tickCount; tick++) {
      const index = tickCount <= 1 ? 0 : Math.round(tick / (tickCount - 1) * (count - 1));
      const text = xLabel ? xLabel(labels[index]) : String(labels[index] || "").slice(5, 10);
      const x = xPos(index);
      ctx.fillStyle = "#637189";
      ctx.fillText(text, Math.max(1, x - ctx.measureText(text).width / 2), chartHeight - 10);
    }

    if (candles.length) {
      const barWidth = Math.max(1.3, Math.min(9, plotWidth / count * .58));
      candles.forEach((row, i) => {
        if (![row.open, row.high, row.low, row.close].every(isNumber)) return;
        const color = Number(row.close) >= Number(row.open) ? "#ba3654" : "#1d866d";
        const x = xPos(i);
        ctx.strokeStyle = color;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.moveTo(x, yPos(row.high));
        ctx.lineTo(x, yPos(row.low));
        ctx.stroke();
        const top = Math.min(yPos(row.open), yPos(row.close));
        ctx.fillRect(x - barWidth / 2, top, barWidth, Math.max(1, Math.abs(yPos(row.open) - yPos(row.close))));
      });
    } else {
      series.forEach(({values, color, fill, dash}) => {
        const points = values.flatMap((value, index) => isNumber(value) ? [[xPos(index), yPos(Number(value))]] : []);
        if (!points.length) return;
        if (fill) {
          const gradient = ctx.createLinearGradient(0, gutter.top, 0, baseline);
          gradient.addColorStop(0, "#5b59e23d");
          gradient.addColorStop(1, "#7775e403");
          ctx.beginPath();
          points.forEach(([x, y], i) => i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
          ctx.lineTo(points.at(-1)[0], baseline);
          ctx.lineTo(points[0][0], baseline);
          ctx.closePath();
          ctx.fillStyle = gradient;
          ctx.fill();
        }
        ctx.beginPath();
        points.forEach(([x, y], i) => i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
        ctx.lineWidth = 2;
        ctx.strokeStyle = color;
        if (dash) ctx.setLineDash(dash);
        ctx.stroke();
        if (dash) ctx.setLineDash([]);
      });
    }
    if (active !== null) {
      const x = xPos(active);
      ctx.lineWidth = 1;
      ctx.strokeStyle = "#7b87a5";
      ctx.setLineDash([3, 4]);
      ctx.beginPath();
      ctx.moveTo(x, gutter.top);
      ctx.lineTo(x, baseline);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    drawPlanLines(ctx, marks, gutter, chartWidth - gutter.right, decimals);
  };
  const onMove = (event) => {
    if (!xPos || count === 0) return;
    const offset = event.clientX - canvas.getBoundingClientRect().left;
    active = Math.max(0, Math.min(count - 1, Math.round((offset - gutter.left) / plotWidth * (count - 1))));
    draw();
    if (!tooltip) return;
    const candle = candles[active];
    const values = candle
      ? ["开 " + number(candle.open, decimals), "高 " + number(candle.high, decimals), "低 " + number(candle.low, decimals), "收 " + number(candle.close, decimals)]
      : series.map((line) => (line.name ? line.name + " " : "") + number(line.values[active], decimals) + suffix);
    tooltip.textContent = (xLabel ? xLabel(labels[active]) : labels[active]) + " · " + values.join("  /  ");
    tooltip.hidden = false;
    // Position through a DOM style property; no inline scripts or event handlers are used.
    tooltip.style.left = Math.min(xPos(active) + 7, Math.max(2, chartWidth - tooltip.offsetWidth - 4)) + "px";
  };
  const onLeave = () => { active = null; if (tooltip) tooltip.hidden = true; draw(); };
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerleave", onLeave);
  draw();
  state.chartCleanups.set(canvas.id, () => {
    observer.disconnect();
    canvas.removeEventListener("pointermove", onMove);
    canvas.removeEventListener("pointerleave", onLeave);
  });
}

function renderPriceChart() {
  disposeChart("main-chart");
  const bars = state.chart.basisBars || state.chart.stock?.bars || [];
  const visible = state.chart.range ? bars.slice(-state.chart.range) : bars;
  const canvas = document.getElementById("main-chart");
  const legend = document.getElementById("plan-legend");
  const referenceLines = state.page === "stock" && state.chart.showPlan ? usablePlanLines(state.chart.stock?.pricePlan) : [];
  if (legend) legend.hidden = !state.chart.showPlan;
  if (canvas && legend) {
    if (state.chart.showPlan) canvas.setAttribute("aria-describedby", "plan-legend");
    else canvas.removeAttribute("aria-describedby");
  }
  chartCanvas(canvas, [{
    labels: visible.map((row) => row.date), values: visible.map((row) => row.close), color: "#5150d2", fill: true,
  }], {candles: state.chart.style === "candle" ? visible : [], referenceLines,
    decimals: priceDecimals(state.chart.stock, state.chart.stock?.stock, state.chart.stock?.pricePlan)});
  app.querySelectorAll("[data-range]").forEach((node) => node.setAttribute("aria-pressed", String(Number(node.dataset.range) === state.chart.range)));
  app.querySelectorAll("[data-style]").forEach((node) => node.setAttribute("aria-pressed", String(node.dataset.style === state.chart.style)));
  app.querySelector('[data-action="toggle-plan"]')?.setAttribute("aria-pressed", String(state.chart.showPlan));
}

function sortedRows(rows, sort) {
  return [...rows].sort((a, b) => {
    if (!isNumber(a[sort])) return isNumber(b[sort]) ? 1 : 0;
    if (!isNumber(b[sort])) return -1;
    return Number(b[sort]) - Number(a[sort]) || String(a.symbol).localeCompare(String(b.symbol));
  });
}

function matchesStock(row, query) {
  return (row.name + " " + row.symbol).toLowerCase().replaceAll(" ", "").includes(query);
}

function filteredRows() {
  const {search, sector, etfExchange, signal, sort, board} = state.filters;
  const query = search.trim().toLowerCase().replaceAll(" ", "");
  return sortedRows((state[screenerCache(board)]?.rows || []).filter((row) =>
    (board === "all" || row.board === board) && (!query || matchesStock(row, query)) &&
    (board === "etf" ? !etfExchange || row.exchange === etfExchange : !sector || row.sector === sector) &&
    (!signal || (row.status || "unrated") === signal)), sort);
}

function boardTabs() {
  const equity = state.screener;
  const funds = state.etfScreener;
  const rows = equity?.rows || [];
  const counts = {};
  for (const row of rows) counts[row.board] = (counts[row.board] || 0) + 1;
  return Object.entries(boardLabels).map(([board, label]) => {
    const count = board === "all" ? equity?.market?.poolSize ?? equity?.rows?.length :
      board === "etf" ? funds?.market?.poolSize ?? funds?.rows?.length : equity?.boards?.[board]?.poolSize ?? counts[board];
    return '<button type="button" class="board-tab' + (board === "etf" ? " fund-tab" : "") + '" data-board="' + board + '" aria-pressed="' + (state.filters.board === board) + '">' + label +
      (isNumber(count) ? ' <small>' + number(count, 0) + '</small>' : '') + '</button>';
  }).join("");
}

function updateTable() {
  const tbody = document.getElementById("screener-results");
  if (!tbody) return;
  const rows = filteredRows();
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  state.filters.page = Math.min(state.filters.page, pages);
  const start = (state.filters.page - 1) * pageSize;
  tbody.innerHTML = tableRows(rows.slice(start, start + pageSize), state.filters.board === "etf" ? "当前条件下没有匹配的 ETF。" : "当前条件下没有匹配的股票。", state.watchLoaded);
  document.getElementById("screener-count").textContent = number(rows.length, 0) + " 只符合条件";
  document.getElementById("screener-pagination").innerHTML = '<span>' + (rows.length ? '第 ' + number(start + 1, 0) + '–' + number(Math.min(start + pageSize, rows.length), 0) + ' 只' : '暂无结果') +
    '</span><div class="pagination-controls">' + button("上一页", 'data-list-page="prev"' + (state.filters.page <= 1 ? ' disabled' : '')) +
    '<span>第 ' + state.filters.page + ' / ' + pages + ' 页</span>' + button("下一页", 'data-list-page="next"' + (state.filters.page >= pages ? ' disabled' : '')) + '</div>';
}

async function screener(token) {
  const board = state.filters.board;
  const etf = board === "etf";
  const [data, watch] = await Promise.allSettled([getScreener(false, board), requestWatch()]);
  if (data.status === "rejected") throw data.reason;
  const {rows = [], asOf, quoteTime} = data.value;
  const sectors = etf ? [] : [...new Set(rows.map((row) => row.sector).filter(Boolean))].sort((a, b) => a.localeCompare(b, "zh-CN"));
  const categoryFilter = etf
    ? '<select aria-label="按 ETF 市场筛选" data-filter="etfExchange">' + selectOptions([["", "全部市场"], ["SSE", "沪市"], ["SZSE", "深市"]], state.filters.etfExchange) + '</select>'
    : '<select aria-label="按行业筛选" data-filter="sector">' + selectOptions([["", "全部行业"], ...sectors.map((value) => [value, value])], state.filters.sector) + '</select>';
  const controls = '<div class="filter-bar"><label class="search-field"><span data-icon="search"></span><input type="search" aria-label="按名称或代码筛选" placeholder="搜索名称或代码" data-filter="search" value="' + escapeHtml(state.filters.search) +
    '"></label>' + categoryFilter +
    '<select aria-label="按策略信号筛选" data-filter="signal">' + selectOptions([["", "全部信号"], ...Object.entries(signals)], state.filters.signal) +
    '</select><select aria-label="结果排序" data-filter="sort">' + selectOptions([["amount", "成交额降序"], ["changePct", "涨跌幅降序"], ["price", "价格降序"], ["score", "日线评分降序"]], state.filters.sort) +
    '</select>' + button("清空筛选", 'data-action="reset-filters"') + '</div>';
  show(heading(etf ? "ETF 基金" : "选股评估", etf ? "浏览沪深交易所上市 ETF，比较场内成交价、涨跌幅和成交额。" : "按市场和成交额浏览 A 股，打开个股查看实时行情与日线分析。",
    '<span class="context-date" id="market-as-of">' + marketStamp(quoteTime || asOf) + '</span>' + button("刷新行情", 'data-action="refresh-market"', "refresh")) +
    '<p class="notice market-notice" id="market-message" role="status"></p><section class="panel"><div class="panel-head"><div><h2>' + (etf ? "ETF 筛选" : "股票筛选") + '</h2><p id="screener-count" aria-live="polite"></p></div></div>' +
    '<div class="board-tabs" id="board-tabs" role="group" aria-label="选择股票或 ETF 市场">' + boardTabs() + '</div>' + controls +
    (watch.status === "rejected" ? '<div class="panel-body">' + message("自选状态暂不可用：" + watch.reason.message, true) + '</div>' : "") +
    '<div class="table-wrap"><table><thead><tr>' + (etf ? tableHeaders.replace(">股票<", ">基金<") : tableHeaders) +
    (state.watchLoaded ? '<th scope="col">自选</th>' : "") + '</tr></thead><tbody id="screener-results"></tbody></table></div><nav class="pagination" id="screener-pagination" aria-label="筛选结果分页"></nav></section>', token);
  if (token === state.routeToken) updateTable();
}

function analysisOutput(symbol) {
  const analysis = state.analysis.get(symbol);
  if (!analysis) return "";
  if (!analysis.text) return "";
  const meta = [analysis.provider, analysis.model].filter(Boolean).join(" · ");
  return (meta ? '<p class="fine-print">' + escapeHtml(meta) + '</p>' : "") +
    '<p class="analysis-output">' + escapeHtml(analysis.text) + '</p>';
}

function planAlertKind(kind) { return kind === "target" ? "above" : "below"; }

function existingPlanAlert(data, symbol, line) {
  return data?.alerts?.find((alert) => alert.symbol === symbol && alert.kind === planAlertKind(line.kind) &&
    Math.abs(Number(alert.threshold) - Number(line.price)) < 1e-8);
}

function priceAlertButton(symbol, line) {
  const alert = existingPlanAlert(state.watch, symbol, line);
  if (alert?.enabled) return '<a class="text-link plan-alert-active" href="#watchlist">已设提醒' + icon("chevronRight") + '</a>';
  return button(alert ? "启用提醒" : "设提醒", 'data-plan-alert="' + escapeHtml(line.kind) +
    '" aria-label="' + escapeHtml((alert ? "启用" : "设置") + planLines[line.kind].name + "价提醒") + '"', "bell", "plan-alert-button");
}

function fact(label, value) {
  return '<div class="plan-fact"><dt>' + escapeHtml(label) + '</dt><dd class="number">' + escapeHtml(value) + '</dd></div>';
}

function pricePlanDetails(plan, showAlertCaption) {
  if (!plan) return '<p class="empty-small">当前暂无可用的价格计划。</p>';
  const swing = plan.swing;
  const swingInfo = swing && [swing.low, swing.high].every(isNumber) ? '<dl class="plan-facts swing-facts">' +
    fact("波段低点", price(swing.low, plan) + " 元" + (swing.lowDate ? " · " + swing.lowDate : "")) +
    fact("波段高点", price(swing.high, plan) + " 元" + (swing.highDate ? " · " + swing.highDate : "")) + '</dl>' : "";
  return '<div class="plan-column"><div class="plan-subheading"><h3>条件价位</h3><span class="badge ' +
    (plan.status === "ready" ? "" : "pending") + '">' + escapeHtml(planStates[plan.status] || "暂无状态") + '</span></div>' +
    (plan.reason ? '<p class="fine-print">' + escapeHtml(plan.reason) + '</p>' : "") +
    (isNumber(plan.riskReward) ? '<p class="reward-risk"><span>潜在收益／风险</span> <strong class="number">' + number(plan.riskReward) + ' : 1</strong></p>' : "") +
    swingInfo +
    (showAlertCaption ? '<p class="fine-print plan-caption">提醒会保存当前计划价位，并将' + (isEtf(plan) ? '基金' : '股票') + '加入自选。可在自选页管理。</p>' : "") + '</div>';
}

function positionSizingDetails(sizing) {
  if (!sizing) return '<div class="plan-column"><h3>凯利仓位参考</h3><p class="empty-small">当前暂无可用的历史样本统计。</p></div>';
  const start = sizing.sampleStart || sizing.fromDate;
  const end = sizing.sampleEnd || sizing.toDate || sizing.asOf;
  const sampleRange = start && end ? " · " + start + " 至 " + end : "";
  const lossMagnitude = isNumber(sizing.avgLossPct) ? Math.abs(Number(sizing.avgLossPct)) : null;
  const sampleDetails = '<dl class="plan-facts sizing-facts">' +
    fact("已完成样本", number(sizing.sampleCount, 0) + " 笔") +
    fact("盈／亏／持平", [sizing.wins, sizing.losses, sizing.flat].map((value) => number(value, 0)).join(" / ")) +
    fact("历史胜率（剔除持平）", percent(sizing.winRate)) +
    fact("平均盈利", percent(sizing.avgWinPct)) +
    fact("平均亏损幅度", percent(lossMagnitude)) +
    fact("平均盈亏比", number(sizing.payoffRatio)) + '</dl>';
  const caps = [isNumber(sizing.fraction) ? "采用 " + number(Number(sizing.fraction) * 100, 0) + "% 凯利" : "",
    isNumber(sizing.capPct) ? "上限 " + percent(sizing.capPct) : ""].filter(Boolean);
  return '<div class="plan-column sizing-column"><div class="plan-subheading"><h3>凯利仓位参考</h3><span class="badge ' +
    (sizing.status === "ready" ? "" : "pending") + '">' + escapeHtml(sizingStates[sizing.status] || "暂无状态") + '</span></div>' +
    '<div class="allocation"><strong class="number">' + percent(sizing.allocationPct) + '</strong><span>估算资金占比</span></div>' +
    (caps.length ? '<p class="fine-print">' + escapeHtml(caps.join(" · ")) + '</p>' : "") +
    (sizing.why ? '<p class="fine-print plan-caption">' + escapeHtml(sizing.why) + '</p>' : "") + sampleDetails +
    '<p class="fine-print plan-caption">' + escapeHtml(sizing.sampleKind || "历史模拟回放") + escapeHtml(sampleRange) +
    (isNumber(sizing.minTrades) ? ' · 门槛为 ' + number(sizing.minTrades, 0) + ' 笔非持平交易' : "") + '</p></div>';
}

function researchPlan(snapshot, symbol) {
  const {pricePlan, positionSizing} = snapshot;
  const lines = usablePlanLines(pricePlan);
  const showAlerts = !publicView && pricePlan?.status === "ready";
  const tiles = lines.length ? '<div class="plan-levels" aria-label="计划价位">' + lines.map((line) => '<div class="plan-level plan-color ' +
    escapeHtml(line.kind) + '"><div><span>' + planLines[line.kind].name + '参考</span><strong class="number">' +
    price(line.price, pricePlan, snapshot.stock, snapshot) + '<small> 元</small></strong>' + (line.label ? '<small class="plan-line-label">' + escapeHtml(line.label) + '</small>' : '') +
    '</div>' + (showAlerts ? '<div data-plan-action="' + escapeHtml(line.kind) + '">' + priceAlertButton(symbol, line) + '</div>' : "") +
    '</div>').join("") + '</div>' : "";
  return '<section class="panel"><div class="panel-head"><div><h2>入场、退出与仓位</h2><p>使用已完成日线估算条件价位与参考仓位</p></div>' +
    dateLabel(pricePlan?.asOf || positionSizing?.asOf, "日线截止") + '</div><div class="panel-body">' + tiles +
    '<div class="plan-grid">' + pricePlanDetails(pricePlan, showAlerts && lines.length > 0) + positionSizingDetails(positionSizing) + '</div>' +
    (showAlerts ? '<p class="notice" id="plan-alert-message" role="status"></p>' : "") + '</div></section>';
}

function stockPriceMetric(quote) {
  const context = state.chart.stock;
  const latest = isEtf(quote, context, context?.stock) ? "最新场内报价" : "市场最新报价";
  return metric("最新报价", price(quote?.price, quote, context, context?.stock),
    isNumber(quote?.price) ? quote.stale ? "最近可用报价" : latest : "暂无可用报价", "chart");
}

function stockQuoteMetrics(quote) {
  return '<div id="stock-live-price">' + stockPriceMetric(quote) + '</div>' +
    '<div id="stock-live-change">' + metric("盘中涨跌幅", percent(quote?.changePct, true), "相对上一交易日收盘", "trend", direction(quote?.changePct)) + '</div>';
}

function stockQuoteDescription(quote) {
  const context = state.chart.stock;
  const extremes = [["开盘", quote?.open], ["最高", quote?.high], ["最低", quote?.low]].filter(([, value]) => isNumber(value));
  return '<p id="stock-quote-summary" class="quote-meta' + (quote?.stale ? ' quote-stale' : '') + '">' + icon("clock") + '<span>' + quoteCaption(quote) + '</span>' +
    extremes.map(([name, value]) => '<span class="quote-extra">' + name + ' <strong class="number">' + price(value, quote, context, context?.stock) + '</strong></span>').join("") + '</p>';
}

function livePlanContext(quote, plan) {
  const entry = usablePlanLines(plan).find((line) => line.kind === "entry");
  const target = usablePlanLines(plan).find((line) => line.kind === "target");
  const stop = usablePlanLines(plan).find((line) => line.kind === "stop");
  if (!isNumber(quote?.price) || quote.stale || !entry || !target || !stop) return "";
  const price = Number(quote.price);
  const status = price <= stop.price ? "已到失效价位" : price <= entry.price ? "已到入场观察价位" : price >= target.price ? "已到目标观察价位" : "处于入场观察线与目标观察线之间";
  return '<span>' + icon("pulse") + '最新报价' + status + '</span><small>日线计划' + (plan.asOf ? ' · ' + escapeHtml(plan.asOf) : '') + '</small>';
}

function updateStockQuote(quote, token) {
  if (token !== state.routeToken || state.page !== "stock") return;
  const old = state.stockQuote;
  if (old?.quoteTime && quote?.quoteTime && Date.parse(quote.quoteTime) < Date.parse(old.quoteTime)) return;
  state.stockQuote = quote;
  const price = document.getElementById("stock-live-price");
  const change = document.getElementById("stock-live-change");
  if (price && change) {
    price.innerHTML = stockPriceMetric(quote);
    change.innerHTML = metric("盘中涨跌幅", percent(quote?.changePct, true), "相对上一交易日收盘", "trend", direction(quote?.changePct));
  }
  const summary = document.getElementById("stock-quote-summary");
  if (summary) summary.outerHTML = stockQuoteDescription(quote);
  const planContext = document.getElementById("stock-live-plan");
  if (planContext) {
    const content = livePlanContext(quote, state.chart.stock?.pricePlan);
    planContext.innerHTML = content;
    planContext.hidden = !content;
  }
}

async function refreshStockQuote(token) {
  const symbol = state.symbol;
  if (!symbol || state.page !== "stock") return;
  if (state.quoteRequest?.symbol === symbol && state.quoteRequest.token === token) return state.quoteRequest.promise;
  const request = api("/stocks/" + encodeURIComponent(symbol) + "/quote").then((quote) => {
    updateStockQuote(quote?.quote ?? quote, token);
    if (token === state.routeToken) setNotice("stock-quote-message");
    return quote;
  }).catch((err) => {
    if (token === state.routeToken && state.stockQuote) updateStockQuote({...state.stockQuote, stale: true}, token);
    throw err;
  }).finally(() => {
    if (state.quoteRequest?.promise === request) state.quoteRequest = null;
  });
  state.quoteRequest = {symbol, token, promise: request};
  return request;
}

function intradayMarkup(data) {
  const context = state.chart.stock;
  const points = data?.points || [];
  if (!points.some((point) => isNumber(point.price))) return '<p class="empty-small">暂无可用分时行情，休市时显示最近可用交易日。</p>';
  const parts = [data.sessionDate, data.source, sessionLabel[data.session]].filter(Boolean).map(escapeHtml);
  if (data.asOf) parts.push('最新点位 ' + time(data.asOf));
  if (data.stale) parts.push("最近可用");
  return '<div class="intraday-meta"><span>' + parts.join(" · ") + '</span><div class="chart-legend"><span><i></i>成交价格</span>' +
    (points.some((point) => isNumber(point.average)) ? '<span><i class="average-line"></i>均价</span>' : '') +
    (isNumber(data.previousClose) ? '<span><i class="benchmark-line"></i>昨收 ' + price(data.previousClose, data, context, context?.stock) + '</span>' : '') +
    '</div></div><div class="chart-wrap intraday-chart"><canvas id="intraday-chart" role="img" aria-label="当日分时走势"></canvas><output class="chart-tooltip" id="intraday-tooltip" hidden></output></div>';
}

function renderIntraday(data, token) {
  if (token !== state.routeToken || state.page !== "stock") return;
  const target = document.getElementById("stock-intraday");
  if (!target) return;
  disposeChart("intraday-chart");
  target.innerHTML = intradayMarkup(data);
  const canvas = document.getElementById("intraday-chart");
  if (!canvas) return;
  const labels = data.points.map((point) => point.time);
  const series = [{labels, name: "成交价", color: "#5150d2", fill: true, values: data.points.map((point) => point.price)}];
  if (isNumber(data.previousClose)) series.push({labels, name: "昨收", color: "#8794b2", dash: [3, 4], values: labels.map(() => data.previousClose)});
  if (data.points.some((point) => isNumber(point.average))) series.push({labels, name: "均价", color: "#a26b16", values: data.points.map((point) => point.average)});
  chartCanvas(canvas, series, {
    xLabel: (value) => String(value ?? "").match(/\d{2}:\d{2}/)?.[0] || "",
    tooltipId: "intraday-tooltip",
    decimals: priceDecimals(data, state.chart.stock, state.chart.stock?.stock),
  });
}

async function refreshIntraday(token) {
  const symbol = state.symbol;
  if (!symbol || state.page !== "stock") return;
  if (state.intradayRequest?.symbol === symbol && state.intradayRequest.token === token) return state.intradayRequest.promise;
  const request = api("/stocks/" + encodeURIComponent(symbol) + "/intraday").then((data) => {
    if (token !== state.routeToken) return;
    if (state.intraday?.sessionDate === data.sessionDate && state.intraday?.asOf && data.asOf && Date.parse(data.asOf) < Date.parse(state.intraday.asOf)) return;
    state.intraday = data;
    if (Object.hasOwn(sessionLabel, data.session) && data.sessionDate && data.points?.length) {
      updateMarketStatus({market: {session: data.session, stale: data.stale}});
    }
    renderIntraday(data, token);
    setNotice("stock-intraday-message");
  }).catch((err) => {
    if (token !== state.routeToken) return;
    if (!state.intraday) renderIntraday(null, token);
    setNotice("stock-intraday-message", err.message, true);
  }).finally(() => {
    if (state.intradayRequest?.promise === request) state.intradayRequest = null;
  });
  state.intradayRequest = {symbol, token, promise: request};
  return request;
}

function stockConnection(label, active = false) {
  const node = document.getElementById("stock-connection");
  if (!node) return;
  node.textContent = label;
  node.classList.toggle("active", active);
}

function stopStockStream() {
  const stream = state.stockStream;
  if (!stream) return;
  state.stockStream = null;
  clearTimeout(stream.retry);
  stream.socket?.close();
}

function startStockStream(symbol, token) {
  if (token !== state.routeToken || state.page !== "stock") return;
  if (!("WebSocket" in window)) {
    stockConnection("HTTP 刷新");
    return;
  }
  const current = {symbol, token, receivedAt: 0, retry: null, socket: null};
  state.stockStream = current;
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  const url = scheme + "//" + location.host + "/api/stocks/" + encodeURIComponent(symbol) + "/stream";
  try { current.socket = requestToken ? new WebSocket(url, ["stocl-v1", requestToken]) : new WebSocket(url); }
  catch {
    stockConnection("HTTP 刷新");
    return;
  }
  current.socket.addEventListener("message", (event) => {
    if (state.stockStream !== current || token !== state.routeToken) return;
    let payload;
    try { payload = JSON.parse(event.data); } catch { return; }
    if (payload?.error) {
      stockConnection("HTTP 备援");
      setNotice("stock-quote-message", payload.error, true);
      return;
    }
    if (!payload || payload.symbol !== symbol || !isNumber(payload.price)) return;
    current.receivedAt = Date.now();
    updateStockQuote(payload, token);
    stockConnection("WebSocket 已连接", true);
    setNotice("stock-quote-message");
  });
  const disconnected = () => {
    if (state.stockStream !== current || token !== state.routeToken || current.retry) return;
    stockConnection("HTTP 备援");
    refreshStockQuote(token).catch((error) => setNotice("stock-quote-message", error.message, true));
    current.retry = setTimeout(() => {
      if (state.stockStream !== current) return;
      current.socket.close();
      startStockStream(symbol, token);
    }, 15000);
  };
  current.socket.addEventListener("error", disconnected);
  current.socket.addEventListener("close", disconnected);
}

async function stock(token, symbol) {
  const [snapshot, watch] = await Promise.allSettled([api("/stocks/" + encodeURIComponent(symbol)), requestWatch()]);
  if (snapshot.status === "rejected") throw snapshot.reason;
  if (token !== state.routeToken) return;
  const {stock: row, quote} = snapshot.value;
  if (!row) throw new Error("没有找到该标的的研究数据。");
  const etf = isEtf(row, snapshot.value, quote);
  if (etf) {
    document.getElementById("breadcrumb-current").textContent = "ETF 详情";
    document.title = "ETF 详情 · Stocl";
  }
  pageNavigation("stock", etf ? "etf" : "all");
  state.stockQuote = quote;
  state.stockQuoteFallbackAt = 0;
  state.intraday = null;
  state.chart.stock = snapshot.value;
  state.chart.symbol = row.symbol;
  const chartBasis = chartBarsOnPlanBasis(snapshot.value);
  state.chart.basisBars = chartBasis.bars;
  state.chart.basisCaption = chartBasis.caption;
  const reasons = row.reasons || [];
  const planContext = livePlanContext(quote, snapshot.value.pricePlan);
  const scope = etf ? "etf" : state.filters.board === "etf" ? "all" : state.filters.board;
  const context = etf ? [row.symbol, "ETF", exchangeLabel(row.exchange), row.sector] : [row.symbol, row.boardLabel || boardLabels[row.board], row.sector];
  const aiPanel = publicView ? "" :
    '<section class="panel"><div class="panel-head"><div><h2>AI 辅助分析</h2><p>根据本页行情和规则信号整理依据、风险和条件性短期展望</p></div>' +
    button("生成分析", 'data-action="analysis"', "spark", "primary") + '</div><div class="panel-body">' +
    '<p class="notice" id="analysis-message" role="status"></p><div id="analysis-result">' + analysisOutput(row.symbol) + '</div>' +
    '<p class="fine-print">模型配置与连接测试可在 <a class="text-link" href="#settings">设置</a> 中完成。</p></div></section>';
  show(heading(row.name || row.symbol, [...new Set(context.filter(Boolean))].join(" · "),
    textLink(boardHref(scope), etf ? "返回 ETF" : "返回选股", "arrowLeft") + (watch.status === "fulfilled" && watch.value ? watchToggle(row.symbol) : "") +
    button("刷新报价", 'data-action="refresh-stock-quote"', "refresh")) +
    '<section class="metric-grid" aria-label="' + (etf ? "基金研究指标" : "个股研究指标") + '">' + stockQuoteMetrics(quote) +
    metric("日线评分", number(row.score, 1), row.grade ? "等级 " + row.grade : "需要可用历史日线", "scan") +
    metric("日线策略信号", escapeHtml(signals[row.status] || "待分析"), "依据已完成日线", "pulse") + '</section>' +
    stockQuoteDescription(quote) + '<div class="live-plan" id="stock-live-plan"' + (planContext ? '' : ' hidden') + '>' + planContext + '</div>' +
    '<p class="notice market-notice" id="stock-quote-message" role="status"></p>' +
    '<section class="panel"><div class="panel-head"><div><h2>当日分时</h2><p>盘中成交走势与均价</p></div><span class="badge neutral connection-badge" id="stock-connection">连接行情推送中</span></div>' +
    '<div class="panel-body"><p class="notice" id="stock-intraday-message" role="status"></p><div id="stock-intraday"><p class="empty-small">正在加载分时行情…</p></div></div></section>' +
    '<section class="panel"><div class="panel-head"><div><h2>历史日线</h2><p>已收盘日线' +
    (snapshot.value.historySource ? ' · ' + escapeHtml(snapshot.value.historySource) : '') +
    (row.asOf ? ' · ' + escapeHtml(row.asOf) : '') + (isNumber(row.dailyClose) ? ' · 收盘 ' + price(row.dailyClose, row, snapshot.value) : '') + '</p></div>' +
    (snapshot.value.bars?.length ? chartButtons(usablePlanLines(snapshot.value.pricePlan).length > 0) : '') +
    '</div>' + chartMarkup(snapshot.value, true) + '</section>' + researchPlan(snapshot.value, row.symbol) +
    '<section class="panel"><div class="panel-head"><div><h2>信号依据</h2><p>规则模型计算指标</p></div>' + badge(row.status) +
    '</div><div class="panel-body"><div class="detail-metrics"><span class="badge neutral">动量 ' + percent(row.momentum, true) +
    '</span><span class="badge neutral">波动率 ' + percent(row.volatility) + '</span><span class="badge neutral">量比 ' + number(row.volumeRatio) +
    '</span></div>' + (reasons.length ? '<ul class="reason-list">' + reasons.map((reason) => '<li>' +
      escapeHtml(typeof reason === "object" ? reason.text || reason.label || JSON.stringify(reason) : reason) + '</li>').join("") + '</ul>' : '<p class="fine-print">当前暂无规则依据。</p>') +
    '</div></section>' + aiPanel, token);
  renderPriceChart();
  startStockStream(row.symbol, token);
  refreshIntraday(token);
}

Object.assign(alertKinds, {change_up: "涨幅达到", change_down: "跌幅达到", volume: "成交量达到近 20 日均量"});
function thresholdUnit(kind) { return kind === "volume" ? "倍" : kind?.startsWith("change") ? "%" : "元"; }
function watchAsset(data, symbol) {
  const item = data?.items?.find((entry) => entry.symbol === symbol);
  const quote = data?.quotes?.[symbol];
  const cached = state.etfScreener?.rows?.find((row) => row.symbol === symbol);
  return {priceDecimals: priceDecimals(item, quote, cached)};
}
function thresholdSettings(kind, metadata) {
  const unit = thresholdUnit(kind);
  const etfPrice = unit === "元" && isEtf(metadata);
  return {
    unit, min: etfPrice ? "0.001" : "0.01", step: unit === "元" ? etfPrice ? "0.001" : "0.01" : "any",
    placeholder: unit === "元" ? etfPrice ? "例如 1.234" : "例如 10.00" : unit === "%" ? "例如 2.50" : "例如 1.50",
    max: unit === "%" ? "100" : "",
  };
}
function alertCaption(alert, metadata) {
  const unit = thresholdUnit(alert.kind);
  return (alertKinds[alert.kind] || alert.kind || "") + " " + (unit === "元" ? price(alert.threshold, metadata) : number(alert.threshold)) + " " + unit;
}
function watcherComponents(data) {
  const items = data.items || [];
  const alerts = data.alerts || [];
  const events = data.events || [];
  const ruleMarkup = alerts.length ? alerts.map((alert) => {
    const symbol = items.find((stock) => stock.symbol === alert.symbol);
    return '<div class="alert-summary"><div><strong>' + escapeHtml(symbol?.name || alert.symbol) + '</strong> <span class="badge ' +
      (alert.enabled ? "neutral" : "pending") + '">' + (alert.enabled ? "启用" : "暂停") + '</span><p>' +
      escapeHtml(alertCaption(alert, watchAsset(data, alert.symbol))) + (alert.lastTriggeredAt ? ' <span class="quote-label"> · 最近触发 ' + time(alert.lastTriggeredAt) + '</span>' : "") +
      '</p></div><div class="alert-actions">' + button(alert.enabled ? "暂停" : "启用", 'data-alert-toggle="' + escapeHtml(alert.id) +
      '" data-enabled="' + alert.enabled + '"') + button("删除", 'data-alert-delete="' + escapeHtml(alert.id) + '"', "trash", "danger") + '</div></div>';
  }).join("") : '<p class="empty-small">还没有提醒规则。</p>';
  const eventMarkup = events.length ? events.slice(0, 30).map((event) => {
    const symbol = items.find((stock) => stock.symbol === event.symbol);
    return '<div class="log-item"><div>' + stockLink(symbol || event) + '</div><div>' + escapeHtml(event.reason) + '<div class="quote-label">' + time(event.at) +
      '</div></div><div class="right number">' + price(event.price, event, watchAsset(data, event.symbol)) + '</div></div>';
  }).join("") : '<p class="empty-small">触发的提醒会显示在这里。</p>';
  const quotesMarkup = items.length ? items.map((item) => {
    const quote = data.quotes?.[item.symbol];
    const freshness = '<span class="quote-label' + (quote?.stale ? " stale" : "") + '">' + quoteCaption(quote) + '</span>';
    return '<tr><td>' + stockLink(isEtf(watchAsset(data, item.symbol)) ? {...item, assetType: "etf"} : item) + '</td><td>' + price(quote?.price, watchAsset(data, item.symbol)) + '</td><td>' + signed(quote?.changePct) +
      '</td><td>' + freshness + '</td><td>' + button("移除", 'data-watch-symbol="' + escapeHtml(item.symbol) +
      '" data-watched="true"', "trash", "danger") + '</td></tr>';
  }).join("") : '<tr><td colspan="5" class="table-empty">暂无自选。可使用上方搜索添加股票或 ETF。</td></tr>';
  const scheduler = data.scheduler || {};
  const status = scheduler.active ? "交易时段监控中" : "当前为非交易时段";
  return {ruleMarkup, eventMarkup, quotesMarkup, scheduler, status};
}

function showWatch(data, token = state.routeToken) {
  const {ruleMarkup, eventMarkup, quotesMarkup, scheduler, status} = watcherComponents(data);
  const items = data.items || [];
  const threshold = thresholdSettings("above", watchAsset(data, items[0]?.symbol));
  const addForm = items.length ? '<form class="alert-form" id="alert-form"><label class="form-field">标的<select name="symbol" required>' +
    selectOptions(items.map((item) => [item.symbol, (item.name || "") + " " + item.symbol + (isEtf(watchAsset(data, item.symbol)) ? " · ETF" : "")]), items[0]?.symbol) +
    '</select></label><label class="form-field">触发条件<select name="kind">' + selectOptions(Object.entries(alertKinds), "above") +
    '</select></label><label class="form-field"><span id="threshold-label">阈值（元）</span><input name="threshold" type="number" required min="' + threshold.min + '" step="' + threshold.step +
    '" placeholder="' + threshold.placeholder + '"></label>' +
    '<button class="button primary" type="submit">' + icon("plus") + '添加提醒</button></form>' : '<p class="fine-print">添加股票或 ETF 到自选后可设置提醒规则。</p>';
  const canNotify = "Notification" in window;
  const notifyText = state.browserAlerts && canNotify && Notification.permission === "granted" ? "关闭浏览器通知" : "开启浏览器通知";
  show(heading("自选与提醒", "服务在交易时段采集自选报价并记录触发事件。",
    button("添加自选", 'data-action="search"', "plus") + button("刷新行情", 'data-action="check-watch"', "refresh", "primary")) +
    '<section class="panel"><div class="panel-head"><div><h2>自选行情</h2><p id="watch-status">' + escapeHtml(status) +
    (scheduler.lastCheckedAt ? " · 上次检查 " + time(scheduler.lastCheckedAt) : "") + '</p></div>' +
    (canNotify ? button(notifyText, 'data-action="browser-alerts"', "bell") : "") + '</div>' +
    '<div id="watch-error" class="panel-body"' + (scheduler.error ? "" : " hidden") + '>' + (scheduler.error ? message(scheduler.error, true) : "") + '</div>' +
    '<div class="table-wrap"><table><thead><tr><th scope="col">标的</th><th scope="col">报价</th><th scope="col">涨跌幅</th><th scope="col">行情时间</th><th scope="col">操作</th></tr></thead><tbody id="watch-quote-rows">' +
    quotesMarkup + '</tbody></table></div></section>' +
    '<section class="panel"><div class="panel-head"><div><h2>提醒规则</h2><p>价格、涨跌幅或成交量跨过阈值时记录一次。</p></div></div>' +
    '<div class="panel-body">' + addForm + '<p class="notice" id="watch-message" role="status"></p><div class="section-gap">' + ruleMarkup + '</div></div></section>' +
    '<section class="panel"><div class="panel-head"><div><h2>提醒记录</h2><p>浏览器通知需要保持工作台页面打开，记录由本地服务保存。</p></div></div>' +
    '<div class="panel-body" id="watch-events">' + eventMarkup + '</div></section>', token);
}

async function watchlist(token) {
  const data = await requestWatch();
  if (token !== state.routeToken) return;
  showWatch(data, token);
}

function updateWatchSnapshot(data) {
  const {eventMarkup, quotesMarkup, scheduler, status} = watcherComponents(data);
  const display = document.getElementById("watch-status");
  if (!display) return;
  display.innerHTML = escapeHtml(status) + (scheduler.lastCheckedAt ? " · 上次检查 " + time(scheduler.lastCheckedAt) : "");
  document.getElementById("watch-quote-rows").innerHTML = quotesMarkup;
  document.getElementById("watch-events").innerHTML = eventMarkup;
  const error = document.getElementById("watch-error");
  error.hidden = !scheduler.error;
  error.innerHTML = scheduler.error ? message(scheduler.error, true) : "";
}

const recordLabels = {completed: "已结束", open: "持有中", unfilled: "未成交", pending: "等待验证"};
function recordState(status) {
  return '<span class="badge ' + (status === "completed" ? "neutral" : "pending") + '">' + escapeHtml(recordLabels[status] || status || "—") + '</span>';
}

function forwardReview(rows) {
  if (!Array.isArray(rows)) return "";
  const table = rows.length ? '<div class="table-wrap scroll-table"><table><thead><tr><th scope="col">股票</th><th scope="col">信号日期</th><th scope="col">记录时间</th><th scope="col">规则版本</th><th scope="col">评分</th><th scope="col">模拟收益</th><th scope="col">状态</th></tr></thead><tbody>' +
    rows.map((row) => '<tr><td>' + stockLink(row) + '</td><td>' + escapeHtml(row.signalDate || "—") + '</td><td>' + time(row.capturedAt) +
      '</td><td>' + escapeHtml(row.ruleVersion || "—") + '</td><td class="score">' + number(row.score, 1) + '</td><td>' + signed(row.returnPct) +
      '</td><td>' + recordState(row.status) + '</td></tr>').join("") + '</tbody></table></div>' :
    '<div class="panel-body"><p class="empty-small">暂无前瞻记录。当工作台记录符合条件的日线信号后，后续行情将用于检验表现。</p></div>';
  return '<section class="panel"><div class="panel-head"><div><h2>已记录信号</h2><p>记录生成时间和规则版本，等后续行情公布后更新结果。</p></div><span class="badge neutral">前瞻跟踪</span></div>' + table + '</section>';
}

async function review(token) {
  const data = await api("/review");
  if (token !== state.routeToken) return;
  const {summary = {}, equity = [], events = [], forward} = data;
  const eventsTable = events.length ? events.map((event) => '<tr><td>' + stockLink(event) +
    '</td><td>' + escapeHtml(event.signalDate || "—") + '</td><td>' + escapeHtml(event.entryDate || "—") +
    '</td><td>' + escapeHtml(event.exitDate || "—") + '</td><td>' + signed(event.returnPct) +
    '</td><td>' + signed(event.benchmarkReturnPct) + '</td><td>' + recordState(event.status) + '</td></tr>').join("")
    : '<tr><td colspan="7" class="table-empty">当前没有可展示的信号记录。</td></tr>';
  const chartBody = equity.length ? '<div class="panel-body"><div class="chart-legend"><span><i></i>策略净值</span>' +
    (equity.some((row) => isNumber(row.benchmark)) ? '<span><i class="benchmark-line"></i>' + escapeHtml(summary.benchmark || "对照基准") + '</span>' : "") +
    '</div><div class="chart-wrap review-chart"><canvas id="review-chart" role="img" aria-label="策略与基准净值图"></canvas><output id="chart-tooltip" class="chart-tooltip" hidden></output></div></div>'
    : '<div class="panel-body"><p class="empty-small">当前没有可绘制的净值数据。</p></div>';
  const note = "在真实历史行情上回放规则信号，并按模拟成交条件核算表现。" +
    (summary.pool ? " 本次范围为" + summary.pool + (isNumber(summary.poolSize) ? "（" + number(summary.poolSize, 0) + " 只）" : "") + "。" : "");
  show(heading("信号复盘", note, dateLabel(data.asOf, "回放截止")) +
    '<section class="metric-grid" aria-label="复盘统计">' +
    metric("策略累计收益", percent(summary.totalReturn, true), "含模拟交易成本", "trend", direction(summary.totalReturn)) +
    metric("基准累计收益", percent(summary.benchmarkReturn, true), summary.benchmark || "对照基准", "layers", direction(summary.benchmarkReturn)) +
    metric("最大回撤", percent(summary.maxDrawdown), "策略净值历史最大回落", "pulse") +
    metric("已完成信号", number(summary.completed, 0), "共 " + number(summary.signals, 0) + " 条记录", "clipboard") + '</section>' +
    '<section class="panel"><div class="panel-head"><div><h2>历史模拟净值</h2><p>净值从 100 开始' +
    (summary.fromDate && summary.toDate ? " · " + escapeHtml(summary.fromDate) + " 至 " + escapeHtml(summary.toDate) : "") +
    '</p></div><span class="badge neutral">历史回放</span></div>' + (summary.why ? '<div class="panel-body">' + message(summary.why) + '</div>' : '') + chartBody +
    (summary.assumption ? '<div class="panel-body"><p class="fine-print">' + escapeHtml(summary.assumption) + '</p></div>' : "") + '</section>' +
    forwardReview(forward) +
    '<section class="panel"><div class="panel-head"><div><h2>历史模拟成交</h2><p>历史样本胜率 ' + percent(summary.winRate) +
    ' · 平均单笔收益 ' + percent(summary.averageReturn, true) + '</p></div></div>' +
    '<div class="table-wrap scroll-table"><table><thead><tr><th scope="col">股票</th><th scope="col">信号日期</th><th scope="col">入场日期</th><th scope="col">退出日期</th><th scope="col">模拟收益</th><th scope="col">同期基准</th><th scope="col">状态</th></tr></thead><tbody>' +
    eventsTable + '</tbody></table></div></section>', token);
  const labels = equity.map((row) => row.date);
  const lines = [{labels, values: equity.map((row) => row.strategy), color: "#5150d2", fill: true, name: "策略"}];
  if (equity.some((row) => isNumber(row.benchmark))) lines.push({labels, values: equity.map((row) => row.benchmark), color: "#8794b2", name: summary.benchmark || "基准"});
  chartCanvas(document.getElementById("review-chart"), lines);
}

function providerDefault(data, vendor) {
  const catalog = data.providers[vendor];
  return data.savedAI?.[vendor] || (data.ai?.provider === vendor ? data.ai : {
    provider: vendor, model: catalog.defaultModel, region: catalog.regions?.[0]?.id || "", hasKey: false,
  });
}
function keyPortal(vendor, region) {
  const portal = keyPortals[vendor];
  return typeof portal === "string" ? portal : portal?.[region];
}
function aiFields(data, vendor) {
  const catalog = data.providers[vendor];
  const stored = providerDefault(data, vendor);
  const regions = catalog.regions || [];
  const portal = keyPortal(vendor, stored.region || regions[0]?.id);
  return '<div class="form-grid"><label class="form-field">模型 ID<input type="text" name="model" list="suggested-models" maxlength="128" required value="' +
    escapeHtml(stored.model || catalog.defaultModel || "") + '" autocomplete="off"><datalist id="suggested-models">' +
    (catalog.models || []).map((model) => '<option value="' + escapeHtml(model) + '"></option>').join("") + '</datalist></label>' +
    '<label class="form-field">API Key<input type="password" name="apiKey" maxlength="512" autocomplete="new-password" spellcheck="false" placeholder="' +
    (stored.hasKey ? "已保存，留空保留" : "粘贴所选厂商的 API Key") + '"></label>' +
    (regions.length ? '<label class="form-field">服务地域<select name="region">' +
      selectOptions(regions.map((region) => [region.id ?? region, region.label ?? region]), stored.region) + '</select></label>' : "") +
    '</div><p class="fine-print section-gap">' + (stored.hasKey ? "此厂商已保存凭据。" : "此厂商尚未保存凭据。") +
    (data.credentialStorage === "encrypted" ? "凭据由本地服务加密保存。" : "") +
    (portal ? ' <a class="text-link" id="provider-key-link" target="_blank" rel="noopener noreferrer" href="' + escapeHtml(portal) + '">创建 API Key' + icon("external") + '</a>' : "") + '</p>';
}
function showSettings(data, vendor = data.ai?.provider || Object.keys(data.providers)[0], notice = "") {
  const providers = Object.entries(data.providers);
  show(heading("设置", "配置用于解读行情与研究信号的在线模型。") +
    '<section class="panel settings-block"><h2>在线 AI</h2><p class="fine-print">当前使用 ' + escapeHtml(data.providers[data.ai?.provider]?.label || "—") +
    (data.ai?.model ? " · " + escapeHtml(data.ai.model) : "") + '。选一个厂商，也可以自行输入它支持的模型 ID。</p>' +
    '<form id="ai-form" data-selected-provider="' + escapeHtml(vendor) + '"><div class="provider-options" role="group" aria-label="AI 厂商">' +
    providers.map(([id, catalog]) => button(catalog.label || id, 'data-provider="' + escapeHtml(id) + '" aria-pressed="' + (vendor === id) + '"', "", "provider-button")).join("") +
    '</div><div id="ai-fields">' + aiFields(data, vendor) + '</div>' +
    '<div class="form-actions"><button type="submit" class="button primary">保存 AI 配置</button>' +
    button("测试连接", 'data-action="test-ai"', "pulse") + button("清除所选厂商密钥", 'data-action="clear-ai"', "trash", "danger") +
    '</div><p class="notice" id="ai-message" role="status">' + escapeHtml(notice) + '</p></form></section>');
}

async function settings(token) {
  const data = await api("/settings");
  if (token !== state.routeToken) return;
  state.settings = data;
  showSettings(data);
}

function setNotice(id, content = "", error = false) {
  const node = document.getElementById(id);
  if (!node) return;
  node.textContent = content;
  node.classList.toggle("error", error);
}
async function withBusy(control, callback, errorTarget) {
  if (control) control.disabled = true;
  try { await callback(); }
  catch (error) {
    if (errorTarget && document.getElementById(errorTarget)) setNotice(errorTarget, error.message, true);
    else toast(error.message, true);
  } finally {
    if (control) control.disabled = false;
  }
}

function showSearchResults(rawQuery = "") {
  const query = rawQuery.trim().toLowerCase().replaceAll(" ", "");
  const stocks = state.screener?.rows || [];
  const funds = state.etfScreener?.rows || [];
  const stockChoices = sortedRows(query ? stocks.filter((row) => matchesStock(row, query)) : stocks, "amount");
  const fundChoices = sortedRows(query && query !== "etf" ? funds.filter((row) => matchesStock(row, query)) : funds, "amount");
  const both = stockChoices.length > 0 && fundChoices.length > 0;
  const results = query ? [...stockChoices, ...fundChoices].sort((first, second) => Number(second.symbol === query) - Number(first.symbol === query)) :
    [...stockChoices.slice(0, both ? 7 : 12), ...fundChoices.slice(0, both ? 5 : 12)];
  const choices = [...new Map(results.map((row) => [row.symbol, row])).values()].slice(0, 12);
  const target = document.getElementById("search-results");
  const unavailable = state.search.unavailable.length ? '<p class="search-feedback">' + escapeHtml(state.search.unavailable.join("、")) + '列表暂不可用。</p>' : "";
  if (!choices.length) {
    target.innerHTML = '<p class="table-empty">' + (state.search.pending ? '正在加载股票和 ETF 列表…' : '当前没有匹配的股票或 ETF。') + '</p>' + unavailable;
    return;
  }
  target.innerHTML = choices.map((row) => {
    const link = '<a href="' + stockHref(row.symbol) + '"><strong>' + escapeHtml(row.name || row.symbol) +
      '</strong><span class="muted">' + escapeHtml(row.symbol) + (isEtf(row) ? ' · ETF' : '') + '</span></a>';
    if (!state.search.addWatch) return link;
    const watched = state.watch?.items?.some((item) => item.symbol === row.symbol);
    return '<div class="search-watch-row">' + link + button(watched ? "已自选" : "加入自选", 'data-search-watch="' + escapeHtml(row.symbol) + '"' +
      (watched ? ' disabled' : '')) + '</div>';
  }).join("") + unavailable;
}
async function openSearch(addWatch = false) {
  const input = document.getElementById("global-search");
  const token = ++state.search.token;
  state.search.addWatch = !publicView && addWatch === true;
  state.search.pending = true;
  state.search.unavailable = [];
  document.getElementById("search-title").textContent = state.search.addWatch ? "添加股票或 ETF 到自选" : "搜索股票或 ETF";
  input.value = "";
  if (!dialog.open) dialog.showModal();
  input.focus();
  showSearchResults();
  const scopes = [["all", "A 股"], ["etf", "ETF"]];
  const outcomes = await Promise.allSettled(scopes.map(([scope]) => getScreener(false, scope).finally(() => {
    if (dialog.open && token === state.search.token) showSearchResults(input.value);
  })));
  if (!dialog.open || token !== state.search.token) return;
  state.search.pending = false;
  state.search.unavailable = scopes.filter(([scope], index) => outcomes[index].status === "rejected" && !state[screenerCache(scope)]).map(([, label]) => label);
  showSearchResults(input.value);
}

const renderers = {overview, screener, stock, ...(publicView ? {} : {watchlist, review, settings})};
function pageNavigation(page, scope = "all") {
  const current = page === "stock" ? "screener" : page;
  document.querySelectorAll("[data-page]").forEach((link) => {
    if (link.dataset.page === current && (current !== "screener" || link.dataset.scope === scope)) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

async function route() {
  const [rawPage, rawSymbol] = location.hash.slice(1).replace(/^\//, "").split("/");
  const page = Object.hasOwn(renderers, rawPage) && (rawPage !== "stock" || rawSymbol) ? rawPage : "overview";
  let symbol = "";
  if (page === "stock") {
    try { symbol = decodeURIComponent(rawSymbol); } catch { symbol = rawSymbol; }
  }
  stopStockStream();
  const token = ++state.routeToken;
  if (page === "screener") {
    const board = Object.hasOwn(boardLabels, rawSymbol) ? rawSymbol : "all";
    if (board !== state.filters.board) state.filters.page = 1;
    if (screenerCache(board) !== screenerCache(state.filters.board)) {
      state.filters.search = "";
      state.filters.sector = "";
      state.filters.signal = "";
    }
    state.filters.board = board;
  }
  state.page = page;
  state.symbol = symbol;
  setMenu(false);
  const scope = page === "screener" && state.filters.board === "etf" || page === "stock" && state.etfScreener?.rows?.some((row) => row.symbol === symbol) ? "etf" : "all";
  pageNavigation(page, scope);
  const pageTitle = scope === "etf" ? page === "stock" ? "ETF 详情" : "ETF 基金" : pages[page];
  document.getElementById("breadcrumb-current").textContent = pageTitle;
  document.title = pageTitle + " · Stocl";
  window.scrollTo(0, 0);
  show('<p class="state-panel">正在加载' + escapeHtml(pageTitle) + '…</p>', token);
  app.setAttribute("aria-busy", "true");
  try {
    await renderers[page](token, symbol);
  } catch (error) {
    show(heading(pageTitle, "暂时无法获取所需数据。") + '<div class="state-panel"><p>' + escapeHtml(error.message) +
      '</p>' + button("重试", 'data-action="retry"', "refresh", "primary") +
      '</div>', token);
  }
}

function setMenu(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
  document.getElementById("toggle-menu").setAttribute("aria-expanded", String(open));
}
function aiPayload() {
  const form = document.getElementById("ai-form");
  const values = new FormData(form);
  const payload = {
    provider: form.dataset.selectedProvider,
    model: String(values.get("model") || "").trim(),
    region: String(values.get("region") || ""),
  };
  const key = String(values.get("apiKey") || "").trim();
  if (key) payload.apiKey = key;
  return payload;
}
function selectProvider(vendor) {
  const form = document.getElementById("ai-form");
  if (!state.settings?.providers?.[vendor]) return;
  form.dataset.selectedProvider = vendor;
  form.querySelectorAll("[data-provider]").forEach((control) => control.setAttribute("aria-pressed", String(control.dataset.provider === vendor)));
  document.getElementById("ai-fields").innerHTML = aiFields(state.settings, vendor);
  setNotice("ai-message");
}
function handleWatchResponse(data, token) {
  state.watch = data;
  state.watchLoaded = true;
  notifyEvents(data);
  if (token !== state.routeToken) return;
  if (state.page === "watchlist") showWatch(data);
  else if (state.page === "screener") updateTable();
  else if (state.page === "stock") {
    const buttonNode = app.querySelector("[data-watch-symbol]");
    if (buttonNode) buttonNode.outerHTML = watchToggle(state.symbol);
    const plan = state.chart.stock?.pricePlan;
    if (plan?.status === "ready") {
      for (const line of usablePlanLines(plan)) {
        const control = app.querySelector('[data-plan-action="' + line.kind + '"]');
        if (control) control.innerHTML = priceAlertButton(state.symbol, line);
      }
    }
  }
}

async function setPlanAlert(symbol, line, token) {
  const kind = planAlertKind(line.kind);
  const threshold = Number(line.price);
  const key = [symbol, kind, threshold].join(":");
  if (state.pendingPlanAlerts.has(key)) return;
  state.pendingPlanAlerts.add(key);
  try {
    let data = await requestWatch();
    if (!data.items?.some((item) => item.symbol === symbol)) {
      data = await api("/watchlist", "POST", {symbol});
      handleWatchResponse(data, token);
    }
    const prior = existingPlanAlert(data, symbol, line);
    if (prior && !prior.enabled) {
      data = await api("/alerts/" + encodeURIComponent(prior.id), "PATCH", {enabled: true});
    } else if (!prior) {
      data = await api("/alerts", "POST", {symbol, kind, threshold});
    }
    handleWatchResponse(data, token);
    if (token === state.routeToken) setNotice("plan-alert-message", "已设置" + planLines[line.kind].name + "价提醒。可在自选页管理规则。");
  } finally {
    state.pendingPlanAlerts.delete(key);
  }
}
async function toggleBrowserAlerts(control) {
  if (!("Notification" in window)) throw new Error("当前浏览器不支持桌面通知。");
  if (state.browserAlerts && Notification.permission === "granted") {
    state.browserAlerts = false;
    toast("浏览器通知已关闭。");
  } else {
    const permission = await Notification.requestPermission();
    state.browserAlerts = permission === "granted";
    if (!state.browserAlerts) throw new Error("未获得浏览器通知权限，可在站点设置中开启。");
    toast("浏览器通知已开启。");
  }
  localStorage.setItem("stocl-browser-alerts", state.browserAlerts ? "on" : "off");
  control.innerHTML = icon("bell") + (state.browserAlerts ? "关闭浏览器通知" : "开启浏览器通知");
}

app.addEventListener("click", (event) => {
  const control = event.target.closest("button");
  if (!control || control.disabled) return;
  const {action, range, style, watchSymbol, watched, alertToggle, alertDelete, enabled, provider, planAlert, board, listPage} = control.dataset;
  const token = state.routeToken;
  if (range !== undefined || style) {
    if (range !== undefined) state.chart.range = Number(range);
    if (style) state.chart.style = style;
    renderPriceChart();
  } else if (provider) {
    selectProvider(provider);
  } else if (board && Object.hasOwn(boardLabels, board)) {
    if (screenerCache(board) !== screenerCache(state.filters.board)) {
      location.hash = boardHref(board);
      return;
    }
    state.filters.board = board;
    state.filters.page = 1;
    history.replaceState(null, "", boardHref(board));
    app.querySelectorAll("[data-board]").forEach((tab) => tab.setAttribute("aria-pressed", String(tab.dataset.board === board)));
    updateTable();
  } else if (listPage) {
    state.filters.page += listPage === "next" ? 1 : -1;
    updateTable();
    const nextControl = app.querySelector('[data-list-page="' + listPage + '"]:not(:disabled)') || app.querySelector("[data-list-page]:not(:disabled)");
    nextControl?.focus({preventScroll: true});
  } else if (action === "refresh-market") {
    withBusy(control, () => refreshMarket(token), "market-message");
  } else if (action === "refresh-stock-quote") {
    withBusy(control, async () => {
      await Promise.all([refreshStockQuote(token), refreshIntraday(token)]);
    }, "stock-quote-message");
  } else if (action === "toggle-plan") {
    state.chart.showPlan = !state.chart.showPlan;
    renderPriceChart();
  } else if (planAlert && state.page === "stock") {
    const plan = state.chart.stock?.pricePlan;
    const line = usablePlanLines(plan).find((entry) => entry.kind === planAlert);
    if (plan?.status === "ready" && line) {
      setNotice("plan-alert-message");
      withBusy(control, () => setPlanAlert(state.symbol, line, token), "plan-alert-message");
    }
  } else if (watchSymbol) {
    withBusy(control, async () => {
      const remove = watched === "true";
      const data = remove
        ? await api("/watchlist/" + encodeURIComponent(watchSymbol), "DELETE")
        : await api("/watchlist", "POST", {symbol: watchSymbol});
      handleWatchResponse(data, token);
      toast(remove ? "已移除自选" : "已加入自选");
    });
  } else if (alertToggle || alertDelete) {
    withBusy(control, async () => {
      const data = alertDelete
        ? await api("/alerts/" + encodeURIComponent(alertDelete), "DELETE")
        : await api("/alerts/" + encodeURIComponent(alertToggle), "PATCH", {enabled: enabled !== "true"});
      handleWatchResponse(data, token);
      toast(alertDelete ? "提醒规则已删除" : enabled === "true" ? "提醒已暂停" : "提醒已启用");
    }, "watch-message");
  } else if (action === "retry") {
    state[screenerCache(state.page === "screener" ? state.filters.board : "all")] = null;
    route();
  } else if (action === "search") {
    openSearch(state.page === "watchlist");
  } else if (action === "reset-filters") {
    state.filters = {...state.filters, search: "", sector: "", etfExchange: "", signal: "", sort: "amount", page: 1};
    app.querySelectorAll("[data-filter]").forEach((node) => { node.value = state.filters[node.dataset.filter]; });
    updateTable();
  } else if (action === "check-watch") {
    withBusy(control, async () => {
      const data = await requestWatch(true);
      if (token === state.routeToken) updateWatchSnapshot(data);
      if (!data.scheduler?.error) toast("已检查自选行情");
    }, "watch-message");
  } else if (action === "browser-alerts") {
    withBusy(control, () => toggleBrowserAlerts(control), "watch-message");
  } else if (action === "analysis") {
    const symbol = state.symbol;
    setNotice("analysis-message", "正在请求所选模型，通常需要几秒。");
    withBusy(control, async () => {
      const result = await api("/ai/analyze", "POST", {symbol});
      state.analysis.set(symbol, result);
      if (token === state.routeToken) {
        setNotice("analysis-message");
        document.getElementById("analysis-result").innerHTML = analysisOutput(symbol);
      }
    }, "analysis-message");
  } else if (action === "test-ai") {
    const form = document.getElementById("ai-form");
    if (!form.reportValidity()) return;
    setNotice("ai-message", "正在测试厂商连接…");
    withBusy(control, async () => {
      const result = await api("/ai/test", "POST", aiPayload());
      if (token === state.routeToken) setNotice("ai-message", result.message || "连接成功。", result.ok !== true);
    }, "ai-message");
  } else if (action === "clear-ai") {
    withBusy(control, async () => {
      const provider = document.getElementById("ai-form").dataset.selectedProvider;
      const data = await api("/settings", "PUT", {provider, clearKey: true});
      state.settings = data;
      if (token === state.routeToken) showSettings(data, provider, "已清除所选厂商的 API Key。");
    }, "ai-message");
  }
});

app.addEventListener("input", (event) => {
  const name = event.target.dataset.filter;
  if (name === "search") {
    state.filters[name] = event.target.value;
    state.filters.page = 1;
    updateTable();
  }
});
app.addEventListener("change", (event) => {
  const name = event.target.dataset.filter;
  if (name && name !== "search") {
    state.filters[name] = event.target.value;
    state.filters.page = 1;
    updateTable();
  }
  if (event.target.name === "region" && event.target.form?.id === "ai-form") {
    const link = document.getElementById("provider-key-link");
    const url = keyPortal(event.target.form.dataset.selectedProvider, event.target.value);
    if (link && url) link.href = url;
  }
  if (["kind", "symbol"].includes(event.target.name) && event.target.form?.id === "alert-form") {
    const {threshold, kind, symbol} = event.target.form.elements;
    const config = thresholdSettings(kind.value, watchAsset(state.watch, symbol.value));
    document.getElementById("threshold-label").textContent = "阈值（" + config.unit + "）";
    threshold.placeholder = config.placeholder;
    threshold.max = config.max;
    threshold.min = config.min;
    threshold.step = config.step;
  }
});
app.addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.target;
  const control = event.submitter;
  const token = state.routeToken;
  if (form.id === "alert-form") {
    const values = new FormData(form);
    withBusy(control, async () => {
      const data = await api("/alerts", "POST", {symbol: values.get("symbol"), kind: values.get("kind"), threshold: Number(values.get("threshold"))});
      handleWatchResponse(data, token);
      toast("已添加提醒");
    }, "watch-message");
  } else if (form.id === "ai-form") {
    withBusy(control, async () => {
      const data = await api("/settings", "PUT", aiPayload());
      state.settings = data;
      if (token === state.routeToken) showSettings(data, data.ai?.provider, "已保存 AI 配置。");
    }, "ai-message");
  }
});

if (!publicView) document.querySelectorAll("[data-private]").forEach((node) => { node.hidden = false; });
hydrateIcons(document);
document.getElementById("toggle-menu").addEventListener("click", () => setMenu(!document.getElementById("sidebar").classList.contains("open")));
document.getElementById("open-search").addEventListener("click", () => openSearch());
document.getElementById("close-search").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", (event) => {
  const add = event.target.closest("[data-search-watch]");
  if (add && !add.disabled) {
    const token = state.routeToken;
    withBusy(add, async () => {
      const data = await api("/watchlist", "POST", {symbol: add.dataset.searchWatch});
      handleWatchResponse(data, token);
      if (dialog.open) showSearchResults(document.getElementById("global-search").value);
      toast("已加入自选");
    });
    return;
  }
  if (event.target === dialog || event.target.closest("a")) dialog.close();
});
document.getElementById("global-search").addEventListener("input", (event) => {
  showSearchResults(event.target.value);
});
document.getElementById("global-search").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  const choice = document.querySelector(state.search.addWatch ? "#search-results [data-search-watch]:not(:disabled)" : "#search-results a");
  if (choice) choice.click();
});
document.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    openSearch();
  } else if (event.key === "Escape") setMenu(false);
});
window.addEventListener("hashchange", route);
window.addEventListener("pagehide", stopStockStream);
window.addEventListener("pageshow", (event) => { if (event.persisted && state.page === "stock") startStockStream(state.symbol, state.routeToken); });
setInterval(() => {
  if (document.hidden || !inTradingWindow()) return;
  const token = state.routeToken;
  if ((state.page === "overview" || state.page === "screener") && document.getElementById("market-as-of")) {
    refreshMarket(token).catch(() => {
      if (token === state.routeToken) setNotice("market-message", "行情暂时无法刷新，页面保留上次成功取得的数据。", true);
    });
  } else if (state.page === "stock" && document.getElementById("stock-intraday")) {
    refreshIntraday(token);
  }
}, refreshInterval);
setInterval(async () => {
  if (state.page === "stock" && !document.hidden && document.getElementById("stock-live-price")) {
    const now = Date.now();
    const trading = inTradingWindow();
    const fetchPeriod = trading ? 15000 : refreshInterval;
    const lastStream = state.stockStream?.receivedAt || 0;
    if (now - lastStream > (trading ? 26000 : 65000) && now - state.stockQuoteFallbackAt >= fetchPeriod) {
      const token = state.routeToken;
      state.stockQuoteFallbackAt = now;
      stockConnection("HTTP 备援");
      refreshStockQuote(token).catch((error) => { if (token === state.routeToken) setNotice("stock-quote-message", error.message, true); });
    }
  }
  if (publicView || (!state.browserAlerts && state.page !== "watchlist")) return;
  const token = state.routeToken;
  try {
    const data = await requestWatch();
    if (state.page === "watchlist" && token === state.routeToken) updateWatchSnapshot(data);
  } catch {
    // The explicit refresh action surfaces connectivity errors.
  }
}, 15000);
route();
