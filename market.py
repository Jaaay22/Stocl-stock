"""Public A-share and ETF quotes and completed daily bars for the local workspace."""

import json
import logging
import math
import os
import re
import threading
import time as clock
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CHINA = timezone(timedelta(hours=8))
HISTORY_SESSIONS = 300
BENCHMARK = "000300"
BOARD_LABELS = {"sh": "沪市", "sz": "深市主板", "cy": "创业板", "bj": "北交所"}
INDEX_CODES = {
    "sh": ("sh000001", "上证指数"),
    "sz": ("sz399001", "深证成指"),
    "cy": ("sz399006", "创业板指"),
}
MIN_BOARD_STOCKS = {"sh": 1500, "sz": 900, "cy": 800, "bj": 150}
STOCK_CODE = re.compile(r"[0-9]{6}")
TENCENT_LINE = re.compile(r'v_((?:sh|sz|bj)[0-9]{6})="([^"]*)"')
SINA_LINE = re.compile(r'hq_str_((?:sh|sz|bj)[0-9]{6})="([^"]*)"')
EASTMONEY_HOSTS = ("push2.eastmoney.com", "82.push2.eastmoney.com")
EASTMONEY_ETF_HOSTS = ("push2.eastmoney.com", "88.push2.eastmoney.com", "82.push2.eastmoney.com")
EASTMONEY_STOCK_FILTER = "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048"
EASTMONEY_ETF_FILTER = "b:MK0021,b:MK0022,b:MK0023,b:MK0024,b:MK0827"
SHANGHAI_ETF_PREFIXES = ("510", "511", "512", "513", "515", "516", "517", "518", "520", "526", "530", "560", "561", "562", "563", "581", "588", "589")
MIN_EXCHANGE_ETFS = {"SSE": 400, "SZSE": 300}
TRENDS_HOSTS = ("push2his.eastmoney.com", "push2.eastmoney.com")
UNIVERSE_PAGE_SIZE = 100
UNIVERSE_TTL = 60
STALE_TTL = 7 * 86400
FEED_ERRORS = (OSError, HTTPException, ValueError, AttributeError, KeyError, TypeError)
LISTING_CACHE_VERSION = 1
MAX_LISTING_CACHE_BYTES = 8 * 1024 * 1024
LOGGER = logging.getLogger(__name__)

_cache = {}
_cache_lock = threading.Lock()
_universe_lock = threading.Lock()
_universe_snapshot = None
_universe_failed_at = None
_etf_lock = threading.Lock()
_etf_snapshot = None
_etf_failed_at = None
_listing_cache_directory = None


class MarketError(RuntimeError):
    """A public market feed is unavailable or returned unusable data."""


def now_china():
    return datetime.now(CHINA)


def _weekday_on_or_before(day):
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def latest_daily_date(now=None):
    """Allow time for the provider to finalize the most recent daily bar."""
    now = now or now_china()
    day = now.date() if now.time() >= time(15, 20) else now.date() - timedelta(days=1)
    return _weekday_on_or_before(day)


def session_state(now=None):
    now = now or now_china()
    if now.weekday() >= 5:
        return "closed"
    current = now.time()
    if time(9, 30) <= current < time(11, 30) or time(13) <= current < time(15):
        return "open"
    if time(11, 30) <= current < time(13):
        return "break"
    return "closed"


def _cached(key, max_age):
    with _cache_lock:
        cached = _cache.get(key)
    if cached and clock.monotonic() - cached[0] < max_age:
        return cached[1]
    return None


def _remember(key, data):
    with _cache_lock:
        _cache.pop(key, None)
        _cache[key] = (clock.monotonic(), data)
        if len(_cache) > 384:
            del _cache[next(iter(_cache))]


def _url(url, params=None, *, referer=None):
    if params:
        url += "?" + urlencode(params)
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    with urlopen(Request(url, headers=headers), timeout=4) as response:
        return response.read(1024 * 1024)


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _positive(value):
    value = _number(value)
    return value if value is not None and value > 0 else None


