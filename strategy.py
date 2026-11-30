"""Explainable end-of-day scoring and historical signal replay."""

from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor
from statistics import mean, pstdev
from threading import BoundedSemaphore, Lock

import market
from position_sizing import estimate_kelly
from price_plan import build_price_plan


HOLDING_SESSIONS = 5
SIDE_COST = 0.001
LOOKBACK = 21
KELLY_LOOKBACK = 500
LIQUID_CANDIDATES = 22
REVIEW_LIMIT = 24
SETTLEMENT_BATCH = 24
HISTORY_WORKERS = 6
SCORE_CACHE_LIMIT = 6000
BOARD_LABELS = {"sh": "沪市", "sz": "深市主板", "cy": "创业板", "bj": "北交所"}
INDEX_NAMES = {"sh": "上证指数", "sz": "深证成指", "cy": "创业板指", "bj": "北交所", "etf": "ETF"}
UNRATED = {
    "score": None, "grade": None, "status": "unrated", "momentum": None,
    "volatility": None, "volumeRatio": None, "asOf": None,
    "dailyClose": None, "dailyChangePct": None, "reasons": [], "historySource": None,
}
ASSUMPTION = (
    "以收盘后信号为准，在下一交易日开盘模拟买入并等权分配。目标持有 5 个交易日，"
    "停牌、无量或不利方向的一字行情视作无法成交，卖出顺延至首个可成交的开盘。"
    "每边统一扣减 10 个基点，模拟佣金、适用税费和滑点。"
    "样本取当前自选或按最近成交额挑选的标的，回放可能受样本选择影响。"
)
_history_slots = BoundedSemaphore(HISTORY_WORKERS)
_state_lock = Lock()
_scored_rows = OrderedDict()
_settlement_cursor = 0


def _adjusted(bar):
    value = bar.get("adjustedClose")
    return value if value is not None and value > 0 else None


def _clamp(value):
    return max(0.0, min(1.0, value))


def _rank_row(stock, bars):
    if len(bars) < LOOKBACK:
        raise market.MarketError("日线数据不足，至少需要 21 个交易日。")
    recent = bars[-LOOKBACK:]
    adjusted_prices = [_adjusted(bar) for bar in recent]
    closes = adjusted_prices if all(adjusted_prices) else [bar["close"] for bar in recent]
    current = closes[-1]
    momentum = (current / closes[0] - 1) * 100
    ma_gap = (current / mean(closes[-20:]) - 1) * 100
    returns = [close / previous - 1 for previous, close in zip(closes, closes[1:])]
    volatility = pstdev(returns) * 100
    previous_volume = mean(bar["volume"] for bar in recent[:-1])
    volume_ratio = recent[-1]["volume"] / previous_volume if previous_volume else None

    trend_points = 35 * _clamp(0.5 + ma_gap / 12)
    momentum_points = 35 * _clamp(0.5 + momentum / 24)
    stability_points = 20 * _clamp(1 - volatility / 5)
    volume_confirmation = min(1, (volume_ratio or 0) / 1.5)
    volume_points = 5 + (5 * volume_confirmation if returns[-1] >= 0 else -5 * volume_confirmation)
    score = round(trend_points + momentum_points + stability_points + volume_points, 1)
    grade = "A" if score >= 75 else "B" if score >= 60 else "C" if score >= 45 else "D"

    if recent[-1]["volume"] <= 0:
        status = "watch"
        interpretation = "当日成交量为零，等待可用行情。"
    elif score >= 65 and momentum > 0 and ma_gap > 0:
        status = "entry"
        interpretation = "达到策略的入场分数，且动量与均线条件同时满足。"
    elif score < 43 or (momentum <= -5 and ma_gap < 0):
        status = "exit"
        interpretation = "策略触发持仓风险复核条件。"
    else:
        status = "watch"
        interpretation = "现有指标尚未达到入场或持仓风险复核条件。"

    day_change = (current / closes[-2] - 1) * 100
    volume_text = f"当日量为近 20 个交易日均量的 {volume_ratio:.2f} 倍。" if volume_ratio is not None else "近 20 个交易日均量不可用。"
    reasons = [
        interpretation,
        f"20 个交易日累计涨跌 {momentum:+.2f}%，距 20 日均线 {ma_gap:+.2f}%。",
        f"近 20 个交易日日收益波动 {volatility:.2f}%。{volume_text}",
    ]
    if not all(adjusted_prices):
        reasons.append("复权数据不完整，指标按原始价格计算。")
    return {
        **stock, "price": recent[-1]["close"], "changePct": round(day_change, 2), "score": score,
        "dailyClose": recent[-1]["close"], "dailyChangePct": round(day_change, 2),
        "historySource": recent[-1].get("source"),
        "grade": grade, "status": status, "momentum": round(momentum, 2),
        "volatility": round(volatility, 2), "volumeRatio": round(volume_ratio, 2) if volume_ratio is not None else None,
        "asOf": recent[-1]["date"], "reasons": reasons,
    }


