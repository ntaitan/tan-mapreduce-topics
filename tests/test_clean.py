import json
import tempfile
import unittest
from pathlib import Path

from src.preprocessing.clean_titles import clean, tokens


class CleaningTest(unittest.TestCase):
    def test_programming_names(self):
        self.assertEqual(tokens("C C++ C# F# .NET ASP.NET Node.js Objective-C R"),
                         "c cpp csharp fsharp dotnet aspnet nodejs objectivec r".split())

    def test_noise(self):
        self.assertEqual(tokens("How to use <b>Python</b> &amp; SQL with https://foo.net"),
                         ["python", "sql"])

    def test_threshold_and_no_extra_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, dest = Path(tmp) / "in.jsonl", Path(tmp) / "out"
            data = [dict(id=i, year=2013, title=t, score=3, Tag="SECRET_TAG")
                    for i, t in enumerate(["SQL query", "C# dictionary key"], 1)]
            raw.write_text("".join(json.dumps(row) + "\n" for row in data))
            self.assertEqual(clean(raw, dest)["below_three_tokens"], 1)
            row = json.loads((dest / "eligible.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(set(row), {"id", "year", "title", "text"})
            self.assertEqual(row["text"], "csharp dictionary key")
