import unittest

from position_sizing import estimate_kelly


class KellyTests(unittest.TestCase):
    def estimate(self, returns, **options):
        return estimate_kelly(returns, sample_kind="同股历史回放", as_of="2026-11-27", **options)

    def test_generalized_kelly_reports_capital_fraction_in_percentage_points(self):
        result = self.estimate([10] * 12 + [-5] * 8 + [0, 1e-12])
        self.assertEqual(result["status"], "ready")
        self.assertEqual((result["wins"], result["losses"], result["flat"]), (12, 8, 2))
        self.assertEqual((result["winRate"], result["avgWinPct"], result["avgLossPct"]), (60, 10, 5))
        self.assertEqual(result["payoffRatio"], 2)
        self.assertEqual(result["rawKellyPct"], 800)
        self.assertEqual(result["allocationPct"], 5)
        self.assertEqual(result["sampleCount"], 22)
        self.assertEqual(result["asOf"], "2026-11-27")
        self.assertEqual(result["sampleKind"], "同股历史回放")

    def test_quarter_kelly_applies_before_cap(self):
        result = self.estimate([100] * 560 + [-100] * 440)
        self.assertEqual(result["rawKellyPct"], 12)
        self.assertEqual(result["allocationPct"], 3)
        self.assertEqual(result["fraction"], 0.25)

    def test_negative_edge_and_no_historical_winners_have_zero_allocation(self):
        for returns in ([2] * 8 + [-2] * 12, [-3] * 21):
            with self.subTest(returns=returns):
                result = self.estimate(returns)
                self.assertEqual(result["status"], "no_edge")
                self.assertEqual(result["allocationPct"], 0)

    def test_small_or_one_sided_samples_have_no_sizing_estimate(self):
        for returns in ([3] * 9 + [-1] * 9 + [0] * 50, [3] * 30, [], None):
            with self.subTest(returns=returns):
                result = self.estimate(returns)
                self.assertEqual(result["status"], "insufficient")
                self.assertIsNone(result["allocationPct"])
                self.assertIsNone(result["rawKellyPct"])

    def test_near_zero_loss_and_invalid_input_are_not_silently_used(self):
        for returns in ([2] * 12 + [-0.001] * 12, [2] * 40 + [float("nan")],
                        [True] * 20, ["2"] * 20, [-101] * 20, {2: 20}):
            with self.subTest(returns=returns):
                result = self.estimate(returns)
                self.assertEqual(result["status"], "insufficient")
                self.assertIsNone(result["allocationPct"])

    def test_fragile_positive_point_estimate_has_zero_allocation(self):
        cases = [([3] * 11 + [-3] * 9, "下调历史胜率"),
                 ([1] * 11 + [50] + [-3] * 8, "最大一笔盈利")]
        for returns, reason in cases:
            with self.subTest(reason=reason):
                result = self.estimate(iter(returns))
                self.assertGreater(result["rawKellyPct"], 0)
                self.assertEqual(result["status"], "no_edge")
                self.assertEqual(result["allocationPct"], 0)
                self.assertIn(reason, result["why"])

    def test_custom_minimum_counts_directional_trades(self):
        result = self.estimate([10] * 12 + [-5] * 8 + [0] * 20, min_trades=21)
        self.assertEqual(result["sampleCount"], 40)
        self.assertEqual(result["minTrades"], 21)
        self.assertEqual(result["status"], "insufficient")


if __name__ == "__main__":
    unittest.main()
