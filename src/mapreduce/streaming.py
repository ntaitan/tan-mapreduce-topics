"""Hadoop transport for the tan-node single-node lab."""
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from .mapper import read_pairs

HERE = Path(__file__).resolve().parent
INPUT_ROOT = "/tan65/datasets"
OUTPUT_ROOT = "/tan65/runs"


def dfs(*args):
    return subprocess.check_output(["hdfs", "dfs", *map(str, args)])


def check_yarn(log, job_name, out):
    ids = set(re.findall(r"application_\d+_\d+", log))
    if len(ids) != 1:
        raise RuntimeError("No unique YARN application ID. See " + str(out.with_suffix(".log")))
    app_id = ids.pop()
    client = build_opener(ProxyHandler({}))
    url = "http://127.0.0.1:8088/ws/v1/cluster/apps/" + app_id
    for _ in range(30):
        with client.open(url, timeout=8) as response:
            app = json.load(response)["app"]
        if app["state"] in ("FINISHED", "FAILED", "KILLED"):
            break
        time.sleep(1)
    out.write_text(json.dumps(app, indent=2) + "\n", encoding="utf-8")
    if (app["name"] != job_name or app["id"] != app_id or app["state"] != "FINISHED"
            or app["finalStatus"] != "SUCCEEDED"):
        raise RuntimeError("Unexpected YARN application status. See " + str(out))
    return app_id


class Yarn:
    def __init__(self, dataset, out):
        self.source = f"{INPUT_ROOT}/{dataset}/vectors.tsv"
        self.base = f"{OUTPUT_ROOT}/{out.name}"
        self.out = out

    def read_input(self):
        return dfs("-cat", self.source)

    def create(self):
        dfs("-mkdir", "-p", OUTPUT_ROOT)
        dfs("-mkdir", self.base)  # never reuse an existing run

    def save(self, *paths):
        dfs("-put", *paths, self.base + "/")

    def job(self, step, center_path, final=False):
        target = self.base + "/" + step
        job_name = "Tan65-" + self.out.name + "-" + step
        files = [HERE / "mapper.py", HERE / "reducer.py", center_path.resolve()]
        mapper = "/usr/bin/python3 mapper.py " + center_path.name
        cmd = ["mapred", "streaming",
               "-D", "mapreduce.job.name=" + job_name,
               "-D", "mapreduce.job.reduces=" + ("0" if final else "1"),
               "-D", "mapreduce.input.fileinputformat.split.maxsize=4194304",
               "-files", ",".join(p.as_uri() for p in files),
               "-input", self.source, "-output", target,
               "-mapper", mapper + (" assign" if final else " update"),
               "-reducer", "NONE" if final else "/usr/bin/python3 reducer.py"]
        logfile = self.out / (step + ".log")
        print("Submitting", job_name, " | log:", logfile, flush=True)
        with logfile.open("w") as out:
            status = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT)
        log = logfile.read_text(encoding="utf-8", errors="replace")
        if status.returncode:
            raise RuntimeError(f"Streaming failed. See {logfile}\n{log[-2000:]}")
        app_id = check_yarn(log, job_name, self.out / (step + ".json"))
        dfs("-test", "-e", target + "/_SUCCESS")
        data = dfs("-cat", target + "/part-*").decode("ascii").splitlines()
        return list(read_pairs(data)), app_id
