"""Submit a real single-step Hadoop Streaming test, validate YARN and HDFS."""
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

EXPECTED = ["0\t1.0 1.0 2", "1\t9.0 9.0 2"]


def dfs(*args):
    return subprocess.check_output(["hdfs", "dfs", *args], text=True)


def verify(rows, app, name):
    if app["name"] != name or app["state"] != "FINISHED" or app["finalStatus"] != "SUCCEEDED":
        raise ValueError(f"Unexpected YARN status for {name}")
    if sorted(rows.splitlines()) != EXPECTED:
        raise ValueError(f"Unexpected output {rows!r}")


def main():
    name = "smoke-" + uuid4().hex[:10]
    logdir = Path("runs") / name
    logdir.mkdir(parents=True)
    base = "/tan65/" + name
    print("Log directory:", logdir, "| HDFS:", base, flush=True)
    dfs("-mkdir", "-p", base + "/input")
    for filename, data in [("a.txt", "0 0\n8 8\n"), ("b.txt", "2 2\n10 10\n")]:
        source = logdir / filename
        source.write_text(data)
        dfs("-put", str(source), base + "/input/")
    worker = Path(__file__).with_name("tiny_step.py").resolve()
    cmd = ["mapred", "streaming", "-D", "mapreduce.job.name=" + name,
           "-D", "mapreduce.job.reduces=1", "-files", worker.as_uri(),
           "-input", base + "/input", "-output", base + "/output",
           "-mapper", "/usr/bin/python3 tiny_step.py map",
           "-reducer", "/usr/bin/python3 tiny_step.py reduce"]
    log = logdir / "job.log"
    with log.open("w") as stream:
        result = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT)
    details = log.read_text(errors="replace")
    ids = set(re.findall(r"application_\d+_\d+", details))
    if result.returncode or len(ids) != 1:
        print(details[-3200:])
        raise SystemExit(f"Submission failed or no unique YARN application ID. See {log}")
    app_id = ids.pop()
    print("Application:", app_id, flush=True)
    opener = build_opener(ProxyHandler({}))
    for _ in range(30):
        with opener.open("http://127.0.0.1:8088/ws/v1/cluster/apps/" + app_id, timeout=5) as res:
            app = json.load(res)["app"]
        if app["state"] in ("FINISHED", "FAILED", "KILLED"):
            break
        time.sleep(1)
    (logdir / "yarn.json").write_text(json.dumps(app, indent=2) + "\n")
    dfs("-test", "-e", base + "/output/_SUCCESS")
    rows = dfs("-cat", base + "/output/part-*")
    (logdir / "centers.tsv").write_text(rows)
    verify(rows, app, name)
    print(rows, end="")
    print("PASS | HDFS OK | YARN SUCCEEDED | centers OK")


if __name__ == "__main__":
    main()