def _read_history(symbol):
    try:
        with _history_slots:
            return market.history(symbol)
    except (market.MarketError, ValueError):
        return []


def _load_histories(symbols):
    symbols = tuple(dict.fromkeys(symbols))
    if not symbols:
        return {}
    with ThreadPoolExecutor(max_workers=min(HISTORY_WORKERS, len(symbols))) as pool:
        return {symbol: bars for symbol, bars in zip(symbols, pool.map(_read_history, symbols)) if bars}


def _source_list(rows, key):
    return " / ".join(sorted({row[key] for row in rows if row.get(key)})) or None


def _remember_score(symbol, scored):
    with _state_lock:
        cached = _scored_rows.get(symbol)
        if cached and cached["asOf"] > scored["asOf"]:
            return
        _scored_rows[symbol] = {key: scored[key] for key in UNRATED}
        _scored_rows.move_to_end(symbol)
        if len(_scored_rows) > SCORE_CACHE_LIMIT:
            _scored_rows.popitem(last=False)


def _expected_completed_date(quote_time):
    quote_date = quote_time[:10] if quote_time else ""
    return quote_date if quote_date <= market.latest_daily_date().isoformat() else ""


def _exchange_breadth(stocks):
    changes = [stock["changePct"] for stock in stocks if stock.get("changePct") is not None]
    return {
        "poolSize": len(stocks), "up": sum(change > 0 for change in changes),
        "down": sum(change < 0 for change in changes), "flat": sum(change == 0 for change in changes),
    }


def _index_details(board, indices):
    return {
        "name": INDEX_NAMES[board], "symbol": None, "price": None, "changePct": None,
        "quoteTime": None, "source": None, "stale": True, **indices.get(board, {}),
    }


