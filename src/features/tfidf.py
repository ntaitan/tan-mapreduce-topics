"""TF-IDF from cleaned titles only. Stack Overflow / Kaggle StackSample, CC BY-SA 3.0."""
import argparse
import hashlib
import json
import platform
from collections import Counter

import numpy as np
import scipy
import sklearn
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import TfidfVectorizer

from src.preprocessing.profile_questions import ROOT, YEARS, new_output, report

SIZES = {"pilot": 200, "main20k": 4000}


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def records(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def validated_rows(directory, quota):
    summary = read_json(directory / "summary.json")
    rows = records(directory / "clean.jsonl")
    expected = {str(y): quota for y in YEARS}
    if (summary["sampled"] != len(rows) or summary["sampled_by_year"] != expected
            or Counter(str(r["year"]) for r in rows) != expected
            or summary["seed"] != 65 or summary["quota_per_year"] != quota):
        raise ValueError("Unexpected sample totals or seed. Check commit 09.")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate question ID")
    for r in rows:
        if (set(r) != {"id", "year", "title", "text"} or type(r["id"]) is not int
                or r["id"] < 1 or not isinstance(r["text"], str) or len(r["text"].split()) < 3):
            raise ValueError("Unexpected row in clean.jsonl")
    return rows


def build(directory, dest, quota):
    with new_output(dest) as work:
        rows = validated_rows(directory, quota)
        # split preserves the one-character programming language names c and r.
        model = TfidfVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False,
                                ngram_range=(1, 2), min_df=2, max_df=0.65, max_features=12000,
                                norm="l2", sublinear_tf=True, dtype=np.float64)
        matrix = model.fit_transform(r["text"] for r in rows).tocsr()
        vocab = model.get_feature_names_out().tolist()
        empty = np.diff(matrix.indptr) == 0
        if not np.isfinite(matrix.data).all():
            raise ValueError("Non-finite TF-IDF weights")
        save_npz(work / "tfidf.npz", matrix)
        np.save(work / "idf.npy", model.idf_)
        (work / "terms.json").write_text(json.dumps(vocab), encoding="utf-8")
        (work / "ids.json").write_text(json.dumps([r["id"] for r in rows]), encoding="ascii")
        stats = dict(documents=len(rows), features=len(vocab), nonzero_weights=int(matrix.nnz),
                     zero_tfidf_rows=int(empty.sum()), min_df=2, max_df=0.65,
                     max_features=12000, ngram_range=[1, 2], sublinear_tf=True,
                     feature_field="text", sample_sha256=checksum(directory / "clean.jsonl"),
                     python=platform.python_version(), sklearn=sklearn.__version__,
                     scipy=scipy.__version__, numpy=np.__version__,
                     files={p.name: checksum(p) for p in work.iterdir()})
        report(work, stats)
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset", choices=SIZES)
    args = cli.parse_args()
    folder = ROOT / args.dataset
    print(json.dumps(build(folder, folder / "tfidf", SIZES[args.dataset]), indent=2))
