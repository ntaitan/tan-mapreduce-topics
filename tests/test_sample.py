import json
import tempfile
import unittest
from pathlib import Path

from src.preprocessing.sample_years import YEARS, sample


class SamplingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.source = self.path / "input.jsonl"
        with self.source.open("w") as out:
            for i in range(40):
                for year in YEARS:
                    out.write(json.dumps(dict(id=year * 100 + i, year=year,
                                              title="SQL query plan", text="sql query plan")) + "\n")

    def test_reproducible_and_balanced(self):
        a, b, c = [self.path / name for name in "abc"]
        stats = sample(self.source, a, 4)
        sample(self.source, b, 4, 65)
        sample(self.source, c, 4, 66)
        self.assertEqual(stats["sampled"], 20)
        self.assertEqual(stats["sampled_by_year"], {y: 4 for y in YEARS})
        contents = [(p / "clean.jsonl").read_bytes() for p in (a, b, c)]
        self.assertEqual(contents[0], contents[1])
        self.assertNotEqual(contents[0], contents[2])
        self.assertEqual(len({json.loads(line)["id"] for line in contents[0].splitlines()}), 20)

    def test_quota_and_shortage(self):
        target = self.path / "sample"
        for quota in [0, -1, 41]:
            with self.assertRaises(ValueError):
                sample(self.source, target, quota)
            self.assertFalse(target.exists())

    def test_duplicate_ids(self):
        with self.source.open("a") as out:
            for year in YEARS:
                out.write(json.dumps(dict(id=year * 100, year=year, text="a b c")) + "\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            sample(self.source, self.path / "sample", 41)
