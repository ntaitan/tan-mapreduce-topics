"""Euclidean K-means via Hadoop Streaming. Stack Overflow / Kaggle StackSample, CC BY-SA 3.0."""
import argparse
import csv
import hashlib
import json
import math
import re
import time
from pathlib import Path

import numpy as np

from .initialize import choose
from .mapper import read_pairs
from .streaming import Yarn


def save_json(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, indent=2) + "\n", encoding="ascii")
    return path


def read_input(raw, directory):
    meta = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(raw).hexdigest()
    if digest != meta["files"]["vectors.tsv"]:
        raise ValueError("HDFS vectors differ from the commit 11 summary")
    ids, points = zip(*read_pairs(raw.decode("ascii").splitlines()))
    x = np.array(points, dtype=float)
    if (len(set(ids)) != len(ids) or min(ids) < 1 or meta["dimensions"] != 64
            or x.shape != (meta["retained"], 64) or not np.isfinite(x).all()
            or not np.allclose(np.linalg.norm(x, axis=1), 1, rtol=0, atol=1e-8)):
        raise ValueError("Invalid input vectors, IDs or count")
    return ids, x, digest


def update(centers, pairs, n):
    new = centers.copy()
    counts = [0] * len(centers)
    cost = 0.0
    for key, (count, mean, err) in pairs:
        if (not 0 <= key < len(centers) or counts[key] or type(count) is not int or count < 1
                or len(mean) != centers.shape[1] or not np.isfinite(mean).all()
                or not math.isfinite(err) or err < 0):
            raise ValueError("Bad reducer output")
        counts[key] = count
        new[key] = mean  # leave the old center untouched for an empty cluster
        cost += err
    if sum(counts) != n:
        raise ValueError("Reducer counts do not cover the input")
    shift = float(np.max(np.linalg.norm(new - centers, axis=1)))
    return new, counts, cost, shift


def validate_labels(pairs, ids, points, centers):
    labels = dict(pairs)
    if len(pairs) != len(ids) or set(labels) != set(ids):
        raise ValueError("Missing, repeated or unknown ID in final labels")
    groups, costs = zip(*(labels[i] for i in ids))
    if any(type(g) is not int or not 0 <= g < len(centers) for g in groups):
        raise ValueError("Invalid label")
    # Independent check in NumPy. Accept either nearest cluster in an exact tie.
    chosen = np.sum((points - centers[list(groups)]) ** 2, axis=1)
    best = np.minimum.reduce([np.sum((points - c) ** 2, axis=1) for c in centers])
    if (not np.isfinite(costs).all() or min(costs) < 0
            or not np.allclose(chosen, costs, atol=1e-10, rtol=1e-9)
            or not np.allclose(chosen, best, atol=1e-10, rtol=1e-9)):
        raise ValueError("Labels or distances do not match the final centers")
    return labels, np.bincount(groups, minlength=len(centers)).tolist(), math.fsum(costs)


def check_cost(new, old):
    if not math.isfinite(new) or new > old + 1e-8 * max(1.0, old):
        raise ValueError(f"SSE increased unexpectedly: {old} -> {new}")


def fit(args, backend=Yarn):
    if (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.name) or args.max_iter < 1
            or args.seed < 0 or args.tol < 0 or not math.isfinite(args.tol)):
        raise ValueError("Check the run name, seed, tol and max-iter")
    out = Path("runs") / args.name
    if out.exists():
        raise FileExistsError(f"Keep prior results. Use another --name instead of {args.name}")
    folder = Path("data/processed") / args.dataset / "ready"
    engine = backend(args.dataset, out)
    ids, points, digest = read_input(engine.read_input(), folder)
    print(f"Input verified: {len(ids)} points, {points.shape[1]} dimensions", flush=True)
    start_init = time.perf_counter()
    centers, indices = choose(points, args.k, args.init, args.seed)
    init_seconds = time.perf_counter() - start_init
    out.mkdir(parents=True)
    engine.create()
    info = dict(dataset=args.dataset, data=folder.as_posix(), sha256=digest, name=args.name,
                n=len(ids), dimensions=points.shape[1], k=args.k, init=args.init, seed=args.seed,
                max_iter=args.max_iter, tol=args.tol, hdfs=engine.base, source=engine.source,
                initial_ids=[ids[i] for i in indices], init_seconds=init_seconds)
    params = save_json(out / "params.json", info)
    center_path = save_json(out / "centers-00.json", centers.tolist())
    engine.save(params, center_path)
    previous = math.inf
    converged = False
    history = out / "history.csv"
    start = time.perf_counter()
    with history.open("w", newline="", encoding="ascii") as f:
        writer = csv.writer(f)
        writer.writerow(["iteration", "sse_before_update", "max_shift", "empty_clusters",
                         "counts_before_update", "job_seconds", "application_id"])
        for i in range(1, args.max_iter + 1):
            t = time.perf_counter()
            pairs, app_id = engine.job(f"iter-{i:02d}", center_path)
            elapsed = time.perf_counter() - t
            centers, counts, cost, shift = update(centers, pairs, len(ids))
            check_cost(cost, previous)
            previous = cost
            center_path = save_json(out / f"centers-{i:02d}.json", centers.tolist())
            engine.save(center_path)
            writer.writerow([i, cost, shift, counts.count(0), json.dumps(counts), elapsed, app_id])
            f.flush()
            print(f"{app_id} | step {i} | SSE before={cost:.6f} | max shift={shift:.6f}", flush=True)
            if shift <= args.tol:
                converged = True
                break
    loop_seconds = time.perf_counter() - start
    pairs, app_id = engine.job("labels", center_path, final=True)
    labels, sizes, sse = validate_labels(pairs, ids, points, centers)
    check_cost(sse, previous)
    with (out / "labels.tsv").open("w", encoding="ascii", newline="\n") as f:
        for key in ids:
            f.write(f"{key}\t{json.dumps(labels[key], separators=(',', ':'))}\n")
    result = dict(info, engine=type(engine).__name__.lower(), iterations=i, converged=converged, final_sse=sse, cluster_sizes=sizes,
                  final_centers=center_path.name, final_max_shift=shift, loop_seconds=loop_seconds,
                  loop_and_assignment_seconds=time.perf_counter()-start,
                  labels_application_id=app_id, stop_reason="tol" if converged else "max_iter")
    # Only expose a completed result after all required jobs and checks succeeded.
    pending = save_json(out / "result.json", result)
    engine.save(history, pending)
    print(f"PASS | {args.name} | {app_id} | n={len(ids)} | SSE={sse:.6f} | {result['stop_reason']}")
    print(f"Results: {out} | HDFS: {engine.base}")
    return result


def parse():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset", choices=("pilot", "main20k"))
    cli.add_argument("--name", required=True)
    cli.add_argument("--init", choices=("random", "plus"), required=True)
    cli.add_argument("--seed", type=int, default=65)
    cli.add_argument("--k", type=int, default=8)
    cli.add_argument("--tol", type=float, default=0.001)
    cli.add_argument("--max-iter", type=int, default=15)
    return cli.parse_args()


if __name__ == "__main__":
    fit(parse())