def _stock_market(symbol):
    if not isinstance(symbol, str) or not STOCK_CODE.fullmatch(symbol):
        return None
    if symbol.startswith(("60", "688")):
        return "sh", "SSE"
    if symbol.startswith("30"):
        return "cy", "SZSE"
    if symbol.startswith("00"):
        return "sz", "SZSE"
    if symbol.startswith(("43", "44", "83", "87", "88", "92")):
        return "bj", "BSE"
    return None


def _etf_exchange(symbol):
    if not isinstance(symbol, str) or not STOCK_CODE.fullmatch(symbol):
        return None
    if symbol.startswith(("158", "159")):
        return "SZSE"
    if symbol.startswith(SHANGHAI_ETF_PREFIXES):
        return "SSE"
    return None


def _stock_ticker(symbol):
    location = _stock_market(symbol)
    if location is None:
        exchange = _etf_exchange(symbol)
        if exchange:
            return ("sh" if exchange == "SSE" else "sz") + symbol
        raise ValueError("请输入有效的六位 A 股或 ETF 代码。")
    board, _ = location
    return ("sz" if board == "cy" else board) + symbol


def _quote_is_stale(quote, now):
    timestamp = quote.get("quoteTime")
    if not timestamp:
        return True
    quoted = datetime.fromisoformat(timestamp)
    if session_state(now) == "open":
        return not -20 <= (now - quoted).total_seconds() <= 180
    expected = now.date() if now.time() >= time(11, 30) else now.date() - timedelta(days=1)
    return quoted.date() < _weekday_on_or_before(expected)


def _timestamp(value):
    value = _positive(value)
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(value, CHINA).isoformat(timespec="seconds")
    except (ValueError, OverflowError, OSError):
        return None


def _listing_page(page, expression, hosts, label):
    params = {
        "pn": page, "pz": UNIVERSE_PAGE_SIZE, "po": 0, "np": 1,
        "ut": "bd1d9ddb04089700cf9c27f6f7426281", "fltt": 2, "invt": 2, "fid": "f12",
        "fs": expression,
        "fields": "f1,f2,f3,f5,f6,f12,f13,f14,f15,f16,f17,f18,f26,f100,f124,f292",
    }
    if expression == EASTMONEY_ETF_FILTER:
        params["wbp2u"] = "|0|0|0|web"
    for host in hosts:
        try:
            result = json.loads(_url(f"https://{host}/api/qt/clist/get", params, referer="https://quote.eastmoney.com/"))
            data = result["data"]
            total = int(data["total"])
            rows = data["diff"]
            if isinstance(rows, dict):
                rows = list(rows.values())
            expected = min(UNIVERSE_PAGE_SIZE, total - (page - 1) * UNIVERSE_PAGE_SIZE)
            if not 0 < total <= 12000 or len(rows) != expected or not all(isinstance(row, dict) for row in rows):
                continue
            return total, rows
        except FEED_ERRORS:
            continue
    raise MarketError(f"{label}行情第 {page} 页读取失败或条数不完整。")


def _universe_page(page):
    return _listing_page(page, EASTMONEY_STOCK_FILTER, EASTMONEY_HOSTS, "全市场")


def _etf_page(page):
    return _listing_page(page, EASTMONEY_ETF_FILTER, EASTMONEY_ETF_HOSTS, "ETF")


def _listing_quote(raw, fetched_at):
    symbol = raw.get("f12")
    name = raw.get("f14")
    if not isinstance(name, str) or not name.strip():
        raise MarketError(f"行情源未提供证券 {symbol} 的名称。")
    sector = raw.get("f100")
    volume = _number(raw.get("f5"))
    quote_time = _timestamp(raw.get("f124"))
    price = _positive(raw.get("f2"))
    return {
        "symbol": symbol, "name": name.strip(),
        "sector": sector.strip() if isinstance(sector, str) and sector.strip() not in {"", "-", "--"} else None,
        "price": price, "prevClose": _positive(raw.get("f18")),
        "open": _positive(raw.get("f17")), "high": _positive(raw.get("f15")), "low": _positive(raw.get("f16")),
        "changePct": _number(raw.get("f3")) if price is not None else None,
        "volume": volume * 100 if volume is not None and volume >= 0 else None,
        "amount": _number(raw.get("f6")),
        "quoteTime": quote_time, "fetchedAt": fetched_at, "source": "东方财富",
        "stale": quote_time is None or price is None or volume is None,
    }


