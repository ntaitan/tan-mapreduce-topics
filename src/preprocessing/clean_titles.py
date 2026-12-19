"""Title-only preparation for Stack Overflow / Kaggle StackSample, CC BY-SA 3.0."""
import argparse
import html
import json
import re
from collections import Counter
from pathlib import Path

from .profile_questions import ROOT, new_output, report, write_row

# A short, explicit vocabulary keeps the sample reproducible across Python environments.
STOP = set("""
a an the in on at is are am was were be been being to for by that this those these
can could would should will shall i me my we our you your it its they their he she
and or if of as from with without into out do did does doing how why when where
which what who use using used get getting want need trying please help thanks
there here some any have has had about way make like possible
""".split())
TECH = {"c++": "cpp", "c#": "csharp", ".net": "dotnet", "asp.net": "aspnet",
        "node.js": "nodejs", "f#": "fsharp", "objective-c": "objectivec"}
SPECIAL = re.compile(r"(?<![a-z0-9_])(" + "|".join(map(re.escape, TECH)) + r")(?![a-z_])")
URL = re.compile(r"(?:https?://|www\.)\S+")
MARKUP = re.compile(r"</?(?:strong|em|code|pre|b|i|a|p|br|span)\b[^>]*>")
WORD = re.compile(r"\b[a-z][a-z0-9_]{1,29}\b|\b[cr]\b")


def tokens(title):
    text = html.unescape(title).lower()
    text = URL.sub(" ", MARKUP.sub(" ", text))
    text = SPECIAL.sub(lambda match: " " + TECH[match[0]] + " ", text)
    return [token for token in WORD.findall(text) if token not in STOP]


def clean(source, dest):
    counts = Counter()
    terms = Counter()
    total = too_short = 0
    with new_output(dest) as work, source.open(encoding="utf-8") as src, \
            (work / "eligible.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        for line in src:
            row = json.loads(line)
            total += 1
            words = tokens(row["title"])
            if len(words) < 3:
                too_short += 1
                continue
            counts[row["year"]] += 1
            terms.update(words)
            write_row(out, dict(id=row["id"], year=row["year"], title=row["title"],
                                text=" ".join(words)))
        if not counts:
            raise ValueError("No eligible titles after cleaning")
        stats = dict(candidates=total, below_three_tokens=too_short, eligible=sum(counts.values()),
                     eligible_by_year=dict(counts), top_terms=terms.most_common(20),
                     feature_field="text", minimum_tokens=3)
        report(work, stats)
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, default=ROOT / "01_profile/candidates.jsonl")
    cli.add_argument("--out", type=Path, default=ROOT / "02_clean")
    args = cli.parse_args()
    print(json.dumps(clean(args.source, args.out), indent=2))
