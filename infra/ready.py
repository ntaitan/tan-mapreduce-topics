"""Compose readiness probe for a single-node HDFS and YARN lab."""
import json
from urllib.request import ProxyHandler, build_opener

opener = build_opener(ProxyHandler({}))


def read(path):
    with opener.open("http://127.0.0.1:" + path, timeout=2) as response:
        return json.load(response)


def ready():
    stats = read("9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState")
    metrics = read("8088/ws/v1/cluster/metrics")["clusterMetrics"]
    return stats["beans"][0]["NumLiveDataNodes"] >= 1 and metrics["activeNodes"] >= 1


if __name__ == "__main__":
    try:
        if not ready():
            raise SystemExit("No live DataNode or no active NodeManager")
        print("HDFS and YARN ready")
    except (OSError, LookupError, ValueError) as exc:
        raise SystemExit(str(exc))