def _stock_row(raw, fetched_at):
    symbol = raw.get("f12")
    location = _stock_market(symbol)
    if location is None:
        raise MarketError("全市场行情包含无法识别的证券。")
    board, exchange = location
    market_id = _number(raw.get("f13"))
    if (board == "sh" and market_id != 1) or (board in {"sz", "cy"} and market_id != 0) or (board == "bj" and market_id not in {0, 2}):
        raise MarketError(f"证券 {symbol} 的市场标识与代码不一致。")
    return dict(_listing_quote(raw, fetched_at), board=board, boardLabel=BOARD_LABELS[board], exchange=exchange)


def _etf_row(raw, fetched_at):
    symbol = raw.get("f12")
    exchange = _etf_exchange(symbol)
    market_id = _number(raw.get("f13"))
    if (exchange, market_id) not in {("SSE", 1), ("SZSE", 0)}:
        raise MarketError(f"ETF {symbol} 的市场标识与代码不一致。")
    return dict(_listing_quote(raw, fetched_at), board="etf", boardLabel="ETF", exchange=exchange, assetType="etf", priceDecimals=3)


def _has_listed_status(raw):
    status = _number(raw.get("f292"))
    if status is None:
        raise MarketError("行情源未提供证券状态，无法验证上市名单。")
    return status != 7 and (status != 9 or _positive(raw.get("f26")) is not None)


def _listed_equity(raw):
    symbol = raw.get("f12")
    # The list also contains Beijing fixed-placement convertibles and STAR depositary receipts.
    return _has_listed_status(raw) and not (isinstance(symbol, str) and symbol.startswith(("810", "689")))


def _read_listing(fetch_page, label):
    total, raws = fetch_page(1)
    page_count = (total + UNIVERSE_PAGE_SIZE - 1) // UNIVERSE_PAGE_SIZE
    with ThreadPoolExecutor(max_workers=8) as pool:
        for latest_total, page in pool.map(fetch_page, range(2, page_count + 1)):
            if latest_total != total:
                raise MarketError(f"{label}行情在分页期间发生变更，请稍后重试。")
            raws.extend(page)
    codes = [row.get("f12") for row in raws]
    if len(codes) != total or any(not isinstance(code, str) or not STOCK_CODE.fullmatch(code) for code in codes) or len(set(codes)) != total:
        raise MarketError(f"{label}分页含重复证券或缺行。")
    return raws


def _fetch_universe(previous):
    raws = _read_listing(_universe_page, "全市场")
    fetched_at = now_china().isoformat(timespec="seconds")
    rows = [_stock_row(row, fetched_at) for row in raws if _listed_equity(row)]
    stocks = {row["symbol"]: row for row in rows}
    counts = Counter(row["board"] for row in rows)
    if any(counts[board] < minimum for board, minimum in MIN_BOARD_STOCKS.items()):
        raise MarketError("行情源未提供完整的沪深京 A 股名单。")
    if previous:
        old_counts = Counter(row["board"] for row in previous.values())
        if any(counts[board] < old_counts[board] * 0.95 for board in BOARD_LABELS):
            raise MarketError("行情源证券数量突然减少，暂不替换上次完整快照。")
    return stocks


def _fetch_etfs(previous):
    raws = _read_listing(_etf_page, "ETF")
    fetched_at = now_china().isoformat(timespec="seconds")
    rows = [_etf_row(row, fetched_at) for row in raws if _has_listed_status(row)]
    counts = Counter(row["exchange"] for row in rows)
    if any(counts[exchange] < minimum for exchange, minimum in MIN_EXCHANGE_ETFS.items()):
        raise MarketError("行情源未提供完整的沪深 ETF 名单。")
    if previous:
        old_counts = Counter(row["exchange"] for row in previous.values())
        if any(counts[exchange] < old_counts[exchange] * 0.95 for exchange in MIN_EXCHANGE_ETFS):
            raise MarketError("ETF 数量突然减少，暂不替换上次完整快照。")
    return {row["symbol"]: row for row in rows}


