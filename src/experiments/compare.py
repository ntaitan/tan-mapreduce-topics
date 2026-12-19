"""Run paired Hadoop K-means jobs or verify saved results. StackSample, CC BY-SA 3.0."""
import argparse
import csv
import json
import math
import re
import tempfile
from pathlib import Path

import numpy as np

from src.mapreduce.mapper import read_pairs
from src.mapreduce.train import check_cost, fit, read_input, validate_labels
from src.mapreduce.streaming import INPUT_ROOT, OUTPUT_ROOT, dfs


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def options(name, method, seed, pilot=False):
    require(bool(re.fullmatch("[A-Za-z0-9_-]{1,64}", name)), "Invalid run name")
    return argparse.Namespace(dataset="pilot" if pilot else "main20k", name=name,
                              init=method, seed=seed, k=8, tol=0.001, max_iter=3 if pilot else 15)


def counters(log):
    fields = {}
    for key in ("Map input records", "Map output records", "Reduce input records",
                "Reduce output records", "Launched map tasks"):
        match = re.findall(r"(?m)^\s*" + re.escape(key) + r"\s*=\s*(\d+)", log)
        fields[key.lower().replace(" ", "_")] = int(match[-1]) if match else None
    n, m = fields["map_input_records"], fields["map_output_records"]
    fields["record_reduction_pct"] = round(100 * (1 - m / n), 6) if n and m is not None else None
    return fields


def app_ok(folder, step, app_id):
    app = read(folder / f"{step}.json")
    require(app["id"] == app_id and app["name"] == f"Tan65-{folder.name}-{step}"
            and app["state"] == "FINISHED" and app["finalStatus"] == "SUCCEEDED",
            f"Check YARN evidence for {folder}/{step}")


def audit(config):
    folder = Path("runs") / config.name
    result = read(folder / "result.json")
    for key, value in vars(config).items():
        require(result[key] == value, f"{folder}: different {key}")
    require(result["engine"] == "yarn" and result["source"] == f"{INPUT_ROOT}/{config.dataset}/vectors.tsv"
            and result["hdfs"] == f"{OUTPUT_ROOT}/{config.name}", "Unexpected input or engine")
    data = Path("data/processed") / config.dataset / "ready"
    ids, x, sha = read_input((data / "vectors.tsv").read_bytes(), data)
    require(sha == result["sha256"] and len(ids) == result["n"] and x.shape[1] == result["dimensions"],
            "Dataset does not match this run")
    with (folder / "history.csv").open(newline="", encoding="utf-8") as inp:
        rows = list(csv.DictReader(inp))
    require(1 <= len(rows) == result["iterations"] <= config.max_iter, "Invalid iteration count")
    previous = math.inf
    for i, row in enumerate(rows, 1):
        step = f"iter-{i:02d}"
        app_ok(folder, step, row["application_id"])
        count = json.loads(row["counts_before_update"])
        require(int(row["iteration"]) == i and len(count) == config.k and sum(count) == len(ids)
                and min(count) >= 0 and count.count(0) == int(row["empty_clusters"]),
                f"Invalid totals at {step}")
        cost = float(row["sse_before_update"])
        check_cost(cost, previous)
        previous = cost
        shift = float(row["max_shift"])
        require(math.isfinite(shift) and shift >= 0 and (shift > config.tol or i == len(rows)),
                "Unexpected convergence history")
        row.update(counters((folder / f"{step}.log").read_text(errors="replace")))
        require(row["map_input_records"] in (None, len(ids)), f"Wrong mapper input at {step}")
        row["name"] = config.name
    done = shift <= config.tol
    require(result["converged"] == done and (done or len(rows) == config.max_iter)
            and result["stop_reason"] == ("tol" if done else "max_iter")
            and math.isclose(shift, result["final_max_shift"]), "Wrong stop condition")
    app_ok(folder, "labels", result["labels_application_id"])
    centers = np.array(read(folder / f"centers-{len(rows):02d}.json"))
    require(centers.shape == (config.k, x.shape[1]), "Unexpected center shape")
    with (folder / "labels.tsv").open(encoding="ascii") as inp:
        pairs = list(read_pairs(inp))
    _, sizes, final_sse = validate_labels(pairs, ids, x, centers)
    check_cost(final_sse, previous)
    require(result["cluster_sizes"] == sizes and math.isclose(result["final_sse"], final_sse,
            abs_tol=1e-8, rel_tol=1e-9), "Final labels and metrics disagree")
    print(f"{config.name}: n={len(ids)}, final_sse={final_sse:.6f}, iterations={len(rows)}, "
          f"stop={result['stop_reason']}, loop_seconds={result['loop_seconds']:.2f}", flush=True)
    return result, rows


