"""Check data alignment, then publish a verified dataset to HDFS, never overwrite."""
import argparse
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from uuid import uuid4

import numpy as np
from scipy.sparse import load_npz

from src.features.svd import DIM
from src.features.tfidf import ROOT, SIZES, checksum, read_json, records

BASE = "/tan65/datasets"
FILES = ("clean.jsonl", "vectors.tsv", "summary.json", "dropped.tsv")


def validate(folder, dimensions=DIM):
    meta = read_json(folder / "summary.json")
    for name in ("clean.jsonl", "vectors.tsv", "dropped.tsv", "tfidf.npz", "terms.json", "components.npy"):
        if checksum(folder / name) != meta["files"][name]:
            raise ValueError(f"File changed after SVD: {name}")
    rows = records(folder / "clean.jsonl")
    n = meta["retained"]
    if (len(rows) != n or n + meta["zero_tfidf"] + meta["near_zero_svd"] != meta["input_rows"]
            or meta["dimensions"] != dimensions or len(set(r["id"] for r in rows)) != n
            or Counter(str(r["year"]) for r in rows) != meta["retained_by_year"]):
        raise ValueError("Invalid retained rows or dimensions")
    tf = load_npz(folder / "tfidf.npz")
    if tf.shape != (n, len(read_json(folder / "terms.json"))) or tf.shape[1] != meta["features"]:
        raise ValueError("Invalid aligned TF-IDF matrix")
    with (folder / "vectors.tsv").open(encoding="ascii") as f:
        for row in rows:
            key, values = f.readline().split("\t", 1)
            v = np.asarray(json.loads(values), dtype=float)
            if (int(key) != row["id"] or v.shape != (dimensions,) or not np.isfinite(v).all()
                    or abs(np.linalg.norm(v) - 1) > 1e-8):
                raise ValueError(f"Invalid vector for {row['id']}")
        if f.readline():
            raise ValueError("Unexpected extra vector")
    return {name: checksum(folder / name) for name in FILES}


class Hdfs:
    def __init__(self):
        fs = subprocess.check_output(["hdfs", "getconf", "-confKey", "fs.defaultFS"], text=True)
        if not fs.strip().startswith("hdfs://"):
            raise RuntimeError(f"Expected HDFS, got {fs.strip()}")

    def run(self, *args):
        subprocess.run(["hdfs", "dfs", *map(str, args)], check=True)

    def exists(self, path):
        cmd = subprocess.run(["hdfs", "dfs", "-test", "-e", path], stderr=subprocess.PIPE, text=True)
        if cmd.returncode not in (0, 1):
            raise RuntimeError(cmd.stderr)
        return cmd.returncode == 0


def verify(fs, path, hashes):
    # Re-read the stored bytes, independent of the local source paths.
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "readback"
        fs.run("-get", path, target)
        for name, expected in hashes.items():
            if checksum(target / name) != expected:
                raise ValueError(f"Different bytes on HDFS: {path}/{name}")


def publish(folder, name, fs, hashes):
    dest = f"{BASE}/{name}"
    fs.run("-mkdir", "-p", BASE)
    if fs.exists(dest):
        verify(fs, dest, hashes)
        print("Existing dataset matches. No files overwritten.")
    else:
        stage = f"{BASE}/.upload-{name}-{uuid4().hex[:10]}"
        print("Temporary HDFS path:", stage, flush=True)
        fs.run("-mkdir", stage)
        fs.run("-put", *(folder / filename for filename in FILES), stage + "/")
        verify(fs, stage, hashes)
        if fs.exists(dest):
            raise FileExistsError(dest)
        fs.run("-mv", stage, dest)
    print(f"PASS | HDFS verified | {dest} | SHA256 {hashes['vectors.tsv']}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset", choices=SIZES)
    cli.add_argument("--check-only", action="store_true", help="Validate local files without Hadoop")
    args = cli.parse_args()
    directory = ROOT / args.dataset / "ready"
    fingerprints = validate(directory)
    print(f"Local checks passed: {args.dataset}", flush=True)
    if not args.check_only:
        publish(directory, args.dataset, Hdfs(), fingerprints)
