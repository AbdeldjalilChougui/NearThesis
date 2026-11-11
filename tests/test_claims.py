import unittest

from nearthesis.claims import check, evaluate_claims


class ClaimTests(unittest.TestCase):
    M = {"a": 10.0, "b": 2.0, "c": -0.6}

    def test_check_value_and_ref_with_multiplier(self):
        self.assertTrue(check({"metric": "a", "op": ">", "value": 5}, self.M)["holds"])
        self.assertTrue(check({"metric": "a", "op": ">", "ref": "b", "times": 4}, self.M)["holds"])
        self.assertFalse(check({"metric": "a", "op": ">", "ref": "b", "times": 5}, self.M)["holds"])
        self.assertIsNone(check({"metric": "missing", "op": ">", "value": 1}, self.M)["holds"])

    def _verdict(self, support, kill):
        return evaluate_claims({"claims": [{"id": "X", "support": support, "kill": kill}]}, self.M)[0]["verdict"]

    def test_verdicts(self):
        yes = {"metric": "a", "op": ">", "value": 1}
        no = {"metric": "a", "op": "<", "value": 1}
        killed = {"metric": "c", "op": "<", "value": -0.5}
        safe = {"metric": "c", "op": "<", "value": -0.9}
        self.assertEqual(self._verdict([yes, yes], [safe]), "SUPPORTED")
        self.assertEqual(self._verdict([yes, no], [safe]), "MIXED")
        self.assertEqual(self._verdict([no], [safe]), "NOT SUPPORTED")
        self.assertEqual(self._verdict([yes], [killed]), "FALSIFIED")  # kill beats support
        self.assertEqual(self._verdict([{"metric": "zzz", "op": ">", "value": 0}], []), "NO DATA")


if __name__ == "__main__":
    unittest.main()
