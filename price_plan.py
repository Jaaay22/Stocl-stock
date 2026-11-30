"""Fibonacci observation levels computed from completed daily candles."""

import math
from collections.abc import Iterable, Mapping
from datetime import date


LOOKBACK = 60
MIN_BARS = 20
PIVOT_NEIGHBORS = 2
MIN_SWING_SESSIONS = 3
MIN_SWING_PCT = 0.03
RETRACEMENTS = (0.382, 0.5, 0.618)
EXTENSION = 1.272
METHOD = (
    "最多使用最近 60 根完整日线，局部低点和高点需由前后各 2 根日线确认。"
    "选最近一段跨度至少 3 个交易日、振幅至少 3% 且不少于 4 个最小价格变动单位的上升摆动。"
    "回撤位按摆动高点向下计算，延伸位按摆动低点加上 1.272 倍振幅计算。"
    "摆动高点之后如有收盘价跌破 61.8% 回撤位，该区间失效。"
    "潜在盈亏比按观察入场价计算，未计佣金和滑点。"
)


def _positive(value):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if math.isfinite(value) and value > 0 else None


def _session_date(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value if parsed.isoformat() == value else None


def _pivot_indices(candles, key, *, low):
    values = [candle[key] for candle in candles]
    edges = PIVOT_NEIGHBORS
    for index in range(edges, len(values) - edges):
        center = values[index]
        neighbors = values[index - edges:index] + values[index + 1:index + edges + 1]
        if low and center <= min(neighbors) and center < max(neighbors):
            yield index
        if not low and center >= max(neighbors) and center > min(neighbors):
            yield index


def _rising_swing(candles, minimum_tick_span):
    lows = list(_pivot_indices(candles, "low", low=True))
    highs = list(_pivot_indices(candles, "high", low=False))
    for high_index in reversed(highs):
        high = candles[high_index]
        for low_index in reversed(lows):
            if high_index - low_index < MIN_SWING_SESSIONS:
                continue
            low = candles[low_index]
            span = high["high"] - low["low"]
            minimum = max(low["low"] * MIN_SWING_PCT, minimum_tick_span)
            if span < minimum and not math.isclose(span, minimum, rel_tol=1e-12):
                continue
            leg = candles[low_index:high_index + 1]
            if low["low"] == min(bar["low"] for bar in leg) and high["high"] == max(bar["high"] for bar in leg):
                return low, high
    return None


def build_price_plan(bars, *, price_decimals=2):
    """Return a plan from completed daily OHLC; an open intraday candle is excluded upstream."""

    def price(value):
        return round(value, price_decimals)

    result = {
        "status": "unavailable", "reason": "日线数据不足，至少需要 20 根完整日线。",
        "asOf": None, "swing": None, "levels": [], "lines": [], "riskReward": None,
        "currentPrice": None, "lookback": 0, "method": METHOD, "priceDecimals": price_decimals,
    }
    if not isinstance(bars, Iterable):
        return result

    dated = []
    for bar in bars:
        day = _session_date(bar.get("date")) if isinstance(bar, Mapping) else None
        if day is None:
            result["reason"] = "历史日线缺少有效交易日期。"
            return result
        dated.append((day, bar))
    dated.sort(key=lambda item: item[0])
    recent = dated[-LOOKBACK:]
    result["lookback"] = len(recent)
    if not recent:
        return result
    latest_date, latest = recent[-1]
    result["asOf"] = latest_date
    latest_close = _positive(latest.get("close"))
    result["currentPrice"] = price(latest_close) if latest_close is not None else None
    if len(recent) < MIN_BARS:
        return result
    if len({day for day, _ in recent}) != len(recent):
        result["reason"] = "近期日线包含重复交易日期。"
        return result

    candles = []
    for day, bar in recent:
        open_, high, low, close = (_positive(bar.get(key)) for key in ("open", "high", "low", "close"))
        if None in (open_, high, low, close) or low > min(open_, close) or high < max(open_, close):
            result["reason"] = f"{day} 的日线价格缺失或不一致。"
            return result
        adjusted = _positive(bar.get("adjustedClose"))
        candles.append({"date": day, "open": open_, "high": high, "low": low, "close": close, "adjusted": adjusted})

    if all(bar["adjusted"] is not None for bar in candles):
        basis = "adjusted_to_latest"
        result["method"] += "使用复权因子把历史高低价转换到最新收盘价口径。"
        latest_factor = candles[-1]["adjusted"] / candles[-1]["close"]
        if _positive(latest_factor) is None:
            result["reason"] = "最新复权因子超出有效范围。"
            return result
        for bar in candles:
            factor = bar["adjusted"] / bar["close"] / latest_factor
            high, low, close = (_positive(bar[key] * factor) for key in ("high", "low", "close"))
            if None in (high, low, close):
                result["reason"] = "历史复权价超出有效范围。"
                return result
            bar["high"], bar["low"], bar["close"] = high, low, close
    else:
        basis = "raw"
        result["method"] += "复权数据不完整，使用原始价格，除权除息可能影响区间。"
        for previous, current in zip(candles, candles[1:]):
            gap = current["open"] / previous["close"]
            if gap <= 0.76 or gap >= 1.24:
                result["reason"] = "原始价格存在至少 24% 的隔夜跳空，缺少完整复权数据，无法确认区间。"
                return result

    swing = _rising_swing(candles, 4 * 10.0 ** -price_decimals)
    if swing is None:
        result.update(status="watch", reason="近期未找到满足条件且已确认的上升摆动。")
        return result

    low_bar, high_bar = swing
    low, high = low_bar["low"], high_bar["high"]
    span = high - low
    support = {ratio: price(high - ratio * span) for ratio in RETRACEMENTS}
    extension = price(low + EXTENSION * span)
    if _positive(extension) is None:
        result["reason"] = "计算得到的价格水平超出有效范围。"
        return result
    result["swing"] = {
        "low": price(low), "high": price(high), "lowDate": low_bar["date"],
        "highDate": high_bar["date"], "basis": basis,
    }
    result["levels"] = [{"ratio": ratio, "price": support[ratio]} for ratio in RETRACEMENTS]
    result["levels"].append({"ratio": EXTENSION, "price": extension})
    current = result["currentPrice"]
    swing_high = result["swing"]["high"]
    if current < support[0.618]:
        result.update(status="invalid", reason="最新收盘价已跌破 61.8% 回撤位，原观察区间失效。")
        return result
    if any(price(bar["close"]) < support[0.618] for bar in candles if bar["date"] > high_bar["date"]):
        result.update(status="invalid", reason="摆动高点之后曾收盘跌破 61.8% 回撤位，原观察区间已失效。")
        return result
    if current >= extension:
        result.update(status="invalid", reason="最新收盘价已达到或越过 127.2% 延伸位，前方暂无该区间的目标。")
        return result
    if current == swing_high:
        result.update(status="watch", reason="最新收盘价正好触及前高，等待进一步的价格确认。")
        return result

    measure = next(ratio for ratio in RETRACEMENTS if support[ratio] <= current)
    entry = support[measure]
    stop = support[0.618] if measure < 0.618 else result["swing"]["low"]
    extended = current > swing_high
    target = extension if extended else swing_high
    if not 0 < stop < entry <= current < target:
        result.update(status="watch", reason="按价格最小变动单位取整后，观察、目标和失效价格之间的距离不足。")
        return result

    ratio_label = f"{measure:.1%}"
    if extended:
        reason = "收盘价高于前高，延伸目标完全基于 127.2% 比例假设，等待进一步确认。"
    else:
        reason = f"关注 {ratio_label} 回撤位，前高为目标观察线。"
    if entry == current:
        reason += "收盘价已触及回调观察线。"
    result.update(
        status="watch" if extended else "ready", reason=reason,
        lines=[
            {"kind": "entry", "label": "回调观察线", "price": entry},
            {"kind": "target", "label": "目标观察线（假设延伸）" if extended else "目标观察线（前高）", "price": target},
            {"kind": "stop", "label": "失效线", "price": stop},
        ],
        riskReward=round((target - entry) / (entry - stop), 2),
    )
    return result
