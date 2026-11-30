"""Single-stock Kelly sizing from completed, non-overlapping replay trades."""

from collections.abc import Mapping
from math import isfinite, sqrt
from statistics import fmean


FRACTION = 0.25
CAP_PCT = 5.0
MIN_MEAN_PCT = 0.01
ROUNDING_NOISE_PCT = 1e-9
WIN_RATE_Z = 1.2815515655446004  # One-sided 90% Wilson lower bound.
FORMULA = (
    "f* = p / l − (1 − p) / g。p 是非持平交易的历史胜率，g 和 l 分别是平均净盈利率和平均净亏损幅度，"
    "均按小数代入。原始凯利值为 f* × 100%。通过样本检查后，仓位参考为 min(5%, max(0%, ¼ × f* × 100%))。"
)


def _validated_returns(returns_pct):
    if returns_pct is None:
        return []
    if isinstance(returns_pct, (str, bytes, Mapping)):
        return None
    try:
        values = []
        for value in returns_pct:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            value = float(value)
            if not isfinite(value) or value < -100:
                return None
            values.append(value)
        return values
    except (TypeError, OverflowError):
        return None


def _wilson_lower_bound(win_rate, count):
    z_squared = WIN_RATE_Z**2
    center = win_rate + z_squared / (2 * count)
    margin = WIN_RATE_Z * sqrt(win_rate * (1 - win_rate) / count + z_squared / (4 * count**2))
    return (center - margin) / (1 + z_squared / count)


def estimate_kelly(returns_pct, *, sample_kind, as_of, min_trades=20):
    """Estimate a quarter-Kelly capital allocation using net trade returns in percentage points.

    ``returns_pct`` must come from completed, non-overlapping trades of one symbol.
    The binary approximation uses historical group means as fixed payoffs. A flat
    outcome contributes zero log growth at any allocation and is excluded from p.
    ``allocationPct`` is None when the input cannot support a size and is zero
    when valid data does not establish an edge under the heuristic checks.
    """
    if isinstance(min_trades, bool) or not isinstance(min_trades, int) or min_trades < 1:
        raise ValueError("min_trades must be a positive integer")

    result = {
        "status": "insufficient", "sampleKind": sample_kind, "asOf": as_of,
        "sampleCount": 0, "minTrades": min_trades, "wins": 0, "losses": 0, "flat": 0,
        "winRate": None, "avgWinPct": None, "avgLossPct": None, "payoffRatio": None,
        "rawKellyPct": None, "fraction": FRACTION, "capPct": CAP_PCT, "allocationPct": None,
        "why": "", "formula": FORMULA,
    }
    values = _validated_returns(returns_pct)
    if values is None:
        return {**result, "why": "历史收益样本含无效记录，无法估算仓位。"}

    gains = [value for value in values if value > ROUNDING_NOISE_PCT]
    losses = [-value for value in values if value < -ROUNDING_NOISE_PCT]
    count = len(gains) + len(losses)
    try:
        avg_win = fmean(gains) if gains else None
        avg_loss = fmean(losses) if losses else None
    except OverflowError:
        return {**result, "why": "历史收益样本含无效记录，无法估算仓位。"}
    win_rate = len(gains) / count if count else None
    payoff = avg_win / avg_loss if gains and losses else None
    if payoff is not None and not isfinite(payoff):
        return {**result, "why": "历史收益样本含无效记录，无法估算仓位。"}
    result.update({
        "sampleCount": len(values), "wins": len(gains), "losses": len(losses), "flat": len(values) - count,
        "winRate": round(win_rate * 100, 2) if count else None,
        "avgWinPct": round(avg_win, 4) if gains else None,
        "avgLossPct": round(avg_loss, 4) if losses else None,
        "payoffRatio": round(payoff, 4) if payoff is not None else None,
    })
    if count < min_trades:
        return {**result, "why": f"同股已完成的非持平回放为 {count} 笔，低于 {min_trades} 笔。"}
    if not gains:
        return {**result, "status": "no_edge", "allocationPct": 0.0,
                "why": "历史样本中没有盈利交易，未发现正优势。"}
    if not losses:
        return {**result, "why": "历史样本没有亏损交易，缺少估算平均亏损率的依据。"}
    if min(avg_win, avg_loss) < MIN_MEAN_PCT:
        return {**result, "why": "平均盈亏幅度有一项低于 0.01%，凯利值会对微小变动过于敏感。"}

    # Set the derivative of p*log(1 + f*g) + (1-p)*log(1 - f*l) to zero.
    gain = avg_win / 100
    loss = avg_loss / 100
    raw_pct = (win_rate / loss - (1 - win_rate) / gain) * 100
    result["rawKellyPct"] = round(raw_pct, 2)
    no_edge = {**result, "status": "no_edge", "allocationPct": 0.0}
    if raw_pct <= 0:
        return {**no_edge, "why": "历史净收益未显示正优势。"}

    # This is a small-sample sensitivity check, not a forecast confidence interval.
    low_win_rate = _wilson_lower_bound(win_rate, count)
    if low_win_rate * gain <= (1 - low_win_rate) * loss:
        return {**no_edge, "why": "按样本波动下调历史胜率后，估算优势未能保持为正。"}
    edge = win_rate * avg_win - (1 - win_rate) * avg_loss
    if edge <= max(gains) / count:
        return {**no_edge, "why": "移除最大一笔盈利后，估算优势未能保持为正。"}

    return {
        **result, "status": "ready", "allocationPct": round(min(CAP_PCT, FRACTION * raw_pct), 2),
        "why": "使用同股完成交易的扣费后盈亏估算。仓位参考取四分之一凯利，最高为总资金的 5%。",
    }
