import unittest
from public_demo import run_demo

class PublicDemoTests(unittest.TestCase):
    def test_repeatable(self):
        self.assertEqual(run_demo(), run_demo())

    def test_frontier_uses_synthetic_inputs(self):
        r = run_demo()
        self.assertIn("SYNTHETIC", r["kind"])
        self.assertEqual(r["worlds"], 192)
        self.assertEqual(r["chosen"], "L7 HARD")
        self.assertEqual(r["reference"], "L8 HARD")
        self.assertTrue(any("conditional" in f for f in r["flags"]))
        self.assertTrue(all(x["lap"] is None or x["lap"] > r["lap"] for x in r["rows"]))
