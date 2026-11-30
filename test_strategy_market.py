import unittest
from collections import OrderedDict
from datetime import date, timedelta
from unittest.mock import patch

import market
import strategy


AS_OF = date(2026, 11, 27)


def stock(symbol, board="sh", *, amount=1000, price=25):
    return {
        "symbol": symbol, "name": symbol, "sector": "行业", "board": board,
        "boardLabel": board, "exchange": "SSE", "price": price, "prevClose": 24,
        "changePct": 1.2 if price is not None else None, "volume": 500, "amount": amount,
        "quoteTime": AS_OF.isoformat() + "T15:00:00+08:00", "fetchedAt": None,
        "source": "测试报价", "stale": False,
    }


def daily_bars(count=45):
    days = [AS_OF - timedelta(days=offset) for offset in range(count * 2)]
    days = [day for day in days if day.weekday() < 5][:count]
    result = []
    for offset, day in enumerate(reversed(days)):
        price = 10 + offset * 0.15
        result.append({
            "date": day.isoformat(), "open": price, "high": price + 0.2, "low": price - 0.2,
            "close": price, "adjustedClose": price, "volume": 500, "source": "测试日线",
        })
    return result


class LiveStrategyTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(strategy, "_scored_rows", OrderedDict()))
        self.enterContext(patch.object(strategy, "_settlement_cursor", 0))
        self.enterContext(patch.object(market, "latest_daily_date", return_value=AS_OF))

    def test_snapshot_uses_all_listings_and_never_fetches_daily_history(self):
        stocks = [stock("600000"), stock("300750", "cy"), stock("830799", "bj", price=None)]
        index = {"price": 4100.3, "name": "上证指数", "changePct": 0.4, "quoteTime": stocks[0]["quoteTime"]}
        with patch.object(market, "list_stocks", return_value=stocks), \
                patch.object(market, "index_quotes", return_value={"sh": index}), \
                patch.object(market, "history", side_effect=AssertionError("screener downloaded a history")):
            all_markets = strategy.snapshot()
            growth_market = strategy.snapshot("cy")
        self.assertEqual(all_markets["market"]["poolSize"], 3)
        self.assertEqual(all_markets["market"]["rated"], 0)
        self.assertEqual(all_markets["market"]["price"], 4100.3)
        self.assertEqual(all_markets["unavailable"], ["830799"])
        self.assertEqual(all_markets["boards"]["bj"]["poolSize"], 1)
        self.assertEqual([row["symbol"] for row in growth_market["rows"]], ["300750"])
        self.assertEqual(growth_market["market"]["totalPoolSize"], 3)

    def test_etf_board_loads_only_etfs_and_preserves_the_a_share_default(self):
        equity = stock("600000")
        etf = dict(stock("510300", "etf", price=3.147), assetType="etf")
        with patch.object(market, "list_stocks", return_value=[equity]) as equities, \
                patch.object(market, "list_etfs", return_value=[etf]) as etfs, \
                patch.object(market, "index_quotes", return_value={}) as indices, \
                patch.object(market, "history", side_effect=AssertionError("screener downloaded a history")):
            funds = strategy.snapshot("etf")
            equities.assert_not_called()
            indices.assert_not_called()
            default = strategy.snapshot()
            etfs.assert_called_once_with()
        self.assertEqual([row["symbol"] for row in default["rows"]], ["600000"])
        self.assertEqual([row["symbol"] for row in funds["rows"]], ["510300"])
        self.assertEqual(funds["rows"][0]["priceDecimals"], 3)
        self.assertEqual(funds["rows"][0]["price"], 3.147)
        self.assertEqual(funds["market"]["pool"], "ETF")
        self.assertFalse(funds["market"]["stale"])
        self.assertEqual(funds["market"]["quoteTime"], etf["quoteTime"])

    def test_stock_detail_keeps_live_quote_separate_from_cached_daily_score(self):
        listed = stock("600000")
        bars = daily_bars()
        with patch.object(market, "stock", return_value=listed), \
                patch.object(market, "quotes", return_value={"600000": listed}), \
                patch.object(market, "history", return_value=bars):
            detail = strategy.detail("600000")
        self.assertEqual(detail["quote"]["price"], 25)
        self.assertEqual(detail["stock"]["price"], 25)
        self.assertEqual(detail["stock"]["dailyClose"], bars[-1]["close"])
        self.assertIsNotNone(detail["stock"]["score"])
        with patch.object(market, "list_stocks", return_value=[listed]), \
                patch.object(market, "index_quotes", return_value={}), \
                patch.object(market, "history", side_effect=AssertionError("screener downloaded a history")):
            self.assertEqual(strategy.snapshot()["rows"][0]["score"], detail["stock"]["score"])
            later = AS_OF + timedelta(days=3)
            with patch.object(market, "latest_daily_date", return_value=later):
                listed["quoteTime"] = later.isoformat() + "T15:00:00+08:00"
                refreshed = strategy.snapshot()["rows"][0]
        self.assertEqual(refreshed["status"], "unrated")
        self.assertIsNone(refreshed["score"])

    def test_stock_detail_keeps_quote_for_short_or_missing_daily_history(self):
        listed = stock("920001", "bj")
        for bars in (daily_bars(4), []):
            with self.subTest(bars=len(bars)), patch.object(market, "stock", return_value=listed), \
                    patch.object(market, "quotes", return_value={"920001": listed}), \
                    patch.object(market, "history", return_value=bars):
                detail = strategy.detail("920001")
            self.assertEqual(detail["stock"]["status"], "unrated")
            self.assertEqual(detail["positionSizing"]["status"], "insufficient")
            self.assertEqual(detail["historyStatus"], "insufficient" if bars else "unavailable")
            self.assertEqual(detail["quote"]["price"], 25)
            self.assertEqual(detail["bars"], bars)

    def test_etf_detail_keeps_quote_precision_and_the_21_bar_scoring_threshold(self):
        etf = dict(stock("510300", "etf", price=3.147), assetType="etf")
        for count, ready in [(20, False), (21, True)]:
            with self.subTest(count=count), patch.object(market, "stock", return_value=etf), \
                    patch.object(market, "quotes", return_value={"510300": etf}), \
                    patch.object(market, "history", return_value=daily_bars(count)):
                detail = strategy.detail("510300")
            self.assertEqual(detail["stock"]["priceDecimals"], 3)
            self.assertEqual(detail["quote"]["price"], 3.147)
            self.assertEqual(detail["pricePlan"]["priceDecimals"], 3)
            self.assertEqual(detail["stock"]["score"] is not None, ready)

    def test_scheduled_research_and_review_query_only_their_relevant_cohort(self):
        stocks = [stock(str(600000 + index), amount=index + 1) for index in range(27)]
        bars = daily_bars()
        with patch.object(market, "list_stocks", return_value=stocks), \
                patch.object(market, "history", return_value=bars) as history:
            daily_snapshot = strategy.research_snapshot(["600000"])
            queried = {call.args[0] for call in history.call_args_list}
            self.assertEqual(queried, {"600000", market.BENCHMARK, *(item["symbol"] for item in stocks[-22:])})
            self.assertEqual(daily_snapshot["rows"][0]["price"], bars[-1]["close"])
            history.reset_mock()
            replay = strategy.review(["600000"])
            self.assertEqual({call.args[0] for call in history.call_args_list}, {"600000", market.BENCHMARK})
        self.assertEqual(replay["status"], "ready")
        self.assertEqual(replay["summary"]["poolSize"], 1)
        self.assertEqual(replay["summary"]["pool"], "当前自选股")

    def test_watched_etf_is_researched_replayed_and_settled_by_symbol(self):
        equity = stock("600000")
        etf = dict(stock("510300", "etf", price=3.147), assetType="etf", priceDecimals=3)
        bars = daily_bars()
        with patch.object(market, "list_stocks", return_value=[equity]), \
                patch.object(market, "list_etfs", side_effect=AssertionError("strategy loaded all ETFs")), \
                patch.object(market, "stock", return_value=etf) as by_symbol, \
                patch.object(market, "history", return_value=bars) as history:
            research = strategy.research_snapshot(["510300"])
            self.assertEqual({row["symbol"] for row in research["rows"]}, {"600000", "510300"})
            replay = strategy.review(["510300"])
            self.assertEqual(replay["summary"]["pool"], "当前自选（含 ETF）")
            self.assertEqual({event["symbol"] for event in replay["events"]}, {"510300"})
            self.assertEqual(replay["events"][0]["priceDecimals"], 3)
            self.assertEqual(by_symbol.call_count, 2)
            history.reset_mock()
            settled = strategy.settle_observations([{"symbol": "510300", "signalDate": bars[0]["date"]}])
            self.assertEqual(settled[0]["status"], "completed")
            self.assertEqual({call.args[0] for call in history.call_args_list}, {"510300", market.BENCHMARK})
            self.assertEqual(by_symbol.call_count, 2)

    def test_settlement_uses_the_market_calendar_and_bounds_daily_downloads(self):
        bars = daily_bars()
        records = [{"symbol": str(600000 + index), "signalDate": bars[0]["date"]} for index in range(30)]
        # This record cannot be due until another completed market session exists.
        records.append({"symbol": "600099", "signalDate": bars[-1]["date"]})
        with patch.object(market, "history", return_value=bars) as history:
            settled = strategy.settle_observations(records)
            self.assertEqual(history.call_count, strategy.SETTLEMENT_BATCH + 1)
            self.assertEqual(sum(item["status"] == "completed" for item in settled), strategy.SETTLEMENT_BATCH)
            settled = strategy.settle_observations(settled)
        self.assertEqual(sum(item["status"] == "completed" for item in settled), 30)
        self.assertEqual(settled[0]["entryDate"], bars[1]["date"])
        self.assertEqual(settled[0]["exitDate"], bars[6]["date"])
        self.assertEqual(settled[-1]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
