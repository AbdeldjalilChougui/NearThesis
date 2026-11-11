import json
import shutil
import subprocess
import unittest
from pathlib import Path

from nearthesis.scenario import project, resolve, sensitivity

ROOT = Path(__file__).resolve().parent.parent
BASE = {"years": 3, "supply_near": 1_000_000.0, "inflation_rate": 0.025, "gas_fees_usd": 10_000.0,
        "gas_fee_growth": 0.0, "burn_share": 1.0, "intents_volume_usd": 10_000_000.0,
        "intents_volume_growth": 1.0, "buyback_rate": 0.001, "price_usd": 2.0, "price_growth": 0.0}


class ScenarioTests(unittest.TestCase):
    def test_year_one_by_hand(self):
        y1 = project(BASE)["years"][0]
        self.assertAlmostEqual(y1["issuance_near"], 25_000)            # 1M * 2.5%
        self.assertAlmostEqual(y1["burn_near"], 5_000)                 # $10k * 100% / $2
        self.assertAlmostEqual(y1["buyback_near"], 10_000)             # $10M * 2 (growth) * 0.1% / $2
        self.assertAlmostEqual(y1["coverage"], 15_000 / 25_000)
        self.assertAlmostEqual(y1["float_dilution"], 10_000 / 1_000_000)

    def test_supply_rolls_forward_by_burn_only(self):
        r = project(BASE)
        self.assertAlmostEqual(r["years"][1]["supply_start"], 1_000_000 + 25_000 - 5_000)

    def test_breakeven_year_and_needed_volume(self):
        r = project(BASE)
        # year 2 buyback = 40M*0.001/2 = 20k, burn 5k, issuance 25.5k -> 98%; year 3 coverage > 1
        self.assertEqual(r["breakeven_year"], 3)
        needed = (25_000 * 2.0 - 10_000 * 1.0) / 0.001
        self.assertAlmostEqual(r["year1_intents_volume_for_breakeven_usd"], needed)

    def test_higher_price_lowers_coverage(self):
        low = project(dict(BASE, price_usd=1.0))["final_coverage"]
        high = project(dict(BASE, price_usd=4.0))["final_coverage"]
        self.assertGreater(low, high)

    def test_resolve_overrides(self):
        a = resolve(BASE, {"_label": "x", "price_usd": {"x_baseline": 3}, "years": "baseline", "gas_fee_growth": 0.2})
        self.assertEqual(a["price_usd"], 6.0)
        self.assertEqual(a["years"], 3)
        self.assertEqual(a["gas_fee_growth"], 0.2)
        with self.assertRaises(ValueError):
            resolve(BASE, {"not_a_key": 1})

    def test_sensitivity_grid_shape(self):
        s = sensitivity(BASE, [0.0, 1.0], [1.0, 2.0, 4.0], years=3)
        self.assertEqual(len(s["coverage"]), 2)
        self.assertEqual(len(s["coverage"][0]), 3)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_js_model_matches_python(self):
        """site/model.js powers the dashboard sliders; it must give the same answers."""
        for case in (BASE, dict(BASE, intents_volume_growth=-0.5, price_growth=0.3, years=7)):
            js = subprocess.run(["node", "-e",
                                 f"const m=require({json.dumps(str(ROOT / 'site' / 'model.js'))});"
                                 f"console.log(JSON.stringify(m.project({json.dumps(case)})))"],
                                capture_output=True, text=True, check=True)
            j, p = json.loads(js.stdout), project(case)
            self.assertEqual(j["breakeven_year"], p["breakeven_year"])
            self.assertAlmostEqual(j["final_coverage"], p["final_coverage"], places=9)
            self.assertAlmostEqual(j["cumulative_net_dilution"], p["cumulative_net_dilution"], places=9)
            for a, b in zip(j["years"], p["years"]):
                self.assertAlmostEqual(a["coverage"], b["coverage"], places=9)


if __name__ == "__main__":
    unittest.main()