def _listing_cache_path(kind):
    if _listing_cache_directory is None:
        return None
    return _listing_cache_directory / f"market-{kind}-v{LISTING_CACHE_VERSION}.json"


def _valid_cached_row(symbol, row, kind):
    if not isinstance(row, dict) or row.get("symbol") != symbol:
        return False
    if not all(isinstance(row.get(key), str) and row[key] for key in ("name", "boardLabel", "source", "fetchedAt")):
        return False
    if not isinstance(row.get("stale"), bool) or not {"sector", "quoteTime"}.issubset(row):
        return False
    if kind == "stocks":
        if _stock_market(symbol) != (row.get("board"), row.get("exchange")):
            return False
    elif (row.get("assetType") != "etf" or row.get("board") != "etf"
          or row.get("exchange") not in MIN_EXCHANGE_ETFS or row["exchange"] != _etf_exchange(symbol)):
        return False
    for field in ("price", "prevClose", "open", "high", "low", "changePct", "volume", "amount"):
        if field not in row:
            return False
        value = row[field]
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
            return False
    if datetime.fromisoformat(row["fetchedAt"]).tzinfo is None:
        return False
    quote_time = row["quoteTime"]
    return quote_time is None or datetime.fromisoformat(quote_time).tzinfo is not None


def _load_listing_cache(kind):
    path = _listing_cache_path(kind)
    if path is None:
        return None
    try:
        with path.open("rb") as source:
            contents = source.read(MAX_LISTING_CACHE_BYTES + 1)
        if len(contents) > MAX_LISTING_CACHE_BYTES:
            return None
        snapshot = json.loads(contents)
        saved_at = _number(snapshot.get("savedAt"))
        if saved_at is None:
            return None
        age = clock.time() - saved_at
        rows = snapshot.get("rows")
        if snapshot.get("kind") != kind or not 0 <= age < STALE_TTL or not isinstance(rows, dict):
            return None
        if not all(_valid_cached_row(symbol, row, kind) for symbol, row in rows.items()):
            return None
        field, minimums = ("board", MIN_BOARD_STOCKS) if kind == "stocks" else ("exchange", MIN_EXCHANGE_ETFS)
        counts = Counter(row[field] for row in rows.values())
        if any(counts[group] < minimum for group, minimum in minimums.items()):
            return None
        return clock.monotonic() - age, rows
    except (OSError, AttributeError, ValueError, TypeError, OverflowError):
        return None


