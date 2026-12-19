"""Isolation tests for experiment metadata and evidence. Never contact Hadoop."""
import unittest
from src.experiments.compare import compare, counters


class TestCompare(unittest.TestCase):
    def setUp(self):
        base = dict(dataset="main20k", sha256="same", source="same", n=10, dimensions=64, seed=65,
                    k=8, tol=.001, max_iter=15, engine="yarn", initial_ids=[1], iterations=15,
                    loop_seconds=3, converged=False)
        self.a = dict(base, name="a", init="random", final_sse=100)
        self.b = dict(base, name="b", init="plus", final_sse=85)

    def test_reduction(self):
        result = compare(self.a, self.b)
        self.assertAlmostEqual(result["sse_reduction_pct_vs_random"], 15)
        self.assertFalse(result["both_converged"])
        self.b["final_sse"] = 105
        self.assertLess(compare(self.a, self.b)["sse_reduction_pct_vs_random"], 0)

    def test_denominator_zero(self):
        self.a["final_sse"] = 0
        self.assertIsNone(compare(self.a, self.b)["sse_reduction_pct_vs_random"])

    def test_incompatible(self):
        for key, value in [("sha256", "different"), ("seed", 66), ("tol", .02), ("initial_ids", [2])]:
            with self.assertRaises(ValueError):
                compare(self.a, dict(self.b, **{key: value}))

    def test_counters(self):
        values = counters("  Map input records=989\n Map output records=16\n"
                          " Reduce input records=16\n Reduce output records=8\n")
        self.assertAlmostEqual(values["record_reduction_pct"], 98.382204, places=5)
        self.assertEqual(values["reduce_output_records"], 8)
        self.assertIsNone(values["launched_map_tasks"])
        self.assertIsNone(counters("")["record_reduction_pct"])
