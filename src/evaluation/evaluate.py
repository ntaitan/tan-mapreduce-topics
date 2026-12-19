"""Post-clustering analysis of Stack Overflow / Kaggle StackSample (CC BY-SA 3.0)."""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse import load_npz
from sklearn import config_context
from sklearn.metrics import adjusted_mutual_info_score, adjusted_rand_score, silhouette_samples
from threadpoolctl import threadpool_limits

from src.experiments.compare import audit, compare, options, require
from src.features.tfidf import checksum, read_json, records
from src.mapreduce.mapper import read_pairs
from src.mapreduce.train import read_input
from src.preprocessing.profile_questions import new_output, report, SOURCE, LICENSE
from . import charts

REFERENCE = frozenset("python java javascript php c++ c# sql android ios ruby".split())


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_tags(path, ids):
    lookup = {q: set() for q in ids}
    with path.open(encoding="latin1", newline="") as inp:
        reader = csv.DictReader(inp)
        require({"Id", "Tag"} <= set(reader.fieldnames or []), "Expected Id,Tag in Tags.csv")
        for row in reader:
            key = int(row["Id"])
            if key in lookup:
                tag = (row["Tag"] or "").strip().lower()
                if tag and tag != "na":
                    lookup[key].add(tag)
    require(any(lookup.values()), "No matching tags. Check Tags.csv and question IDs.")
    return [lookup[key] for key in ids]


def proxy(tags):
    ref = [group & REFERENCE for group in tags]
    indices = np.array([i for i, group in enumerate(ref) if len(group) == 1], dtype=int)
    truth = [next(iter(ref[i])) for i in indices]
    return indices, truth


def match(a, b, k):
    overlap = np.zeros((k, k), dtype=int)
    np.add.at(overlap, (a, b), 1)
    _, cols = linear_sum_assignment(-overlap)
    return overlap, cols.tolist()


def score(x, y, tags):
    require(1 < len(np.unique(y)) < len(y), "Silhouette needs 2 to n-1 groups")
    with config_context(working_memory=96):
        values = silhouette_samples(x, y, metric="euclidean")
    ix, truth = proxy(tags)
    ok = len(set(truth)) > 1 and len(np.unique(y[ix])) > 1
    return dict(silhouette=float(values.mean()), negative_silhouette_pct=float(100*np.mean(values < 0)),
                proxy_n=len(ix), proxy_coverage_pct=100*len(ix)/len(y),
                ari_tags=float(adjusted_rand_score(truth, y[ix])) if ok else None,
                ami_tags=float(adjusted_mutual_info_score(truth, y[ix])) if ok else None), values


def rankings(counts):
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def profiles(run, k, docs, x, terms, tags, y, d2, sil):
    rows, examples = [], []
    for c in range(k):
        ix = np.flatnonzero(y == c)
        n = len(ix)
        means = np.asarray(x[ix].mean(axis=0)).ravel() if n else np.zeros(len(terms))
        words = [terms[i] for i in np.argsort(-means, kind="stable")[:10] if means[i] > 0]
        popular = rankings(Counter(tag for i in ix for tag in tags[i]))[:5]
        tag_list = " | ".join(f"{tag} ({count})" for tag, count in popular)
        nearest = ix[np.argsort(d2[ix], kind="stable")[:3]]
        for rank, i in enumerate(nearest, 1):
            qid = docs[i]["id"]
            examples.append(dict(run=run, cluster=c, rank=rank, id=qid,
                                 url=f"https://stackoverflow.com/questions/{qid}",
                                 distance_squared=float(d2[i]), title=docs[i]["title"]))
        # Descriptive anchors only. A human reviews titles before naming the topic.
        hint = (" / ".join(t for t, _ in popular[:2]) or " / ".join(words[:2])) if n else "Cụm rỗng"
        rows.append(dict(run=run, cluster=c, n=n, share_pct=100*n/len(y),
                         silhouette=float(sil[ix].mean()) if n else None,
                         suggested_topic=hint, keywords=" | ".join(words), top_tags=tag_list,
                         top_tag_pct=100*popular[0][1]/n if popular else 0,
                         representative_ids=" | ".join(str(docs[i]["id"]) for i in nearest)))
    return rows, examples