def _save_listing_cache(kind, rows):
    path = _listing_cache_path(kind)
    if path is None:
        return
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}-", delete=False) as output:
            temporary = Path(output.name)
            json.dump({"kind": kind, "savedAt": clock.time(), "rows": rows}, output, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
        temporary = None
    except (OSError, ValueError, TypeError):
        LOGGER.warning("Could not save the validated %s market listing snapshot.", kind)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def configure_listing_cache(directory):
    """Enable restart-safe caches in the app data directory, or disable with None."""
    global _listing_cache_directory, _universe_snapshot, _etf_snapshot
    path = Path(directory) if directory is not None else None
    with _universe_lock, _etf_lock:
        if path == _listing_cache_directory:
            return
        _listing_cache_directory = path
        stock_snapshot = _load_listing_cache("stocks")
        if stock_snapshot and (_universe_snapshot is None or stock_snapshot[0] > _universe_snapshot[0]):
            _universe_snapshot = stock_snapshot
        etf_snapshot = _load_listing_cache("etfs")
        if etf_snapshot and (_etf_snapshot is None or etf_snapshot[0] > _etf_snapshot[0]):
            _etf_snapshot = etf_snapshot


def _get_universe_map(force=False):
    global _universe_snapshot, _universe_failed_at
    old = _universe_snapshot
    if old and not force and clock.monotonic() - old[0] < UNIVERSE_TTL:
        return old[1], False
    with _universe_lock:
        current = _universe_snapshot
        now = clock.monotonic()
        if current and (current is not old or (not force and now - current[0] < UNIVERSE_TTL)):
            return current[1], False
        if not force and _universe_failed_at is not None and now - _universe_failed_at < 15:
            if current and now - current[0] < STALE_TTL:
                return current[1], True
            raise MarketError("全市场行情当前不可用，请稍后重试。")
        try:
            stocks = _fetch_universe(current[1] if current else None)
        except MarketError:
            _universe_failed_at = clock.monotonic()
            if current and _universe_failed_at - current[0] < STALE_TTL:
                return current[1], True
            raise
        _universe_snapshot = clock.monotonic(), stocks
        _universe_failed_at = None
        _save_listing_cache("stocks", stocks)
        return stocks, False


def _get_etf_map(force=False):
    global _etf_snapshot, _etf_failed_at
    old = _etf_snapshot
    if old and not force and clock.monotonic() - old[0] < UNIVERSE_TTL:
        return old[1], False
    with _etf_lock:
        current = _etf_snapshot
        now = clock.monotonic()
        if current and (current is not old or (not force and now - current[0] < UNIVERSE_TTL)):
            return current[1], False
        if not force and _etf_failed_at is not None and now - _etf_failed_at < 15:
            if current and now - current[0] < STALE_TTL:
                return current[1], True
            raise MarketError("ETF 行情当前不可用，请稍后重试。")
        try:
            funds = _fetch_etfs(current[1] if current else None)
        except MarketError:
            _etf_failed_at = clock.monotonic()
            if current and _etf_failed_at - current[0] < STALE_TTL:
                return current[1], True
            raise
        _etf_snapshot = clock.monotonic(), funds
        _etf_failed_at = None
        _save_listing_cache("etfs", funds)
        return funds, False


def _listed_rows(rows, fallback):
    now = now_china()
    return [
        dict(row, stale=fallback or row["stale"] or _quote_is_stale(row, now))
        for row in rows.values()
    ]


def get_universe(force=False):
    return _listed_rows(*_get_universe_map(force))


def list_stocks():
    return get_universe()


def list_etfs(force=False):
    return _listed_rows(*_get_etf_map(force))


def stock(symbol):
    """Look up a listed A share or ETF by its plain six-digit code."""
    if _etf_exchange(symbol):
        snapshot, load = _etf_snapshot, _get_etf_map
    elif _stock_market(symbol):
        snapshot, load = _universe_snapshot, _get_universe_map
    else:
        return None
    if snapshot and symbol in snapshot[1] and clock.monotonic() - snapshot[0] < STALE_TTL:
        row = snapshot[1][symbol]
        stale = clock.monotonic() - snapshot[0] >= UNIVERSE_TTL
    else:
        rows, stale = load()
        row = rows.get(symbol)
    if row is None:
        return None
    return dict(row, stale=stale or row["stale"] or _quote_is_stale(row, now_china()))


def _bar(day, open_, high, low, close, volume, amount, source, adjusted_close=None):
    open_, high, low, close = map(_positive, (open_, high, low, close))
    volume = _number(volume)
    if None in (open_, high, low, close, volume) or min(open_, close) < low or max(open_, close) > high or volume < 0:
        raise ValueError("Inconsistent OHLCV bar")
    return {
        "date": date.fromisoformat(day).isoformat(), "open": open_, "high": high, "low": low,
        "close": close, "volume": volume, "amount": _number(amount),
        "adjustedClose": _positive(adjusted_close), "source": source,
    }


def _eastmoney_history(ticker, end):
    market_id = 1 if ticker.startswith("sh") else 0
    start = end - timedelta(days=565)
    result = json.loads(_url("https://push2his.eastmoney.com/api/qt/stock/kline/get", {
        "secid": f"{market_id}.{ticker[2:]}", "klt": 101, "fqt": 0, "lmt": HISTORY_SESSIONS,
        "beg": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"), "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "ut": "7eea3edcaed734bea9cbfc24409ed989",
    }, referer="https://quote.eastmoney.com/"))
    bars = []
    adjusted_close = None
    as_of = end.isoformat()
    for line in (result.get("data") or {}).get("klines", []):
        try:
            day, open_, close, high, low, volume, amount, _, change_pct, change, *_ = line.split(",")
            if day > as_of:
                continue
            close = _positive(close)
            volume = _number(volume)
            if close is None or volume is None:
                continue
            if adjusted_close is None:
                next_adjusted = close
            else:
                delta = _number(change)
                previous_close = close - delta if delta is not None else None
                if previous_close is not None and previous_close > 0:
                    next_adjusted = adjusted_close * close / previous_close
                else:
                    pct = _number(change_pct)
                    next_adjusted = adjusted_close * (1 + pct / 100) if pct is not None else None
            bars.append(_bar(day, open_, high, low, close, volume * 100, amount, "东方财富", next_adjusted))
            adjusted_close = next_adjusted
        except (ValueError, TypeError, AttributeError):
            continue
    return bars


def _qq_history(ticker, end):
    def get(adjustment):
        payload = json.loads(_url("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get", {
            "param": f"{ticker},day,,{end.isoformat()},{HISTORY_SESSIONS},{adjustment}",
        }, referer="https://gu.qq.com/"))
        return (payload.get("data") or {}).get(ticker, {})

    data = get("qfq")
    raw_bars = data.get("day")
    if not raw_bars:
        raw_bars = get("").get("day", [])
    adjusted = {row[0]: _positive(row[2]) for row in data.get("qfqday", ()) if len(row) >= 3}
    bars = []
    as_of = end.isoformat()
    for row in raw_bars:
        try:
            day, open_, close, high, low, volume = row[:6]
            volume = _number(volume)
            if day <= as_of and volume is not None:
                bars.append(_bar(day, open_, high, low, close, volume * 100, None, "腾讯财经", adjusted.get(day)))
        except (ValueError, TypeError):
            continue
    return bars


def history(symbol):
    ticker = "sh000300" if symbol == BENCHMARK else _stock_ticker(symbol)
    end = latest_daily_date()
    key = ("history", ticker, end)
    cached = _cached(key, 20 * 60)
    if cached is not None:
        return [dict(bar) for bar in cached]
    failure = ("history-error", ticker, end)
    if _cached(failure, 60):
        raise MarketError(f"{symbol} 的日线数据暂不可用。")

    for source in (_eastmoney_history, _qq_history):
        try:
            bars = source(ticker, end)
            if bars:
                unique = {bar["date"]: bar for bar in bars}
                ordered = [unique[day] for day in sorted(unique)[-HISTORY_SESSIONS:]]
                _remember(key, ordered)
                return [dict(bar) for bar in ordered]
        except FEED_ERRORS:
            continue
    _remember(failure, True)
    raise MarketError(f"{symbol} 的日线数据暂不可用。")


def _quote(ticker, name, price, prev_close, volume, amount, quote_time, fetched_at, source, *, open_, high, low):
    quote = {
        "symbol": ticker[2:], "name": name, "price": price, "prevClose": prev_close,
        "open": _positive(open_), "high": _positive(high), "low": _positive(low),
        "changePct": round((price / prev_close - 1) * 100, 3), "volume": volume,
        "amount": amount, "quoteTime": quote_time.isoformat(timespec="seconds"),
        "fetchedAt": fetched_at.isoformat(timespec="seconds"), "stale": False, "source": source,
    }
    if _etf_exchange(quote["symbol"]):
        quote.update(assetType="etf", priceDecimals=3)
    return quote


def _tencent_quotes(tickers):
    query = ",".join(tickers)
    data = _url(f"https://qt.gtimg.cn/q={query}", referer="https://gu.qq.com/").decode("gb18030", errors="replace")
    fetched_at = now_china()
    result = {}
    for ticker, value in TENCENT_LINE.findall(data):
        if ticker not in tickers:
            continue
        columns = value.split("~")
        try:
            price = _positive(columns[3])
            prev_close = _positive(columns[4])
            quoted = datetime.strptime(columns[30], "%Y%m%d%H%M%S").replace(tzinfo=CHINA)
            if price is None or prev_close is None:
                continue
            lots = _number(columns[36]) if len(columns) >= 38 else None
            if lots is None:
                lots = _number(columns[6])
            amount = _number(columns[57]) if len(columns) >= 58 else None
            if amount is None and len(columns) >= 38:
                amount = _number(columns[37])
            result[ticker] = _quote(
                ticker, columns[1], price, prev_close, lots * 100 if lots is not None else None,
                amount * 10000 if amount is not None else None, quoted, fetched_at, "腾讯财经",
                open_=columns[5], high=columns[33] if len(columns) >= 35 else None,
                low=columns[34] if len(columns) >= 35 else None,
            )
        except (ValueError, IndexError):
            continue
    return result


def _sina_quotes(tickers):
    query = ",".join(tickers)
    data = _url(f"https://hq.sinajs.cn/list={query}", referer="https://finance.sina.com.cn/").decode("gb18030", errors="replace")
    fetched_at = now_china()
    result = {}
    for ticker, value in SINA_LINE.findall(data):
        if ticker not in tickers:
            continue
        columns = value.split(",")
        try:
            prev_close = _positive(columns[2])
            price = _positive(columns[3])
            quoted = datetime.fromisoformat(f"{columns[30]}T{columns[31]}").replace(tzinfo=CHINA)
            if price is not None and prev_close is not None:
                result[ticker] = _quote(
                    ticker, columns[0], price, prev_close, _number(columns[8]), _number(columns[9]),
                    quoted, fetched_at, "新浪财经", open_=columns[1], high=columns[4], low=columns[5],
                )
        except (ValueError, IndexError):
            continue
    return result


def _quotes(tickers):
    result = {}
    missing = []
    for ticker in tickers:
        quote = _cached(("quote", ticker), 12)
        if quote:
            result[ticker] = quote
        elif not _cached(("quote-error", ticker), 25):
            missing.append(ticker)

    for source in (_tencent_quotes, _sina_quotes):
        if not missing:
            break
        for start in range(0, len(missing), 120):
            try:
                fresh = source(missing[start:start + 120])
            except FEED_ERRORS:
                continue
            for ticker, quote in fresh.items():
                previous = result.get(ticker) or _cached(("quote", ticker), STALE_TTL)
                if previous is None or quote["quoteTime"] >= previous["quoteTime"]:
                    _remember(("quote", ticker), quote)
                    result[ticker] = quote
                else:
                    result[ticker] = previous
        now = now_china()
        missing = [ticker for ticker in missing if ticker not in result or _quote_is_stale(result[ticker], now)]

    for ticker in missing:
        if ticker not in result:
            _remember(("quote-error", ticker), True)
    now = now_china()
    quotes_by_ticker = {}
    for ticker in tickers:
        quote = result.get(ticker)
        if quote:
            quotes_by_ticker[ticker] = dict(quote, stale=_quote_is_stale(quote, now))
        else:
            cached = _cached(("quote", ticker), STALE_TTL)
            if cached:
                quotes_by_ticker[ticker] = dict(cached, stale=True)
    return quotes_by_ticker


def quotes(symbols):
    tickers = {_stock_ticker(symbol): symbol for symbol in symbols}
    if not tickers:
        return {}
    result = _quotes(tuple(tickers))
    if not result:
        raise MarketError("盘中报价暂不可用，请稍后重试。")
    return {tickers[ticker]: quote for ticker, quote in result.items()}


def index_quotes():
    result = _quotes(tuple(ticker for ticker, _ in INDEX_CODES.values()))
    if not result:
        raise MarketError("主要指数报价暂不可用，请稍后重试。")
    return {
        board: dict(result[ticker], name=name)
        for board, (ticker, name) in INDEX_CODES.items() if ticker in result
    }


def _minute_series(ticker):
    symbol = ticker[2:]
    market_id = 1 if ticker.startswith("sh") else 0
    params = {
        "secid": f"{market_id}.{symbol}", "ut": "7eea3edcaed734bea9cbfc24409ed989",
        "ndays": 1, "iscr": 0, "iscca": 0,
        "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58",
    }
    for host in TRENDS_HOSTS:
        try:
            payload = json.loads(_url(f"https://{host}/api/qt/stock/trends2/get", params, referer="https://quote.eastmoney.com/"))
            data = payload.get("data") or {}
            if data.get("code") != symbol:
                continue
            fetched = now_china()
            points = {}
            for line in data.get("trends", []):
                try:
                    timestamp, _, close, _, _, lots, amount, average, *_ = line.split(",")
                    when = datetime.strptime(timestamp, "%Y-%m-%d %H:%M").replace(tzinfo=CHINA)
                    price = _positive(close)
                    if when > fetched or price is None:
                        continue
                    volume = _number(lots)
                    key = when.isoformat(timespec="seconds")
                    points[key] = {
                        "time": key, "price": price, "average": _positive(average),
                        "volume": volume * 100 if volume is not None and volume >= 0 else None,
                        "amount": _number(amount),
                    }
                except (ValueError, AttributeError):
                    continue
            if not points:
                continue
            as_of = max(points)
            session_date = as_of[:10]
            previous_close = _positive(data.get("preClose")) or _positive(data.get("prePrice"))
            series = [points[key] for key in sorted(points) if key.startswith(session_date)]
            if _number(data.get("status")) == 1 and not any(point["volume"] for point in series):
                return {
                    "symbol": symbol, "sessionDate": session_date, "previousClose": previous_close, "points": [],
                    "source": "东方财富", "fetchedAt": fetched.isoformat(timespec="seconds"), "asOf": None,
                    "reason": "行情源未给出该交易日的有效成交分时。",
                }
            return {
                "symbol": symbol, "sessionDate": session_date, "previousClose": previous_close, "points": series,
                "source": "东方财富", "fetchedAt": fetched.isoformat(timespec="seconds"), "asOf": as_of, "reason": None,
            }
        except FEED_ERRORS:
            continue
    return None


def _intraday_state(payload, now, *, stale=False):
    session = session_state(now)
    as_of = payload.get("asOf")
    if as_of and session == "open" and (now - datetime.fromisoformat(as_of)).total_seconds() > 180:
        stale = True
    return dict(payload, session=session, stale=stale or not payload["points"])


def intraday(symbol):
    """The provider's latest available trading-day minutes, or an explicit empty series."""
    ticker = _stock_ticker(symbol)
    now = now_china()
    key = ("intraday", ticker)
    ttl = 12 if session_state(now) == "open" else 60
    cached = _cached(key, ttl)
    if cached:
        return _intraday_state(cached, now)
    if not _cached(("intraday-error", ticker), 15):
        payload = _minute_series(ticker)
        if payload:
            _remember(key, payload)
            return _intraday_state(payload, now_china())
        _remember(("intraday-error", ticker), True)

    cached = _cached(key, STALE_TTL)
    if cached and cached["points"]:
        payload = dict(cached, reason="分时行情暂不可用，显示最近成功获取的交易日。")
        return _intraday_state(payload, now_china(), stale=True)
    quote = _quotes((ticker,)).get(ticker, {})
    quoted = quote.get("quoteTime")
    return _intraday_state({
        "symbol": symbol, "sessionDate": quoted[:10] if quoted else None,
        "previousClose": quote.get("prevClose"), "points": [], "source": quote.get("source"),
        "fetchedAt": quote.get("fetchedAt"), "asOf": quoted,
        "reason": "仅有最新报价，分时数据源未返回分钟序列。" if quoted else "分时行情暂不可用。",
    }, now_china())