def snapshot(board="all"):
    """Read batched listings and cached rule ratings without downloading daily histories."""
    if board not in ("all", "etf") and board not in BOARD_LABELS:
        raise ValueError("请选择支持的市场板块。")
    if board == "etf":
        stocks = [dict(asset, priceDecimals=3) for asset in market.list_etfs()]
        board_labels = {"etf": "ETF"}
        indices = {}
    else:
        stocks = market.list_stocks()
        board_labels = BOARD_LABELS
        try:
            indices = market.index_quotes()
        except market.MarketError:
            indices = {}
    selected = stocks if board == "all" else [stock for stock in stocks if stock["board"] == board]
    quote_time = max((stock.get("quoteTime") or "" for stock in selected), default="") or None
    if board == "etf":
        indices["etf"] = {
            "quoteTime": quote_time, "source": _source_list(selected, "source"),
            "stale": not any(asset.get("price") is not None and not asset.get("stale") for asset in selected),
        }
    boards = {
        key: {
            "id": key, "label": label, **_index_details(key, indices),
            **_exchange_breadth([stock for stock in stocks if stock["board"] == key]),
        }
        for key, label in board_labels.items()
    }
    index_time = max((index.get("quoteTime") or "" for index in indices.values()), default="")
    completed_date = max(_expected_completed_date(index_time), _expected_completed_date(quote_time))
    with _state_lock:
        cache = dict(_scored_rows)
    rows = []
    for stock in selected:
        rated = cache.get(stock["symbol"])
        if rated and rated["asOf"] < completed_date:
            rated = {**UNRATED, "asOf": rated["asOf"], "reasons": ["日线评分待本交易日数据更新。"]}
        rows.append({**stock, **(rated or UNRATED)})
    rows.sort(key=lambda row: (
        row["score"] is None, -(row["score"] or 0), -(row.get("amount") or 0), row["symbol"],
    ))
    count = Counter(row["status"] for row in rows)
    summary = {
        **_index_details("sh" if board == "all" else board, indices), **_exchange_breadth(selected),
        "pool": board_labels.get(board, "全市场 A 股"), "totalPoolSize": len(stocks),
        "entry": count["entry"], "watch": count["watch"], "exit": count["exit"],
        "rated": len(rows) - count["unrated"], "unrated": count["unrated"],
        "session": market.session_state(),
    }
    summary["asOf"] = summary["quoteTime"][:10] if summary["quoteTime"] else None
    return {
        "asOf": quote_time[:10] if quote_time else None, "quoteTime": quote_time, "rows": rows,
        "market": summary, "boards": boards, "historySource": _source_list(rows, "historySource"),
        "quoteSource": _source_list(rows, "source"),
        "unavailable": [row["symbol"] for row in rows if row.get("price") is None],
    }


def _liquid_candidates(stocks):
    active = [stock for stock in stocks if (stock.get("amount") or 0) > 0 and stock.get("price")]
    active.sort(key=lambda stock: (-stock["amount"], stock["symbol"]))
    return active[:LIQUID_CANDIDATES]


def _watch_candidates(stocks, symbols):
    by_symbol = {stock["symbol"]: stock for stock in stocks}
    selected = []
    for symbol in symbols:
        asset = by_symbol.get(symbol)
        if asset is None:
            try:
                asset = market.stock(symbol)
            except market.MarketError:
                continue
        if asset is not None:
            selected.append(asset)
    return selected


def _research_universe(symbols):
    try:
        return market.list_stocks()
    except market.MarketError:
        if not symbols:
            raise
        return []


def research_snapshot(symbols=()):
    """Evaluate watchlist stocks and a liquid daily cohort for signal recording."""
    symbols = tuple(dict.fromkeys(symbols))
    stocks = _research_universe(symbols)
    cohort = {stock["symbol"]: stock for stock in [*_watch_candidates(stocks, symbols), *_liquid_candidates(stocks)]}
    histories = _load_histories([*cohort, market.BENCHMARK])
    benchmark = histories.pop(market.BENCHMARK, [])
    as_of = benchmark[-1]["date"] if benchmark else None
    rows = []
    for symbol, stock in cohort.items():
        bars = histories.get(symbol, [])
        if len(bars) >= LOOKBACK and bars[-1]["date"] == as_of:
            row = _rank_row(stock, bars)
            _remember_score(symbol, row)
            rows.append(row)
    rows.sort(key=lambda row: (-row["score"], row["symbol"]))
    rated = {row["symbol"] for row in rows}
    return {
        "asOf": as_of, "rows": rows, "historySource": _source_list(rows, "historySource"),
        "unavailable": [symbol for symbol in dict.fromkeys([*symbols, *cohort]) if symbol not in rated],
        "poolSize": len(cohort),
    }


