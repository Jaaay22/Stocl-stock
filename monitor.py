"""Run price and volume rules independently of the open browser."""

from datetime import datetime, timezone
from math import isfinite
from threading import Lock
from zoneinfo import ZoneInfo

import market

CHINA = ZoneInfo("Asia/Shanghai")
RULE_LABELS = {
    "above": "价格上穿",
    "below": "价格下穿",
    "change_up": "涨幅达到",
    "change_down": "跌幅达到",
    "volume": "成交量达到近20日均量的倍数",
}


def china_now():
    return datetime.now(CHINA)


def quote_time(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=CHINA)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


class Monitor:
    def __init__(self, store):
        self.store = store
        self.check_lock = Lock()
        self.results = {}
        self.volumes = {}

    def volume_ratio(self, symbol, quote, quoted_at):
        if not number(quote.get("volume")):
            return None
        today = quoted_at.astimezone(CHINA).date().isoformat()
        cached = self.volumes.get(symbol)
        if cached is None or cached[0] != today:
            try:
                bars = market.history(symbol)
            except market.MarketError:
                return None
            prior = [
                bar["volume"] for bar in bars
                if bar["date"][:10] < today and number(bar.get("volume")) and bar["volume"] > 0
            ][-20:]
            average = sum(prior) / 20 if len(prior) == 20 else None
            self.volumes[symbol] = (today, average)
        else:
            average = cached[1]
        return quote["volume"] / average if average else None

    def matched(self, alert, quote, quoted_at):
        kind, threshold = alert["kind"], alert["threshold"]
        if kind == "above":
            return quote["price"] >= threshold
        if kind == "below":
            return quote["price"] <= threshold
        if kind == "volume":
            ratio = self.volume_ratio(alert["symbol"], quote, quoted_at)
            return ratio >= threshold if ratio is not None else None
        change = quote.get("changePct")
        if not number(change):
            return None
        return change >= threshold if kind == "change_up" else change <= -threshold

    def check(self, force=False, now=None):
        now = now or china_now()
        live_open = market.session_state(now) == "open"
        checked = quote_time(self.results.get("lastCheckedAt"))
        if not live_open and not force and checked and (now - checked).total_seconds() < 900:
            return
        if not self.check_lock.acquire(blocking=False):
            return
        try:
            items, alerts, _ = self.store.watchlist()
            symbols = [item["symbol"] for item in items]
            quotes, error = {}, None
            try:
                if symbols:
                    quotes = market.quotes(symbols)
            except market.MarketError as exc:
                error = str(exc)
            previous_quotes = self.results.get("quotes", {})
            for symbol in symbols:
                if symbol not in quotes and symbol in previous_quotes:
                    quotes[symbol] = {**previous_quotes[symbol], "stale": True}
            valid_times = {}
            for symbol, data in quotes.items():
                data = quotes[symbol] = dict(data)
                observed = quote_time(data.get("quoteTime"))
                if live_open:
                    age = (now - observed).total_seconds() if observed else None
                    data["stale"] = bool(
                        data.get("stale") or age is None or not -20 <= age <= 180
                    )
                if observed and not data.get("stale") and number(data.get("price")):
                    valid_times[symbol] = observed
            if live_open:
                for alert in alerts:
                    symbol = alert["symbol"]
                    if alert["enabled"] and symbol in valid_times:
                        data, observed = quotes[symbol], valid_times[symbol]
                        is_matched = self.matched(alert, data, observed)
                        if is_matched is not None:
                            self.store.observe(
                                alert["id"], is_matched,
                                observed.astimezone(timezone.utc).isoformat(timespec="seconds"),
                                data["price"], now.isoformat(timespec="seconds"),
                            )
            self.results = {
                "quotes": quotes,
                "lastCheckedAt": now.isoformat(timespec="seconds"),
                "error": error,
            }
        finally:
            self.check_lock.release()

    def state(self):
        items, alerts, events = self.store.watchlist()
        result = self.results
        now = china_now()
        session = market.session_state(now)
        session_open = session == "open"
        quotes = {}
        for item in items:
            symbol = item["symbol"]
            source = result.get("quotes", {}).get(symbol)
            if source:
                quotes[symbol] = dict(source)
                if session_open:
                    quoted = quote_time(source.get("quoteTime"))
                    if not quoted or not -20 <= (now - quoted).total_seconds() <= 180:
                        quotes[symbol]["stale"] = True
        return {
            "items": items,
            "alerts": [
                {key: (bool(alert[key]) if key == "enabled" else alert[key])
                 for key in ("id", "symbol", "kind", "threshold", "enabled", "lastTriggeredAt")}
                for alert in alerts
            ],
            "events": [
                {
                    "id": event["id"], "symbol": event["symbol"], "price": event["price"],
                    "at": event["at"],
                    "reason": f'{RULE_LABELS[event["kind"]]} {event["threshold"]:g}'
                              + ("%" if event["kind"].startswith("change") else ""),
                }
                for event in events
            ],
            "quotes": quotes,
            "scheduler": {
                "active": session_open, "session": session,
                "lastCheckedAt": result.get("lastCheckedAt"),
                "error": result.get("error"),
            },
        }
