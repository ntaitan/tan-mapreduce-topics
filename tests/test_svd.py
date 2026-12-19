import json
import numpy as np
from scipy.sparse import load_npz

from feature_fixture import SampleCase
from src.features.tfidf import build, records
from src.features.svd import reduce_sample


class TestProjection(SampleCase):
    def test_alignment(self):
        build(self.folder, self.tf, 20)
        result = reduce_sample(self.folder, self.ready, 20, 8)
        self.assertEqual(result["zero_tfidf"], 1)
        self.assertEqual(result["retained"], 99)
        docs = records(self.ready / "clean.jsonl")
        raw = (self.ready / "vectors.tsv").read_text().splitlines()
        pairs = [line.split("\t") for line in raw]
        self.assertEqual([r["id"] for r in docs], [int(k) for k, _ in pairs])
        self.assertNotIn(44, [r["id"] for r in docs])
        z = np.array([json.loads(v) for _, v in pairs])
        self.assertEqual(z.shape, (99, 8))
        np.testing.assert_allclose(np.linalg.norm(z, axis=1), 1)
        x = load_npz(self.tf / "tfidf.npz")
        aligned = load_npz(self.ready / "tfidf.npz")
        self.assertEqual((aligned != x[[r["id"]-1 for r in docs]]).nnz, 0)

    def test_changed_sample(self):
        build(self.folder, self.tf, 20)
        self.clean.write_text(self.clean.read_text().replace("topic0", "revised"))
        with self.assertRaisesRegex(ValueError, "Sample changed"):
            reduce_sample(self.folder, self.ready, 20, 8)

    def test_invalid_dimensions(self):
        build(self.folder, self.tf, 20)
        with self.assertRaisesRegex(ValueError, "Too few"):
            reduce_sample(self.folder, self.ready, 20, 120)
        self.assertFalse(self.ready.exists())