def detail(symbol):
    listed = market.stock(symbol)
    if listed is None:
        raise ValueError("代码不在当前 A 股或 ETF 列表中。")
    is_etf = listed.get("assetType") == "etf" or listed.get("board") == "etf"
    price_decimals = 3 if is_etf else 2
    try:
        quote = market.quotes([symbol]).get(symbol)
    except market.MarketError:
        quote = None
    listed_time = listed.get("quoteTime") or ""
    quote_time = (quote or {}).get("quoteTime") or ""
    if listed.get("price") is not None and (quote is None or listed_time > quote_time):
        quote = {key: listed.get(key) for key in (
            "symbol", "name", "price", "prevClose", "changePct", "volume", "amount",
            "quoteTime", "fetchedAt", "source", "stale", "open", "high", "low",
        )}
    if quote is not None:
        quote = {**quote, "priceDecimals": price_decimals}
    bars = _read_history(symbol)
    bar_date = bars[-1]["date"] if bars else None
    benchmark = _read_history(market.BENCHMARK) if len(bars) >= LOOKBACK else []
    observed_date = max(benchmark[-1]["date"] if benchmark else "",
                        _expected_completed_date(quote.get("quoteTime") if quote else None))
    stale = bar_date is not None and bar_date < observed_date
    history_source = bars[-1].get("source") if bars else None
    if len(bars) >= LOOKBACK and not stale:
        ranking = _rank_row(listed, bars)
        _remember_score(symbol, ranking)
        daily = {key: ranking[key] for key in UNRATED}
        history_reason = None
        history_status = "ready"
    else:
        if stale:
            history_status = "stale"
            history_reason = "个股最新日线落后于市场交易日期，等待可用行情。"
        elif bars:
            history_status = "insufficient"
            history_reason = "日线数据不足，策略评分至少需要 21 个交易日。"
        else:
            history_status = "unavailable"
            history_reason = "历史日线暂不可用。"
        daily = {
            **UNRATED, "asOf": bar_date, "dailyClose": bars[-1]["close"] if bars else None,
            "historySource": history_source, "reasons": [history_reason],
        }
    stock = {**listed, **(quote or {}), **daily, "priceDecimals": price_decimals}
    if stock.get("price") is not None:
        stock["priceBasis"] = "quote"
    elif daily["dailyClose"] is not None:
        stock.update(price=daily["dailyClose"], changePct=daily["dailyChangePct"], priceBasis="daily_close")
    price_plan = build_price_plan(bars, price_decimals=price_decimals)
    returns, from_date = kelly_trade_sample(stock, bars, benchmark) if benchmark and not stale else ([], None)
    sample_kind = "同一 ETF 日线规则回放" if is_etf else "同股日线规则回放"
    sizing = estimate_kelly(returns, sample_kind=sample_kind, as_of=bar_date)
    sizing.update({
        "fromDate": from_date, "holdingSessions": HOLDING_SESSIONS,
        "costBps": round(SIDE_COST * 2 * 10000),
        "sampleMethod": (
            "按本标的日线入场规则回放。收盘确认，下一交易日开盘模拟入场，目标持有 5 个交易日。"
            "样本交易不重叠，双边合计 20 个基点的模拟成本。价位线是另一套观察条件。"
        ),
    })
    if history_reason:
        sizing["why"] = history_reason
    elif not benchmark:
        sizing["why"] = "基准日线暂不可用，无法确认市场交易日和持有期。"
    if stale or not bars or bars[-1]["volume"] <= 0:
        reason = history_reason or "最新日线没有成交量，等待可用行情。"
        price_plan.update(status="unavailable", reason=reason, lines=[], riskReward=None)
        sizing.update(status="insufficient", why=reason, allocationPct=None)
    return {
        "stock": stock, "bars": bars, "quote": quote, "historySource": history_source,
        "pricePlan": price_plan, "positionSizing": sizing, "historyStatus": history_status,
    }


def _series(bars):
    by_date = {bar["date"]: bar for bar in bars}
    indices = {bar["date"]: index for index, bar in enumerate(bars)}
    return bars, by_date, indices, all(_adjusted(bar) for bar in bars)


def _open_value(bar, use_adjusted):
    return bar["open"] * _adjusted(bar) / bar["close"] if use_adjusted else bar["open"]


def _can_trade(series, day, *, buy):
    bars, by_date, indices, _ = series
    current = by_date.get(day)
    if not current or current["volume"] <= 0:
        return False
    position = indices[day]
    if position and current["high"] == current["low"]:
        previous = bars[position - 1]["close"]
        return current["open"] < previous if buy else current["open"] > previous
    return True


