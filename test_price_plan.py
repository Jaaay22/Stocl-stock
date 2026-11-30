import unittest
from datetime import date, timedelta

from price_plan import build_price_plan


def candles(closes, *, adjusted=True):
    start = date(2026, 1, 1)
    rows = []
    for index, close in enumerate(closes):
        row = {
            "date": (start + timedelta(days=index)).isoformat(),
            "open": close, "high": close + 1, "low": close - 1, "close": close,
        }
        if adjusted:
            row["adjustedClose"] = close
        rows.append(row)
    return rows


def swing_candles(latest=114, *, adjusted=True):
    closes = [*range(108, 89, -1), *range(91, 121), 118, 115, 114, 112, latest]
    return candles(closes, adjusted=adjusted)


class PricePlanTests(unittest.TestCase):
    def test_pullback_levels_and_risk_reward_use_hypothetical_entry(self):
        bars = swing_candles()
        plan = build_price_plan(bars)
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["asOf"], bars[-1]["date"])
        self.assertEqual(plan["swing"]["lowDate"], bars[18]["date"])
        self.assertEqual(plan["swing"]["highDate"], bars[48]["date"])
        self.assertEqual(plan["swing"]["basis"], "adjusted_to_latest")
        self.assertEqual({entry["ratio"]: entry["price"] for entry in plan["levels"]}, {
            0.382: 108.78, 0.5: 105.0, 0.618: 101.22, 1.272: 129.7,
        })
        expected = {"entry": 108.78, "target": 121, "stop": 101.22}
        self.assertEqual({line["kind"]: line["price"] for line in plan["lines"]}, expected)
        self.assertEqual(plan["riskReward"], round((121 - 108.78) / (108.78 - 101.22), 2))
        self.assertEqual(build_price_plan(reversed(bars)), plan)

    def test_etf_price_levels_respect_three_decimals_and_the_four_tick_floor(self):
        bars = swing_candles()
        for bar in bars:
            for key in ("open", "high", "low", "close", "adjustedClose"):
                bar[key] /= 1000
        self.assertEqual(build_price_plan(bars)["lines"], [])
        plan = build_price_plan(bars, price_decimals=3)
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["priceDecimals"], 3)
        self.assertEqual({line["kind"]: line["price"] for line in plan["lines"]}, {
            "entry": 0.109, "target": 0.121, "stop": 0.101,
        })
        self.assertAlmostEqual(plan["riskReward"], 1.50)

        narrow = candles([0.068] * 10 + [0.067, 0.066, 0.067, 0.068, 0.069] + [0.068] * 10)
        for bar in narrow:
            bar.update(high=bar["close"], low=bar["close"])
        self.assertIsNone(build_price_plan(narrow, price_decimals=3)["swing"])
        narrow[14].update(high=0.070, low=0.070, open=0.070, close=0.070, adjustedClose=0.070)
        exact_floor = build_price_plan(narrow, price_decimals=3)
        self.assertEqual(exact_floor["swing"]["high"], 0.070)
        self.assertEqual(exact_floor["swing"]["low"], 0.066)

    def test_deeper_support_and_price_on_its_line(self):
        plan = build_price_plan(swing_candles(101.22))
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["lines"][0]["price"], plan["currentPrice"])
        self.assertEqual(plan["lines"][2]["price"], plan["swing"]["low"])
        self.assertIn("已触及", plan["reason"])

    def test_extension_is_hypothetical_and_unavailable_at_or_beyond_target(self):
        plan = build_price_plan(swing_candles(124))
        self.assertEqual(plan["status"], "watch")
        self.assertGreater(plan["lines"][1]["price"], plan["currentPrice"])
        self.assertIn("假设", plan["lines"][1]["label"])
        for current in (129.7, 137):
            with self.subTest(current=current):
                exhausted = build_price_plan(swing_candles(current))
                self.assertEqual(exhausted["status"], "invalid")
                self.assertEqual(exhausted["lines"], [])

    def test_broken_support_and_exact_prior_high_emit_no_lines(self):
        broken = build_price_plan(swing_candles(98))
        self.assertEqual(broken["status"], "invalid")
        self.assertEqual(broken["lines"], [])
        self.assertEqual(len(broken["levels"]), 4)
        prior_high = build_price_plan(swing_candles(121))
        self.assertEqual(prior_high["status"], "watch")
        self.assertEqual(prior_high["lines"], [])

    def test_recovery_does_not_revive_a_broken_swing(self):
        bars = swing_candles()
        bars[-2].update(open=97, high=98, low=96, close=97, adjustedClose=97)
        plan = build_price_plan(bars)
        self.assertEqual(plan["status"], "invalid")
        self.assertEqual(plan["lines"], [])
        self.assertIn("曾收盘跌破", plan["reason"])

    def test_adjusted_basis_handles_split_and_raw_missing_basis_pauses(self):
        bars = swing_candles()
        for bar in bars[49:]:
            for key in ("open", "high", "low", "close"):
                bar[key] /= 2
        adjusted = build_price_plan(bars)
        self.assertEqual(adjusted["status"], "ready")
        self.assertEqual(adjusted["currentPrice"], 57)
        self.assertEqual(adjusted["swing"]["high"], 60.5)
        self.assertEqual(adjusted["swing"]["low"], 44.5)
        bars[0].pop("adjustedClose")
        unadjusted = build_price_plan(bars)
        self.assertEqual(unadjusted["status"], "unavailable")
        self.assertIn("跳空", unadjusted["reason"])

    def test_raw_basis_is_disclosed_when_no_adjusted_prices(self):
        raw = build_price_plan(swing_candles(adjusted=False))
        self.assertEqual(raw["status"], "ready")
        self.assertEqual(raw["swing"]["basis"], "raw")
        self.assertIn("原始价格", raw["method"])

    def test_missing_invalid_flat_and_unconfirmed_bars(self):
        self.assertEqual(build_price_plan([])["status"], "unavailable")
        self.assertEqual(build_price_plan(candles([100] * 19))["status"], "unavailable")
        self.assertEqual(build_price_plan(candles([100] * 25))["status"], "watch")
        self.assertEqual(build_price_plan(candles(range(100, 125)))["status"], "watch")
        bars = swing_candles()
        self.assertEqual(build_price_plan([*bars, bars[-1]])["status"], "unavailable")
        bars[-1]["high"] = float("nan")
        self.assertEqual(build_price_plan(bars)["lines"], [])


if __name__ == "__main__":
    unittest.main()
