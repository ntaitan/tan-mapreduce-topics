"""SVD and a single aligned training set. Stack Overflow / Kaggle StackSample, CC BY-SA 3.0."""
import argparse
import json
from collections import Counter
from shutil import copyfile

import numpy as np
from scipy.sparse import load_npz, save_npz
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from src.features.tfidf import ROOT, SIZES, checksum, read_json, validated_rows
from src.preprocessing.profile_questions import LICENSE, SOURCE, new_output, report, write_row

DIM = 64
SEED = 65
EPS = 1e-10


def reduce_sample(folder, dest, quota, dims=DIM):
    tf = folder / "tfidf"
    with new_output(dest) as work:
        stats = read_json(tf / "summary.json")
        rows = validated_rows(folder, quota)
        if checksum(folder / "clean.jsonl") != stats["sample_sha256"]:
            raise ValueError("Sample changed after TF-IDF")
        for name in ("terms.json", "ids.json", "tfidf.npz", "idf.npy"):
            if checksum(tf / name) != stats["files"][name]:
                raise ValueError(f"TF-IDF file changed: {name}")
        if read_json(tf / "ids.json") != [r["id"] for r in rows]:
            raise ValueError("Sample order changed")
        x = load_npz(tf / "tfidf.npz").tocsr()
        if x.shape != (len(rows), len(read_json(tf / "terms.json"))):
            raise ValueError("TF-IDF shape mismatch")
        keep = np.flatnonzero(np.diff(x.indptr))
        if dims < 2 or min(len(keep), x.shape[1]) <= dims:
            raise ValueError("Too few nonempty documents or features for SVD")
        model = TruncatedSVD(n_components=dims, n_iter=7, random_state=SEED)
        with threadpool_limits(limits=1):
            z = model.fit_transform(x[keep])
        if not np.isfinite(z).all() or not np.isfinite(model.explained_variance_ratio_).all():
            raise ValueError("Invalid projection or variance")
        ok = np.linalg.norm(z, axis=1) > EPS
        selected = keep[ok]
        if len(selected) <= 8:
            raise ValueError("Too few vectors for K=8")
        vectors = normalize(z[ok], norm="l2")
        if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=0, atol=1e-8):
            raise ValueError("L2 normalization failed")
        seen = set(selected.tolist())
        tf_valid = set(keep.tolist())
        retained = Counter()
        with (work / "clean.jsonl").open("w", encoding="utf-8", newline="\n") as out, \
                (work / "vectors.tsv").open("w", encoding="ascii", newline="\n") as wire:
            for ix, vec in zip(selected, vectors):
                row = rows[ix]
                retained[str(row["year"])] += 1
                write_row(out, row)
                wire.write(str(row["id"]) + "\t" + json.dumps(vec.tolist(), separators=(",", ":")) + "\n")
        with (work / "dropped.tsv").open("w", encoding="ascii", newline="\n") as log:
            log.write("id\tyear\treason\n")
            for ix, row in enumerate(rows):
                if ix not in seen:
                    reason = "zero_tfidf" if ix not in tf_valid else "near_zero_svd"
                    log.write(f"{row['id']}\t{row['year']}\t{reason}\n")
        # Matrix, titles and vectors now have identical row order, including after removals.
        save_npz(work / "tfidf.npz", x[selected])
        copyfile(tf / "terms.json", work / "terms.json")
        np.save(work / "components.npy", model.components_)
        result = dict(source=SOURCE, license=LICENSE, input_rows=len(rows),
                      features=x.shape[1], dimensions=dims, seed=SEED, n_iter=7,
                      zero_tfidf=len(rows)-len(keep), near_zero_svd=int((~ok).sum()),
                      threshold=EPS, retained=len(selected), retained_by_year=dict(retained),
                      explained_variance_ratio_sum=float(model.explained_variance_ratio_.sum()),
                      normalization="l2", sample_sha256=stats["sample_sha256"],
                      files={p.name: checksum(p) for p in work.iterdir()})
        report(work, result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset", choices=SIZES)
    args = cli.parse_args()
    base = ROOT / args.dataset
    print(json.dumps(reduce_sample(base, base / "ready", SIZES[args.dataset]), indent=2))