def _first_exit_index(series, dates, start):
    return next((index for index in range(start, len(dates))
                 if _can_trade(series, dates[index], buy=False)), None)


def kelly_trade_sample(stock, bars, benchmark):
    """Replay this stock's rule signals once per completed, non-overlapping trade."""
    if not bars:
        return [], None
    dates = [bar["date"] for bar in benchmark if bar["date"] <= bars[-1]["date"]][-KELLY_LOOKBACK:]
    if not dates:
        return [], None

    values = _series(bars)
    _, by_date, indices, use_adjusted = values
    index = 0
    returns = []
    # Use the market calendar so a suspension does not count as a tradable opening.
    while index + 1 + HOLDING_SESSIONS < len(dates):
        day = dates[index]
        stock_index = indices.get(day)
        entry_index = index + 1
        entry_day = dates[entry_index]
        index = entry_index
        if stock_index is None or stock_index < LOOKBACK - 1 or not _can_trade(values, entry_day, buy=True):
            continue
        trailing = bars[stock_index - LOOKBACK + 1:stock_index + 1]
        if _rank_row(stock, trailing)["status"] != "entry":
            continue
        exit_index = _first_exit_index(values, dates, entry_index + HOLDING_SESSIONS)
        if exit_index is None:
            break
        entry, exit_ = by_date[entry_day], by_date[dates[exit_index]]
        if use_adjusted or (_adjusted(entry) is not None and _adjusted(exit_) is not None):
            gross = _open_value(exit_, True) / _open_value(entry, True)
            returns.append(round((gross * (1 - SIDE_COST) ** 2 - 1) * 100, 6))
        index = exit_index
    return returns, dates[0]


def _pct(multiplier):
    return round((multiplier - 1) * 100, 2)


def _max_drawdown(equity):
    peak = 100.0
    worst = 0.0
    for point in equity:
        peak = max(peak, point["strategy"])
        worst = min(worst, point["strategy"] / peak - 1)
    return round(-worst * 100, 2)


def _settlement_symbols(items):
    global _settlement_cursor
    symbols = list(dict.fromkeys(
        item["symbol"] for item in items if isinstance(item.get("symbol"), str)
    ))
    if len(symbols) <= SETTLEMENT_BATCH:
        return symbols
    with _state_lock:
        offset = _settlement_cursor % len(symbols)
        _settlement_cursor = (offset + SETTLEMENT_BATCH) % len(symbols)
    return (symbols[offset:] + symbols[:offset])[:SETTLEMENT_BATCH]


