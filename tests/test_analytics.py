import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from analytics import (
    gross_rental_yield,
    investment_band,
    investment_score,
    net_rental_yield,
    robust_z_scores,
)


class AnalyticsTests(unittest.TestCase):
    def test_yield_calculations(self):
        self.assertAlmostEqual(gross_rental_yield(25000, 6000000), 5.0)
        self.assertLess(net_rental_yield(25000, 4000, 6000000), 5.0)

    def test_robust_z_flags_extreme_value(self):
        values = pd.Series([100, 102, 99, 101, 100, 103, 98, 220], dtype=float)
        self.assertGreater(robust_z_scores(values).iloc[-1], 2.5)

    def test_strong_listing_scores_above_weak_listing(self):
        strong = {
            "net_rental_yield_pct": 5.4,
            "locality_value_ratio": 0.82,
            "metro_distance_km": 0.6,
            "property_age_years": 3,
        }
        weak = {
            "net_rental_yield_pct": 1.8,
            "locality_value_ratio": 1.28,
            "metro_distance_km": 4.5,
            "property_age_years": 22,
        }
        self.assertGreater(investment_score(strong), investment_score(weak))
        self.assertEqual(investment_band(investment_score(strong)), "Strong candidate")


if __name__ == "__main__":
    unittest.main()
