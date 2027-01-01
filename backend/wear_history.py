"""Two historical controls for offline wear scoring. No camera or store claims.

Input: Misra et al. (RecSys 2018), CC BY 4.0, Kaggle distribution.
https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation
Only aggregate results leave memory. No model or user profile is exported.
"""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple
from zipfile import ZipFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent / ".deps"))

from replay_public import wear_summary

SHA256 = "0d69196d6598c69a2910749c433cc0585a89d224bdccb47e85744ec8636ebf74"
VERDICTS = {"small": "too_small", "fit": "fits", "large": "too_large"}


class Row(NamedTuple):
    user: int
    article: int
    category: str
    size: int
    verdict: str
    reading: int | None = None
    year: int | None = None


def records(archive, name):
    with archive.open(name + "_final_data.json") as stream:
        for line in stream:
            row = json.loads(line)
            category = row["category"]
            if row["fit"] not in VERDICTS or type(row["size"]) is not int:
                raise ValueError("Unexpected feedback format")
            value = row.get({"tops": "bust", "bottoms": "waist"}.get(category))
            yield Row(
                int(row["user_id"]),
                int(row["item_id"]),
                category,
                row["size"],
                row["fit"],
                int(value) if str(value).isdigit() and int(value) > 0 else None,
                int(row["review_date"][-4:]) if name == "renttherunway" else None,
            )


def unique_pairs(rows):
    counts = Counter((r.user, r.article) for r in rows)
    return [r for r in rows if counts[r.user, r.article] == 1]


def peers(rows):
    """ModCloth. Require two or more unanimous, distinct successful peers.

    Use raw numeric codes only for equality. No unit or landmark inference.
    The shopper and their whole fold are excluded from their reference set.
    """
    choices = [None] * len(rows)
    for fold in range(5):
        votes = defaultdict(Counter)
        for r in rows:
            if r.user % 5 != fold and r.reading and r.verdict == "fit":
                votes[r.category, r.article, r.reading][r.size] += 1
        for i, r in enumerate(rows):
            if r.user % 5 == fold and r.reading:
                options = votes.get((r.category, r.article, r.reading))
                if options and len(options) == 1 and options.total() >= 2:
                    choices[i] = next(iter(options))
    return choices


def previous(rows):
    """Rent the Runway. Freeze pre-2017 evidence for the entire test period."""
    history = defaultdict(Counter)
    seen = set()
    targets = []
    for r in rows:
        if r.year < 2017:
            seen.add((r.category, r.article, r.size))
            if r.verdict == "fit":
                history[r.user, r.category][r.size] += 1
        else:
            targets.append(r)
    choices = []
    for r in targets:
        votes = history[r.user, r.category].most_common(2)
        unique = votes and (len(votes) == 1 or votes[0][1] > votes[1][1])
        size = votes[0][0] if unique else None
        choices.append(size if (r.category, r.article, size) in seen else None)
    return targets, choices


def article_control(rows, targets):
    """Exploratory non-personalized control when no shopper history exists."""
    votes = defaultdict(Counter)
    for r in rows:
        if r.year < 2017 and r.verdict == "fit":
            votes[r.category, r.article][r.size] += 1
    choices = []
    for r in targets:
        top = votes[r.category, r.article].most_common(2)
        unique = top and (len(top) == 1 or top[0][1] > top[1][1])
        choices.append(top[0][0] if unique else None)
    return choices


def compare(rows, choices):
    counts = dict.fromkeys(
        ("no_advice", "missing", "different_item", *VERDICTS.values()), 0
    )
    for r, choice in zip(rows, choices, strict=True):
        if choice is None:
            counts["no_advice"] += 1
        elif choice != r.size:
            counts["different_item"] += 1
        else:
            counts[VERDICTS[r.verdict]] += 1
    result = wear_summary(counts)
    result["different_size"] = result.pop("different_item")
    result["all_recorded_fits"] = sum(r.verdict == "fit" for r in rows)
    return result


def report(path):
    with open(path, "rb") as fp:
        digest = hashlib.sha256()
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
        if digest.hexdigest() != SHA256:
            raise ValueError(
                "Different dataset revision. Review schema and split first."
            )
        with ZipFile(fp) as archive:
            cloth = list(records(archive, "modcloth"))
            rent = list(records(archive, "renttherunway"))
    a, b = unique_pairs(cloth), unique_pairs(rent)
    out = {
        "sha256": SHA256,
        "modcloth": {"rows": len(cloth), "unique_pairs": len(a)},
        "renttherunway": {"rows": len(rent), "unique_pairs": len(b)},
    }
    for category in ("tops", "bottoms"):
        target = [r for r in a if r.category == category]
        out["modcloth"][category] = dict(
            compare(target, peers(target)),
            numeric_readings=sum(r.reading is not None for r in target),
        )
    target, predictions = previous(b)
    out["renttherunway"]["all"] = compare(target, predictions)
    out["article_control"] = {}
    for category in ("shirt", "pants", "top", "dress"):
        subset = [
            (r, p)
            for r, p in zip(target, predictions, strict=True)
            if r.category == category
        ]
        out["renttherunway"][category] = compare(
            [r for r, _ in subset], [p for _, p in subset]
        )
        if category in ("shirt", "pants"):
            test = [r for r, _ in subset]
            out["article_control"][category] = compare(test, article_control(b, test))
    return out


if __name__ == "__main__":
    print(json.dumps(report(sys.argv[1]), indent=2))
