import json
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import market


SUNDAY = datetime(2026, 11, 29, 19, tzinfo=market.CHINA)


def provider_row(symbol, market_id, *, status=13, price=10):
    return {
        "f12": symbol, "f13": market_id, "f14": symbol, "f26": 20010101, "f292": status,
        "f2": price, "f18": 9, "f3": 11.1, "f5": 100, "f6": 100000,
        "f100": "银行", "f124": 1795764751, "f15": 11, "f16": 9, "f17": 9.5,
    }


class MarketTests(unittest.TestCase):
    def test_universe_filters_inactive_and_other_products_but_keeps_paused_stocks(self):
        rows = [
            provider_row("600001", 1, status=7, price="-"), provider_row("689009", 1),
            provider_row("810011", 0), provider_row("688981", 1), provider_row("000001", 0, status=6, price="-"),
            provider_row("300750", 0), provider_row("920001", 0),
        ]
        with patch.object(market, "_universe_page", return_value=(len(rows), rows)), patch.object(
            market, "MIN_BOARD_STOCKS", dict.fromkeys(market.BOARD_LABELS, 1)
        ):
            stocks = market._fetch_universe(None)
        self.assertEqual({row["board"] for row in stocks.values()}, {"sh", "sz", "cy", "bj"})
        self.assertNotIn("600001", stocks)
        self.assertNotIn("689009", stocks)
        self.assertNotIn("810011", stocks)
        self.assertTrue(stocks["000001"]["stale"])
        self.assertIsNone(stocks["000001"]["price"])
        self.assertEqual(stocks["920001"]["volume"], 10000)

    def test_universe_refuses_duplicate_or_truncated_snapshots(self):
        repeated = provider_row("600519", 1)
        with patch.object(market, "_universe_page", return_value=(2, [repeated, repeated])):
            with self.assertRaises(market.MarketError):
                market._fetch_universe(None)
        malformed = {"data": {"total": 101, "diff": [repeated]}}
        with patch.object(market, "_url", return_value=json.dumps(malformed).encode()):
            with self.assertRaises(market.MarketError):
                market._universe_page(1)

    def test_failed_refresh_uses_entire_prior_snapshot_with_stale_flags(self):
        raw = provider_row("600519", 1)
        row = market._stock_row(raw, SUNDAY.isoformat())
        old = market.clock.monotonic() - 70
        with (
            patch.object(market, "_universe_snapshot", (old, {"600519": row})),
            patch.object(market, "_universe_failed_at", None),
            patch.object(market, "_fetch_universe", side_effect=market.MarketError("offline")),
        ):
            self.assertTrue(market.get_universe()[0]["stale"])
            self.assertTrue(market.stock("600519")["stale"])
        self.assertFalse(row["stale"])

    def test_short_ipo_history_is_valid_and_benchmark_is_explicit(self):
        rows = [market._bar("2026-11-27", 9, 11, 8, 10, 1000, 10000, "东方财富")]
        with patch.object(market, "_cache", {}), patch.object(market, "_eastmoney_history", return_value=rows) as source:
            self.assertEqual(market.history("920001"), rows)
            self.assertEqual(source.call_args.args[0], "bj920001")
            market.history(market.BENCHMARK)
            self.assertEqual(source.call_args.args[0], "sh000300")

    def test_index_and_bank_codes_have_distinct_quote_keys(self):
        quoted_at = datetime(2026, 11, 27, 15, tzinfo=market.CHINA)
        stock = market._quote("sz000001", "平安银行", 12, 10, 100, 1000, quoted_at, SUNDAY, "fixture", open_=10, high=13, low=9)
        index = market._quote("sh000001", "上证指数", 3600, 3580, 100, 1000, quoted_at, SUNDAY, "fixture", open_=3580, high=3610, low=3550)
        by_ticker = {"sz000001": stock, "sh000001": index}
        with patch.object(market, "_quotes", side_effect=lambda keys: {key: by_ticker[key] for key in keys if key in by_ticker}):
            self.assertEqual(market.quotes(["000001"])["000001"]["price"], 12)
            self.assertEqual(market.index_quotes()["sh"]["price"], 3600)

    def test_intraday_preserves_actual_weekend_session_date_and_amount(self):
        snapshot = {"data": {"code": "920001", "status": 0, "preClose": 8.69, "trends": [
            "2026-11-27 09:31,8.70,8.71,8.72,8.69,3,2613,8.705",
            "2026-11-26 14:59,8,8,8,8,2,1600,8",
            "2026-11-27 09:30,8.69,8.69,8.69,8.69,1,869,8.69",
            "2026-11-30 09:30,8.69,8.69,8.69,8.69,1,869,8.69",
        ]}}
        with (
            patch.object(market, "_cache", {}), patch.object(market, "now_china", return_value=SUNDAY),
            patch.object(market, "_url", return_value=json.dumps(snapshot).encode()),
        ):
            data = market.intraday("920001")
        self.assertEqual(data["sessionDate"], "2026-11-27")
        self.assertEqual(data["session"], "closed")
        self.assertEqual(data["asOf"], "2026-11-27T09:31:00+08:00")
        self.assertEqual(len(data["points"]), 2)
        self.assertEqual(data["points"][0]["volume"], 100)
        self.assertEqual(data["points"][0]["amount"], 869)
        self.assertEqual(data["points"][1]["price"], 8.71)
        self.assertFalse(data["stale"])

    def test_only_quote_does_not_invent_intraday_points(self):
        quote = {"quoteTime": "2026-11-27T15:00:00+08:00", "prevClose": 8, "source": "腾讯财经"}
        with (
            patch.object(market, "_cache", {}), patch.object(market, "_minute_series", return_value=None),
            patch.object(market, "_quotes", return_value={"bj920001": quote}),
        ):
            data = market.intraday("920001")
        self.assertEqual(data["points"], [])
        self.assertTrue(data["stale"])
        self.assertIn("仅有最新报价", data["reason"])

    def test_etf_membership_uses_separate_verified_listing_and_preserves_precision(self):
        sh = provider_row("510300", 1, price=4.162)
        sz = provider_row("158000", 0, price=1.037)
        delisted = provider_row("159900", 0, status=7)
        rows = [sh, sz, delisted]
        with patch.object(market, "_etf_page", return_value=(len(rows), rows)), patch.object(
            market, "MIN_EXCHANGE_ETFS", {"SSE": 1, "SZSE": 1}
        ):
            funds = market._fetch_etfs(None)
        self.assertEqual(set(funds), {"510300", "158000"})
        self.assertEqual(funds["510300"]["price"], 4.162)
        self.assertEqual(funds["510300"]["assetType"], "etf")
        self.assertEqual(funds["158000"]["exchange"], "SZSE")
        timestamp = market.clock.monotonic()
        with (
            patch.object(market, "_etf_snapshot", (timestamp, funds)),
            patch.object(market, "_get_universe_map", side_effect=AssertionError("do not read stocks for this lookup")),
        ):
            self.assertEqual(market.stock("510300")["priceDecimals"], 3)
            self.assertIsNone(market.stock("159999"))
            self.assertIsNone(market.stock("519001"))
            self.assertIsNone(market.stock("160119"))

    def test_etf_failed_refresh_does_not_mark_stock_catalog_stale(self):
        equity = market._stock_row(provider_row("600519", 1), SUNDAY.isoformat())
        etf = market._etf_row(provider_row("510300", 1), SUNDAY.isoformat())
        present = market.clock.monotonic()
        with (
            patch.object(market, "now_china", return_value=SUNDAY),
            patch.object(market, "_universe_snapshot", (present, {"600519": equity})),
            patch.object(market, "_etf_snapshot", (present - 70, {"510300": etf})),
            patch.object(market, "_etf_failed_at", None),
            patch.object(market, "_fetch_etfs", side_effect=market.MarketError("offline")),
        ):
            self.assertTrue(market.list_etfs()[0]["stale"])
            self.assertFalse(market.list_stocks()[0]["stale"])
        self.assertFalse(etf["stale"])

    def test_etf_quote_uses_shanghai_and_shenzhen_prefixes(self):
        def provider(tickers):
            self.assertEqual(tickers, ("sh510300", "sz159919"))
            return {ticker: market._quote(
                ticker, "ETF", 4.162, 4.01, 100, 416.2, SUNDAY, SUNDAY, "fixture", open_=4.023, high=4.169, low=4.01,
            ) for ticker in tickers}

        with patch.object(market, "_quotes", side_effect=provider):
            values = market.quotes(("510300", "159919"))
        for quote in values.values():
            self.assertEqual(quote["price"], 4.162)
            self.assertEqual(quote["open"], 4.023)
            self.assertEqual(quote["assetType"], "etf")
            self.assertEqual(quote["priceDecimals"], 3)

    def test_complete_stock_and_etf_snapshots_survive_restart_and_go_stale_on_failure(self):
        stock = market._stock_row(provider_row("600519", 1), SUNDAY.isoformat())
        etf = market._etf_row(provider_row("510300", 1, price=4.162), SUNDAY.isoformat())
        saved_at = SUNDAY.timestamp()
        with (
            TemporaryDirectory() as data,
            patch.object(market, "_listing_cache_directory", None),
            patch.object(market, "_universe_snapshot", None), patch.object(market, "_etf_snapshot", None),
            patch.object(market, "_universe_failed_at", None), patch.object(market, "_etf_failed_at", None),
            patch.object(market, "MIN_BOARD_STOCKS", {"sh": 1}),
            patch.object(market, "MIN_EXCHANGE_ETFS", {"SSE": 1}),
            patch.object(market, "now_china", return_value=SUNDAY),
        ):
            with (
                patch.object(market.clock, "time", return_value=saved_at),
                patch.object(market.clock, "monotonic", return_value=1000),
                patch.object(market, "_fetch_universe", return_value={"600519": stock}),
                patch.object(market, "_fetch_etfs", return_value={"510300": etf}),
            ):
                market.configure_listing_cache(data)
                self.assertFalse(market.list_stocks()[0]["stale"])
                self.assertFalse(market.list_etfs()[0]["stale"])
                self.assertEqual({path.name for path in Path(data).iterdir()}, {
                    "market-stocks-v1.json", "market-etfs-v1.json",
                })

            with (
                patch.object(market, "_listing_cache_directory", None),
                patch.object(market, "_universe_snapshot", None), patch.object(market, "_etf_snapshot", None),
                patch.object(market.clock, "time", return_value=saved_at + 90),
                patch.object(market.clock, "monotonic", return_value=1090),
                patch.object(market, "_fetch_universe", side_effect=market.MarketError("offline")),
                patch.object(market, "_fetch_etfs", side_effect=market.MarketError("offline")),
            ):
                market.configure_listing_cache(data)
                self.assertEqual(market.list_stocks(), [dict(stock, stale=True)])
                self.assertEqual(market.list_etfs(), [dict(etf, stale=True)])

            with patch.object(market.clock, "time", return_value=saved_at + market.STALE_TTL):
                self.assertIsNone(market._load_listing_cache("stocks"))
                self.assertIsNone(market._load_listing_cache("etfs"))


if __name__ == "__main__":
    unittest.main()
