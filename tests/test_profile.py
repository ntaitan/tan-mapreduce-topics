import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.preprocessing.profile_questions import COLUMNS, profile


class ProfileTest(unittest.TestCase):
    def test_multiline_csv_and_filter_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "Questions.csv"
            dest = Path(tmp) / "profile"
            with raw.open("w", encoding="latin1", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(COLUMNS)

                def add(key, year=2012, closed="NA", score=1, title='Café, "Python"\nerror'):
                    writer.writerow([key, 80, f"{year}-10-15T01:20:00Z", closed, score, title,
                                     "<p>SECRET_BODY</p>\n<p>Another line</p>"])
                add(1)
                add(1)
                add(2, 2011)
                add(3, closed="2016-01-01")
                add(4, score=0)
                add(5, title=" ")
                add("bad")
                add(6, 2016)
            stats = profile(raw, dest)
            self.assertEqual((stats["records"], stats["candidates"]), (8, 2))
            self.assertEqual(len(stats["excluded"]), 6)
            lines = (dest / "candidates.jsonl").read_text(encoding="utf-8").split("\n")
            self.assertEqual(len(lines), 3)
            self.assertIn("Café", json.loads(lines[0])["title"])
            self.assertNotIn("SECRET_BODY", "".join(lines))
            with self.assertRaises(FileExistsError):
                profile(raw, dest)

    def test_wrong_source_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, dest = Path(tmp) / "bad.csv", Path(tmp) / "profile"
            raw.write_text("Id,Tag\n1,sql\n")
            with self.assertRaises(ValueError):
                profile(raw, dest)
            self.assertFalse(dest.exists())
