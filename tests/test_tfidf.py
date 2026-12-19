from feature_fixture import SampleCase
from src.features.tfidf import build, read_json


class TestTfidf(SampleCase):
    def test_vocabulary(self):
        stats = build(self.folder, self.tf, 20)
        terms = read_json(self.tf / "terms.json")
        self.assertEqual(stats["zero_tfidf_rows"], 1)
        self.assertTrue({"c", "r", "c r"} <= set(terms))
        self.assertFalse({"uncommon", "distractor", "title"} & set(terms))
        with self.assertRaises(FileExistsError):
            build(self.folder, self.tf, 20)

    def test_duplicate(self):
        self.clean.write_text(self.clean.read_text().replace('"id": 2,', '"id": 1,'))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            build(self.folder, self.tf, 20)

    def test_reject_extra_column(self):
        self.clean.write_text(self.clean.read_text().replace('{"id"', '{"tag": "sql", "id"'))
        with self.assertRaisesRegex(ValueError, "Unexpected row"):
            build(self.folder, self.tf, 20)
