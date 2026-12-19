"""Stratified reservoirs. Data: Stack Overflow / Kaggle StackSample, CC BY-SA 3.0."""
import argparse
import json
import random
from collections import Counter
from pathlib import Path

from .profile_questions import LICENSE, ROOT, SOURCE, YEARS, new_output, report, write_row


def sample(source, dest, quota, seed=65):
    if quota <= 0:
        raise ValueError("quota must be positive")
    rng = {year: random.Random(seed + year) for year in YEARS}
    bins = {year: [] for year in YEARS}
    counts = Counter()
    with new_output(dest) as work, source.open(encoding="utf-8") as src:
        for line in src:
            row = json.loads(line)
            year = row["year"]
            if year not in bins or len(row["text"].split()) < 3:
                raise ValueError("Invalid eligible row. Recheck the cleaning stage.")
            counts[year] += 1
            group = bins[year]
            if len(group) < quota:
                group.append(row)
            else:
                # The n-th eligible item enters this year's sample with probability quota/n.
                slot = rng[year].randrange(counts[year])
                if slot < quota:
                    group[slot] = row
        shortage = {year: counts[year] for year in YEARS if counts[year] < quota}
        if shortage:
            raise ValueError(f"Need {quota} per year. Too few eligible rows: {shortage}")
        rows = [row for year in YEARS for row in sorted(bins[year], key=lambda x: x["id"])]
        if len({row["id"] for row in rows}) != len(rows):
            raise ValueError("Sample contains duplicate IDs")
        with (work / "clean.jsonl").open("w", encoding="utf-8", newline="\n") as out:
            for row in rows:
                write_row(out, row)
        stats = dict(source=SOURCE, license=LICENSE, seed=seed, seed_rule="seed + year",
                     quota_per_year=quota, eligible_by_year=dict(counts), sampled=len(rows),
                     sampled_by_year={y: len(bins[y]) for y in YEARS})
        report(work, stats)
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, default=ROOT / "02_clean/eligible.jsonl")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--quota", type=int, required=True, help="Questions per year")
    cli.add_argument("--seed", type=int, default=65)
    args = cli.parse_args()
    print(json.dumps(sample(args.source, args.out, args.quota, args.seed), indent=2))
