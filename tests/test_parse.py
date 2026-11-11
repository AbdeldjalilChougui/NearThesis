import unittest

from nearthesis import parse


class ParseTests(unittest.TestCase):
    def test_yocto_to_near_handles_huge_ints_and_decimal_strings(self):
        self.assertAlmostEqual(parse.yocto_to_near("1311369600472935731185751305144239"), 1311369600.4729357, places=3)
        self.assertAlmostEqual(parse.yocto_to_near("1181011686529773781800000000.00000000"), 1181.0116865, places=5)
        self.assertEqual(parse.yocto_to_near(None), 0.0)

    def test_ratio_reads_protocol_rationals(self):
        self.assertEqual(parse.ratio([1, 40]), 0.025)
        self.assertEqual(parse.ratio([3, 10]), 0.3)
        self.assertEqual(parse.ratio([0, 1]), 0.0)

    def test_ts_to_date_accepts_seconds_and_milliseconds(self):
        self.assertEqual(parse.ts_to_date(1794182400), "2026-11-09")
        self.assertEqual(parse.ts_to_date(1794182400000), "2026-11-09")

    def test_nearblocks_daily_parses_units_and_drops_unknown_price(self):
        payload = {"charts": [
            {"date": "2020-07-21T00:00:00.000Z", "near_price": "0.00000000", "total_supply": "1" + "0" * 33,
             "circulating_supply": "1" + "0" * 33, "gas_fee": "2" + "0" * 24 + ".000", "txns": "13",
             "txn_fee_usd": "0", "new_accounts": "9", "active_accounts": "3", "active_contracts": "0"},
            {"date": "2026-11-10T00:00:00.000Z", "near_price": "3.62", "total_supply": "1311369614477126588041365505144239",
             "circulating_supply": "1249836992159308065117756741322730", "gas_fee": "1181011686529773781800000000.00000000",
             "txns": "970505", "txn_fee_usd": "3645.76", "new_accounts": "8343", "active_accounts": "177510",
             "active_contracts": "130339"}]}
        d = parse.nearblocks_daily(payload)
        self.assertEqual(d["txns"]["2026-11-10"], 970505)
        self.assertAlmostEqual(d["gas_fee_near"]["2020-07-21"], 2.0)
        self.assertAlmostEqual(d["total_supply_near"]["2020-07-21"], 1e9)
        self.assertNotIn("2020-07-21", d["price_usd"])  # zero price before listing = unknown
        self.assertEqual(d["price_usd"]["2026-11-10"], 3.62)

    def test_llama_chart(self):
        self.assertEqual(parse.llama_chart([[1794182400, 5], [1794096000, None]]), {"2026-11-09": 5.0})


if __name__ == "__main__":
    unittest.main()
