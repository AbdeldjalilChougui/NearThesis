import math
import unittest

from nearthesis import stats


def daily(start, values):
    return {stats.shift(start, i): v for i, v in enumerate(values)}


class StatsTests(unittest.TestCase):
    def test_window_and_yoy(self):
        s = daily("2025-01-01", [1.0] * 365 + [2.0] * 30)
        end = stats.shift("2025-01-01", 394)
        y = stats.yoy(s, end, 30)
        self.assertEqual(y["now"], 2.0)
        self.assertEqual(y["year_ago"], 1.0)
        self.assertAlmostEqual(y["change"], 1.0)

    def test_log_growth_recovers_known_rate(self):
        r = 0.5  # +50%/yr
        s = daily("2025-01-01", [100 * (1 + r) ** (i / 365) for i in range(400)])
        g = stats.log_growth(s, stats.shift("2025-01-01", 399), 365)
        self.assertAlmostEqual(g, r, places=6)

    def test_moving_average(self):
        s = daily("2026-01-01", [1, 2, 3, 4])
        self.assertEqual(stats.moving_average(s, 2), {"2026-01-02": 1.5, "2026-01-03": 2.5, "2026-01-04": 3.5})

    def test_pearson_edges(self):
        self.assertAlmostEqual(stats.pearson([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertAlmostEqual(stats.pearson([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(stats.pearson([1, 1, 1], [1, 2, 3]))

    def test_lagged_correlation_finds_true_lead(self):
        import random
        rnd = random.Random(7)
        lead_vals = [rnd.gauss(0, 1) for _ in range(120)]
        keys = [stats.shift("2025-01-06", 7 * i) for i in range(120)]
        lead = dict(zip(keys, lead_vals))
        follow = {keys[i]: (lead_vals[i - 3] if i >= 3 else 0.0) for i in range(120)}  # follows by 3 weeks
        rows = stats.lagged_correlations(lead, follow, 6)
        best = max(rows, key=lambda r: r["r"])
        self.assertEqual(best["lag"], 3)
        self.assertGreater(best["r"], 0.99)

    def test_weekly_drops_partial_weeks(self):
        s = daily("2026-11-02", [1.0] * 10)  # Monday + 10 days -> 1 full week, 1 partial
        self.assertEqual(stats.weekly(s), {"2026-11-02": 7.0})

    def test_nakamoto_and_top_share(self):
        stakes = [40, 20, 10, 10, 10, 10]
        self.assertEqual(stats.nakamoto(stakes, 1 / 3), 1)  # 40 > 33.3
        self.assertEqual(stats.nakamoto(stakes, 2 / 3), 3)  # 40+20+10 = 70 > 66.7
        self.assertAlmostEqual(stats.top_share(stakes, 2), 0.6)

    def test_pct_change_guards_zero(self):
        self.assertIsNone(stats.pct_change(5, 0))
        self.assertAlmostEqual(stats.pct_change(5, 4), 0.25)
        self.assertTrue(math.isclose(stats.pct_change(1, 4), -0.75))


if __name__ == "__main__":
    unittest.main()
