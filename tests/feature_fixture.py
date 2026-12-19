import json
import tempfile
import unittest
from pathlib import Path


class SampleCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.tf = self.folder / "tfidf"
        self.ready = self.folder / "ready"
        self.clean = self.folder / "clean.jsonl"
        with self.clean.open("w", encoding="utf-8") as out:
            for i in range(100):
                text = f"topic{i%10} keyword{i%9} phrase{i%7} end{i%4}"
                if i < 10:
                    text += " c r"
                if i == 43:
                    text = "uncommon rare isolated"
                row = dict(id=i+1, year=2012+i%5, title="distractor title", text=text)
                out.write(json.dumps(row) + "\n")
        info = dict(sampled=100, quota_per_year=20, seed=65,
                    sampled_by_year={str(y): 20 for y in range(2012, 2017)})
        (self.folder / "summary.json").write_text(json.dumps(info), encoding="utf-8")