def settle_observations(records):
    """Resolve saved entry signals using completed sessions that followed each signal."""
    defaults = {
        "status": "pending", "entryDate": None, "entryPrice": None, "exitDate": None,
        "exitPrice": None, "returnPct": None, "benchmarkReturnPct": None,
    }
    observations = [{**defaults, **record} for record in records]
    unresolved = []
    for item in observations:
        if item["status"] in ("completed", "unfilled"):
            continue
        if item["status"] != "open":
            item.update(defaults)
        unresolved.append(item)
    if not unresolved:
        return observations

    benchmark = _read_history(market.BENCHMARK)
    if len(benchmark) < 2:
        return observations
    dates = [bar["date"] for bar in benchmark]
    indices = {day: index for index, day in enumerate(dates)}
    due = []
    for item in unresolved:
        if item["status"] == "open":
            entry_index = indices.get(item["entryDate"])
            if entry_index is not None and entry_index + HOLDING_SESSIONS < len(dates):
                due.append(item)
        else:
            signal_index = indices.get(item.get("signalDate"))
            if signal_index is not None and signal_index + 1 < len(dates):
                due.append(item)
    histories = _load_histories(_settlement_symbols(due))
    series = {symbol: _series(bars) for symbol, bars in histories.items()}
    benchmark_bars = {bar["date"]: bar for bar in benchmark}

    for item in due:
        symbol = item.get("symbol")
        if not isinstance(symbol, str) or symbol not in series:
            continue
        values = series[symbol]
        bars, by_date, _, use_adjusted = values
        signal_day = item.get("signalDate")
        if not isinstance(signal_day, str):
            continue

        signal_index = indices.get(signal_day)
        if item["status"] == "open":
            entry_day = item["entryDate"]
            if not isinstance(entry_day, str) or entry_day <= signal_day or entry_day not in indices:
                continue
            if signal_index is not None and indices[entry_day] != signal_index + 1:
                continue
        else:
            if signal_index is None or signal_index + 1 >= len(dates):
                continue
            entry_day = dates[signal_index + 1]
            # Missing history could reflect a delayed feed. A later bar confirms a gap.
            if entry_day not in by_date and bars[-1]["date"] < entry_day:
                continue
            if not _can_trade(values, entry_day, buy=True):
                item["status"] = "unfilled"
                continue
            item.update({"status": "open", "entryDate": entry_day, "entryPrice": by_date[entry_day]["open"]})

        entry = by_date.get(entry_day)
        if entry is None:
            continue
        exit_index = _first_exit_index(values, dates, indices[entry_day] + HOLDING_SESSIONS)
        if exit_index is None:
            continue

        exit_day = dates[exit_index]
        exit_bar = by_date[exit_day]
        multiplier = _open_value(exit_bar, use_adjusted) / _open_value(entry, use_adjusted) * (1 - SIDE_COST) ** 2
        reference = None
        if entry_day in benchmark_bars and exit_day in benchmark_bars:
            reference = _pct(benchmark_bars[exit_day]["open"] / benchmark_bars[entry_day]["open"])
        item.update({
            "status": "completed", "entryPrice": entry["open"], "exitDate": exit_day,
            "exitPrice": exit_bar["open"], "returnPct": _pct(multiplier), "benchmarkReturnPct": reference,
        })
    return observations


