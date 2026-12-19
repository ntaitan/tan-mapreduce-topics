"""Local tests, including the stdin/stdout of workers. No Hadoop jobs are submitted."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from src.mapreduce.initialize import choose
from src.mapreduce.mapper import map_rows, read_pairs
from src.mapreduce.reducer import reduce_rows
from src.mapreduce.train import check_cost, fit, update, validate_labels

SRC = Path(__file__).resolve().parents[1] / "src/mapreduce"


class LocalCheck:
    """Execute real worker scripts and emulate partitioning and shuffle for tests only."""
    def __init__(self, dataset, out):
        self.base = "temporary-local-test"
        self.source = Path("data/processed") / dataset / "ready/vectors.tsv"
        self.source = str(self.source)

    def read_input(self):
        return Path(self.source).read_bytes()

    def create(self):
        pass

    def save(self, *paths):
        for p in paths:
            if not p.is_file():
                raise AssertionError(p)

    def job(self, step, center_path, final=False):
        def invoke(script, text, *args):
            return subprocess.run([sys.executable, str(SRC / script), *args],
                                  text=True, input=text, capture_output=True, check=True).stdout
        lines = self.read_input().decode().splitlines(keepends=True)
        mapped = []
        for p in range(3):
            data = "".join(lines[p::3])
            chunk = invoke("mapper.py", data, str(center_path), "assign" if final else "update")
            mapped.extend(chunk.splitlines(keepends=True))
        if not final:
            shuffled = "".join(sorted(mapped, key=lambda row: row.split("\t")[0]))
            mapped = invoke("reducer.py", shuffled).splitlines()
        return list(read_pairs(mapped)), "LOCAL-TEST"


class TestKMeans(unittest.TestCase):
    def test_seed_and_distinct(self):
        x = np.array([[i, i] for i in range(8)] * 3)
        starts = []
        for mode in ("random", "plus"):
            a, ids = choose(x, 6, mode, 65)
            self.assertEqual(ids, choose(x, 6, mode, 65)[1])
            self.assertEqual(len(np.unique(a, axis=0)), 6)
            starts.append(ids[0])
        self.assertEqual(starts[0], starts[1])

    def test_not_enough_unique_points(self):
        with self.assertRaises(ValueError):
            choose([[1, 2]] * 5, 2, "plus", 65)

    def test_tie(self):
        self.assertEqual(list(map_rows(["5\t[1,0]"], [[0, 0], [2, 0]], True)), [(5, [0, 1])])

    def test_invalid_inputs(self):
        for row in ["1\t[1]", "1\t[NaN,1]", "0\t[1,1]"]:
            with self.assertRaises(ValueError):
                list(map_rows([row], [[1, 1]]))

    def test_partial_aggregate(self):
        self.assertEqual(list(map_rows(["1\t[0]", "2\t[2]"], [[0], [10]])),
                         [(0, [2, [2], 4])])

    def test_weighted_average(self):
        rows = ["0\t[1,[0,0],0]", "0\t[3,[12,24],240]"]
        self.assertEqual(list(reduce_rows(rows)), [(0, [4, [3, 6], 240])])

    def test_empty_cluster_and_shift(self):
        centers = np.array([[0., 0.], [5., 8.]])
        new, counts, _, shift = update(centers, [(0, [3, [3, 4], 25])], 3)
        np.testing.assert_array_equal(new[1], centers[1])
        self.assertEqual((counts, shift), ([3, 0], 5))

    def test_wrong_totals_or_repeated_keys(self):
        for rows in [[(0, [2, [0], 3])], [(0, [1, [0], 2]), (0, [2, [0], 4])]]:
            with self.assertRaises(ValueError):
                update(np.zeros((2, 1)), rows, 3)

    def test_wrong_labels(self):
        for pairs in [[(1, [0, 0]), (1, [0, 0])], [(1, [0, 0]), (2, [0, 1])]]:
            with self.assertRaises(ValueError):
                validate_labels(pairs, (1, 2), np.eye(2), np.eye(2))

    def test_sse_must_not_increase(self):
        with self.assertRaises(ValueError):
            check_cost(2, 1)

    def test_workers_end_to_end(self):
        old = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                d = Path("data/processed/pilot/ready")
                d.mkdir(parents=True)
                x = np.zeros((12, 64))
                x[:6, 0], x[6:, 0] = 1, -1
                data = "".join(f"{i}\t{json.dumps(row.tolist())}\n" for i, row in enumerate(x, 1))
                raw = data.encode()
                (d / "vectors.tsv").write_bytes(raw)
                meta = dict(retained=12, dimensions=64, files={"vectors.tsv": hashlib.sha256(raw).hexdigest()})
                (d / "summary.json").write_text(json.dumps(meta))
                with contextlib.redirect_stdout(io.StringIO()):
                    for method in ("random", "plus"):
                        args = argparse.Namespace(dataset="pilot", name=method, init=method,
                                                  k=2, max_iter=4, seed=65, tol=0.001)
                        result = fit(args, backend=LocalCheck)
                        self.assertEqual(result["final_sse"], 0)
                        self.assertEqual(result["cluster_sizes"], [6, 6])
                        self.assertTrue(result["converged"])
                        with self.assertRaises(FileExistsError):
                            fit(args, backend=LocalCheck)
            finally:
                os.chdir(old)


class TestYarnChecks(unittest.TestCase):
    def test_detect_failed_or_wrong_application(self):
        from unittest.mock import patch
        from src.mapreduce.streaming import check_yarn
        with tempfile.TemporaryDirectory() as tmp, patch("src.mapreduce.streaming.build_opener") as opener:
            target = Path(tmp) / "app.json"
            for name, status in [("other", "SUCCEEDED"), ("expected", "FAILED"), ("expected", "SUCCEEDED")]:
                app = dict(name=name, state="FINISHED", id="application_123_0001", finalStatus=status)
                opener.return_value.open.return_value = io.BytesIO(json.dumps({"app": app}).encode())
                if name == "expected" and status == "SUCCEEDED":
                    self.assertEqual(check_yarn(app["id"], "expected", target), app["id"])
                else:
                    with self.assertRaises(RuntimeError):
                        check_yarn(app["id"], "expected", target)

    def test_no_yarn_id(self):
        from src.mapreduce.streaming import check_yarn
        with self.assertRaises(RuntimeError):
            check_yarn("LOCAL", "test", Path("status.json"))
