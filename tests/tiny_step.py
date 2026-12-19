"""One reference Lloyd step on four 2-D points. Test fixture only."""
import sys
from itertools import groupby

CENTERS = [(0, 0), (10, 10)]


def mapper(lines):
    for line in lines:
        x, y = map(int, line.split())
        key = min(range(2), key=lambda k: (x-CENTERS[k][0])**2 + (y-CENTERS[k][1])**2)
        print(f"{key}\t{x} {y}")


def reducer(lines):
    pairs = (line.strip().split("\t", 1) for line in lines)
    for key, rows in groupby(pairs, key=lambda p: p[0]):
        sx = sy = count = 0
        for _, value in rows:
            x, y = map(int, value.split())
            sx += x
            sy += y
            count += 1
        print(f"{key}\t{sx/count:.1f} {sy/count:.1f} {count}")


if __name__ == "__main__":
    {"map": mapper, "reduce": reducer}[sys.argv[1]](sys.stdin)
