"""Combine sufficient statistics from all mappers for each cluster."""
import json
import math
import sys
from itertools import groupby


def read_pairs(lines):
    for line in lines:
        key, raw = line.split("\t", 1)
        yield int(key), json.loads(raw)


def reduce_rows(lines):
    for key, batch in groupby(read_pairs(lines), key=lambda pair: pair[0]):
        count, total, sse = 0, None, 0.0
        for _, (n, sums, partial_cost) in batch:
            if total is None:
                total = [0.0] * len(sums)
            if (type(n) is not int or n < 1 or not sums or len(sums) != len(total)
                    or not all(map(math.isfinite, sums)) or not math.isfinite(partial_cost)
                    or partial_cost < 0):
                raise ValueError("Bad mapper aggregate")
            count += n
            total = [a + b for a, b in zip(total, sums)]
            sse += partial_cost
        yield key, [count, [s / count for s in total], sse]


if __name__ == "__main__":
    total = 0
    for key, value in reduce_rows(sys.stdin):
        total += value[0]
        print(key, json.dumps(value, separators=(",", ":"), allow_nan=False), sep="\t")
    print(f"reporter:counter:Tan65,reducePoints,{total}", file=sys.stderr)
