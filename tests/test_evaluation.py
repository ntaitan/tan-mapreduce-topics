"""Small examples independent of the real dataset or Hadoop."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

from src.evaluation.charts import curves
from src.evaluation.evaluate import load_tags, match, profiles, proxy, score


class EvaluationTests(unittest.TestCase):
    def test_duplicate_tags_and_id_order(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "Tags.csv"
            path.write_text("Id,Tag\n2,Java\n2,java\n4,python\n1,sql\n")
            self.assertEqual(load_tags(path, [2, 3, 1]), [{"java"}, set(), {"sql"}])

    def test_proxy(self):
        ix, truth = proxy([{"java", "spring"}, {"java", "android"}, {"sql"}, set()])
        self.assertEqual(ix.tolist(), [0, 2])
        self.assertEqual(truth, ["java", "sql"])

    def test_permutation(self):
        a, b = np.array([0, 0, 1, 1]), np.array([1, 1, 0, 0])
        matrix, order = match(a, b, 2)
        self.assertEqual(order, [1, 0])
        self.assertEqual(sum(matrix[i, j] for i, j in enumerate(order)), 4)

    def test_metrics(self):
        x = np.array([[0.], [0.05], [9.9], [10.]])
        labels = np.array([0, 0, 1, 1])
        res, _ = score(x, labels, [{"java"}]*2 + [{"sql"}]*2)
        self.assertAlmostEqual(res["ari_tags"], 1)
        self.assertAlmostEqual(res["ami_tags"], 1)
        self.assertGreater(res["silhouette"], .95)
        missing, _ = score(x, labels, [set()]*4)
        self.assertIsNone(missing["ari_tags"])
        self.assertEqual(missing["proxy_n"], 0)

    def test_final_sse_after_last_update(self):
        rows = [dict(name="a", iteration="1", sse_before_update="100", max_shift=".2")]
        self.assertEqual(curves(rows, dict(name="a", iterations="1", final_sse="90")), ([100., 90.], [.2]))

    def test_representative_and_words(self):
        docs = [dict(id=i, title="demo") for i in [30, 20, 10]]
        data = csr_matrix([[.5, .1], [.9, .1], [.1, .9]])
        groups, examples = profiles("trial", 2, docs, data, ["java", "sql"],
                                    [{"java"}, {"java"}, {"sql"}], np.array([0, 0, 1]),
                                    np.array([.4, .1, .2]), np.zeros(3))
        self.assertEqual(examples[0]["id"], 20)
        self.assertEqual(groups[0]["keywords"].split(" | ")[0], "java")
        self.assertEqual(groups[1]["top_tag_pct"], 100)