def load_pair(source):
    base = read_json(source / "summary.json")
    folder = Path("data/processed/main20k/ready")
    results = [audit(options(base[key], method, base["seed"]))[0]
               for key, method in [("random_run", "random"), ("plus_run", "plus")]]
    require(compare(*results) == base, "Summary differs from run outputs")
    meta = read_json(folder / "summary.json")
    for name in ("tfidf.npz", "terms.json", "clean.jsonl"):
        require(checksum(folder / name) == meta["files"][name], f"File changed: {name}")
    ids, z, digest = read_input((folder / "vectors.tsv").read_bytes(), folder)
    docs = records(folder / "clean.jsonl")
    require(digest == base["sha256"] and list(ids) == [r["id"] for r in docs], "Misaligned question IDs")
    x = load_npz(folder / "tfidf.npz").tocsr()
    terms = read_json(folder / "terms.json")
    require(x.shape == (len(ids), len(terms)), "TF-IDF shape mismatch")
    assignments = []
    for r in results:
        with (Path("runs") / r["name"] / "labels.tsv").open(encoding="ascii") as inp:
            labels = dict(read_pairs(inp))
        y, d2 = zip(*(labels[i] for i in ids))
        assignments.append((np.asarray(y, dtype=int), np.asarray(d2, dtype=float)))
    return ids, z, docs, x, terms, results, assignments


def evaluate(source, out, tag_path):
    if out.exists():
        raise FileExistsError(f"Results exist at {out}. Choose a different --out.")
    ids, z, docs, x, terms, results, assignments = load_pair(source)
    print("Labels verified. Reading Tags.csv for evaluation only...", flush=True)
    tags = load_tags(tag_path, ids)
    k = results[0]["k"]
    ix, truth = proxy(tags)
    metrics, groups, examples = [], [], []
    ys = [pair[0] for pair in assignments]
    overlap, order = match(*ys, k)
    matched = sum(int(overlap[i, j]) for i, j in enumerate(order))
    info = dict(n=len(ids), seed=results[0]["seed"], sha256=results[0]["sha256"],
                tags_sha256=checksum(tag_path), source=SOURCE, license=LICENSE,
                reference_tags=sorted(REFERENCE), tagged_n=sum(bool(t) for t in tags),
                proxy_n=len(ix), proxy_counts=dict(Counter(truth)),
                ari_between_runs=float(adjusted_rand_score(*ys)),
                ami_between_runs=float(adjusted_mutual_info_score(*ys)),
                matched_ids=matched, matched_pct=100*matched/len(ids))
    with new_output(out) as work, threadpool_limits(limits=1):
        for r, (y, dist) in zip(results, assignments):
            print("Full silhouette:", r["name"], len(y), "rows", flush=True)
            m, sil = score(z, y, tags)
            fields = ("name", "init", "n", "k", "seed", "iterations", "converged", "final_sse", "loop_seconds")
            metrics.append({**{key:r[key] for key in fields}, **m})
            group, sample = profiles(r["name"], k, docs, x, terms, tags, y, dist, sil)
            groups.extend(group)
            examples.extend(sample)
        mapping = [dict(random_cluster=i, plus_cluster=j, common=int(overlap[i, j]),
                        random_size=int(overlap[i].sum()), plus_size=int(overlap[:,j].sum()),
                        jaccard=float(overlap[i,j]/max(1,overlap[i].sum()+overlap[:,j].sum()-overlap[i,j])))
                   for i, j in enumerate(order)]
        write_csv(work / "metrics.csv", metrics)
        write_csv(work / "profiles.csv", groups)
        write_csv(work / "matching.csv", mapping)
        write_csv(work / "overlap.csv", [dict(random_cluster=i, **{"plus_"+str(j):int(n) for j,n in enumerate(row)})
                                        for i,row in enumerate(overlap)])
        # Keep original titles local, not in the files selected for Git.
        (work / ".gitignore").write_text("examples.json\n", encoding="ascii")
        (work / "examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8")
        charts.training(source, work)
        info["pca_variance_pct"] = charts.projection(z, ys, order, work)
        charts.heatmap(tags, ys, k, work)
        report(work, info)
    print(json.dumps(metrics, indent=2))
    print("PASS | Evaluation complete |", out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=65)
    cli.add_argument("--tags", type=Path, default=Path("data/raw/Tags.csv"))
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    source = Path("evidence") / f"seed{args.seed}"
    evaluate(source, args.out or source / "evaluation", args.tags)