def compare(a, b):
    for key in ("dataset", "sha256", "source", "n", "dimensions", "seed", "k", "tol", "max_iter", "engine"):
        require(a[key] == b[key], f"Cannot compare different {key}")
    require(a["init"] == "random" and b["init"] == "plus", "Need random then plus")
    require(a["initial_ids"][0] == b["initial_ids"][0], "Different first center")
    delta = a["final_sse"] - b["final_sse"]
    return dict(seed=a["seed"], n=a["n"], sha256=a["sha256"], random_run=a["name"], plus_run=b["name"],
                random_final_sse=a["final_sse"], plus_final_sse=b["final_sse"],
                sse_random_minus_plus=delta,
                sse_reduction_pct_vs_random=(100 * delta / a["final_sse"] if a["final_sse"] else None),
                both_converged=a["converged"] and b["converged"],
                random_iterations=a["iterations"], plus_iterations=b["iterations"],
                random_loop_seconds=a["loop_seconds"], plus_loop_seconds=b["loop_seconds"])


def write_csv(path, table):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)


def export(results):
    (a, ra), (b, rb) = results
    summary = compare(a, b)
    dest = Path("evidence") / f"seed{a['seed']}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields = ("name", "init", "seed", "n", "dimensions", "k", "max_iter", "tol", "iterations",
              "stop_reason", "converged", "final_sse", "final_max_shift", "cluster_sizes",
              "init_seconds", "loop_seconds", "loop_and_assignment_seconds", "labels_application_id", "sha256")
    table = [{k: run[k] for k in fields} for run in (a, b)]
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        draft = Path(tmp) / "export"
        draft.mkdir()
        write_csv(draft / "comparison.csv", table)
        write_csv(draft / "history.csv", ra + rb)
        (draft / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
        if dest.exists():
            require(all((dest / p.name).read_bytes() == p.read_bytes() for p in draft.iterdir()),
                    f"{dest} already contains a different report. Archive it first.")
        else:
            draft.rename(dest)
    print(json.dumps(summary, indent=2))
    print("PASS | Paired comparison verified |", dest)


def run(cli):
    if cli.action == "pilot":
        result, _ = audit(options(cli.pilot_name, "plus", 65, pilot=True))
        print("PASS | pilot verified |", result["labels_application_id"])
        return
    jobs = [options(cli.random_name or f"main-random{cli.seed}", "random", cli.seed),
            options(cli.plus_name or f"main-plus{cli.seed}", "plus", cli.seed)]
    require(jobs[0].name != jobs[1].name and cli.seed >= 0, "Use distinct names and a valid seed")
    results = []
    for job in jobs:
        directory = Path("runs") / job.name
        if directory.exists() and not (directory / "result.json").is_file():
            raise FileExistsError(f"Incomplete {directory}. Inspect logs and choose --{job.init}-name with a new name.")
        if not directory.exists():
            if cli.action == "report":
                raise FileNotFoundError(directory)
            fit(job)
        result, rows = audit(job)
        if cli.action == "run":
            # A previous attempt might have saved local results before its last HDFS write.
            stored = json.loads(dfs("-cat", result["hdfs"] + "/result.json"))
            require(stored == result, "HDFS result differs from local result")
            dfs("-test", "-e", result["hdfs"] + "/labels/_SUCCESS")
        results.append((result, rows))
    export(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pilot", "run", "report"))
    parser.add_argument("--seed", type=int, default=65)
    parser.add_argument("--random-name")
    parser.add_argument("--plus-name")
    parser.add_argument("--pilot-name", default="pilot-plus65")
    run(parser.parse_args())
