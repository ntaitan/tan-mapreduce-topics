"""Profile Stack Overflow / Kaggle StackSample. Data license: CC BY-SA 3.0."""
import argparse
import csv
import json
import os
import tempfile
from collections import Counter
from contextlib import contextmanager
from datetime import date
from pathlib import Path

SOURCE = "https://www.kaggle.com/datasets/stackoverflow/stacksample"
LICENSE = "https://creativecommons.org/licenses/by-sa/3.0/"
COLUMNS = ("Id", "OwnerUserId", "CreationDate", "ClosedDate", "Score", "Title", "Body")
YEARS = tuple(range(2012, 2017))
ROOT = Path("data/processed")


@contextmanager
def new_output(dest):
    """Publish only a finished directory. Keep existing experiments intact."""
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(f"{dest} exists. Pick a new --out or rename the old directory.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp) / "result"
        work.mkdir()
        yield work
        if dest.exists():
            raise FileExistsError(dest)
        os.rename(work, dest)


def write_row(out, row):
    out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def report(work, summary):
    (work / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def profile(source, dest):
    csv.field_size_limit(16 * 1024 * 1024)
    years, reasons = Counter(), Counter()
    seen = set()
    total = 0
    with new_output(dest) as work, source.open(encoding="latin1", newline="") as src, \
            (work / "candidates.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        reader = csv.DictReader(src, strict=True)
        if sorted(reader.fieldnames or []) != sorted(COLUMNS):
            raise ValueError(f"Expected Questions.csv columns {COLUMNS}, found {reader.fieldnames}")
        for row in reader:
            total += 1
            if total % 200000 == 0:
                print(f"Scanned {total:,} questions", flush=True)
            if None in row or None in row.values():
                raise ValueError(f"Wrong column count at CSV record {total}")
            try:
                key = int(row["Id"])
                year = date.fromisoformat(row["CreationDate"][:10]).year
                score = int(row["Score"])
                if key < 1:
                    raise ValueError
            except ValueError:
                reasons["invalid_metadata"] += 1
                continue
            years[year] += 1
            if year not in YEARS:
                reasons["outside_years"] += 1
            elif row["ClosedDate"].strip() != "NA":
                reasons["closed"] += 1
            elif score < 1:
                reasons["score_below_one"] += 1
            elif not row["Title"].strip():
                reasons["blank_title"] += 1
            elif key in seen:
                reasons["duplicate_id"] += 1
            else:
                seen.add(key)
                write_row(out, dict(id=key, year=year, score=score, title=row["Title"]))
        if not seen:
            raise ValueError("No candidates. Check source file, date range and ClosedDate.")
        if total != len(seen) + sum(reasons.values()):
            raise ValueError("Inconsistent row accounting")
        stats = dict(source=SOURCE, license=LICENSE, file=source.name, bytes=source.stat().st_size,
                     encoding="latin1", records=total, valid_metadata_by_year=dict(years),
                     excluded=dict(reasons), candidates=len(seen), first_year=YEARS[0],
                     last_year=YEARS[-1], minimum_score=1, closed_date="NA")
        report(work, stats)
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, default=Path("data/raw/Questions.csv"))
    cli.add_argument("--out", type=Path, default=ROOT / "01_profile")
    args = cli.parse_args()
    print(json.dumps(profile(args.source, args.out), indent=2))