def review(symbols=()):
    symbols = tuple(dict.fromkeys(symbols))
    stocks = _research_universe(symbols)
    watch = _watch_candidates(stocks, symbols)
    requested = watch if symbols else _liquid_candidates(stocks)
    resolved = {asset["symbol"] for asset in watch}
    pool = "按最近成交额选取的 A 股样本"
    if symbols:
        pool = "当前自选（含 ETF）" if any(asset.get("assetType") == "etf" for asset in watch) else "当前自选股"
    stock_info = {stock["symbol"]: stock for stock in requested[:REVIEW_LIMIT]}
    histories = _load_histories([*stock_info, market.BENCHMARK]) if stock_info else {}
    benchmark = histories.pop(market.BENCHMARK, [])
    dates = [bar["date"] for bar in benchmark[-156:]]
    histories = {
        symbol: bars for symbol, bars in histories.items()
        if len(bars) >= LOOKBACK and dates and bars[-1]["date"] >= dates[0]
        and bars[LOOKBACK - 1]["date"] < dates[-1]
    }
    unavailable = [symbol for symbol in stock_info if symbol not in histories]
    unavailable.extend(symbol for symbol in symbols if symbol not in resolved)
    scope = {
        "pool": pool, "requestedSize": len(symbols) if symbols else len(requested), "selectedSize": len(stock_info),
        "poolSize": len(histories), "benchmark": "沪深300", "holdingSessions": HOLDING_SESSIONS,
        "costBps": round(SIDE_COST * 2 * 10000), "assumption": ASSUMPTION,
    }
    if not histories or len(dates) < 2:
        why = "本次样本没有足够日线用于复盘。" if len(dates) >= 2 else "当前无法取得足够日线用于复盘。"
        return {
            "status": "unavailable", "asOf": dates[-1] if dates else None, "unavailable": unavailable,
            "summary": {**scope, "signals": 0, "completed": 0, "open": 0, "unfilled": 0, "why": why},
            "events": [], "equity": [],
        }
    series = {symbol: _series(bars) for symbol, bars in histories.items()}
    benchmark_bars = {bar["date"]: bar for bar in benchmark}
    events = []
    equity = [{"date": dates[0], "strategy": 100.0, "benchmark": 100.0}]
    strategy_value = 100.0
    reference_value = 100.0
    signal_index = 0
    while signal_index < len(dates) - 1:
        signal_day = dates[signal_index]
        start = signal_index + 1
        entry_day = dates[start]
        positions = []
        attempts = 0
        for symbol, values in series.items():
            bars, by_date, indices, use_adjusted = values
            at = indices.get(signal_day)
            if at is None or at < LOOKBACK - 1:
                continue
            ranking = _rank_row(stock_info[symbol], bars[at - LOOKBACK + 1:at + 1])
            if ranking["status"] != "entry":
                continue
            attempts += 1
            event = {
                "symbol": symbol, "name": ranking["name"], "signalDate": signal_day, "entryDate": None,
                "exitDate": None, "entryPrice": None, "exitPrice": None, "returnPct": None,
                "benchmarkReturnPct": None, "score": ranking["score"], "status": "unfilled",
                "assetType": ranking.get("assetType", "stock"), "priceDecimals": ranking.get("priceDecimals", 2),
            }
            events.append(event)
            if not _can_trade(values, entry_day, buy=True):
                continue
            entry = by_date[entry_day]
            entry_value = _open_value(entry, use_adjusted)
            event.update({"entryDate": entry_day, "entryPrice": entry["open"], "status": "open"})
            positions.append({"series": values, "event": event, "entry": entry_value, "last": entry_value})

        planned_end = start + HOLDING_SESSIONS
        day_index = start
        while day_index < len(dates):
            day = dates[day_index]
            portfolio_factor = float(attempts - len(positions))
            for position in positions:
                values = position["series"]
                event = position["event"]
                if event["status"] == "open":
                    bar = values[1].get(day)
                    if bar:
                        position["last"] = _open_value(bar, values[3])
                    if day_index >= planned_end and _can_trade(values, day, buy=False):
                        position["exit_factor"] = position["last"] / position["entry"] * (1 - SIDE_COST) ** 2
                        reference = benchmark_bars[day]["open"] / benchmark_bars[entry_day]["open"]
                        event.update({
                            "exitDate": day, "exitPrice": bar["open"], "returnPct": _pct(position["exit_factor"]),
                            "status": "completed", "benchmarkReturnPct": _pct(reference),
                        })
                portfolio_factor += position.get("exit_factor", position["last"] / position["entry"] * (1 - SIDE_COST))
            current_value = strategy_value * (portfolio_factor / attempts if attempts else 1)
            reference_value *= benchmark_bars[day]["open"] / benchmark_bars[dates[day_index - 1]]["open"]
            equity.append({"date": day, "strategy": round(current_value, 4), "benchmark": round(reference_value, 4)})
            day_index += 1
            if not positions or (day_index > planned_end and all(position["event"]["status"] == "completed" for position in positions)):
                break
        strategy_value = current_value
        signal_index = day_index - 1

    completed = [event for event in events if event["status"] == "completed"]
    returns = [event["returnPct"] for event in completed]
    total = _pct(strategy_value / 100)
    reference_total = _pct(reference_value / 100)
    summary = {
        **scope,
        "signals": len(events), "completed": len(completed), "unfilled": sum(event["status"] == "unfilled" for event in events),
        "open": sum(event["status"] == "open" for event in events),
        "winRate": round(sum(value > 0 for value in returns) / len(returns) * 100, 2) if returns else None,
        "averageReturn": round(mean(returns), 2) if returns else None, "benchmarkReturn": reference_total,
        "excessReturn": round(total - reference_total, 2),
        "maxDrawdown": _max_drawdown(equity), "totalReturn": total,
        "fromDate": dates[0], "toDate": dates[-1],
    }
    events.sort(key=lambda event: (event["signalDate"], event["score"]), reverse=True)
    return {
        "status": "ready", "asOf": dates[-1], "summary": summary,
        "events": events, "equity": equity, "unavailable": unavailable,
    }
