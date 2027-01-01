"""Look up Fashion Vision repository choices locally, without network calls."""

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALIASES = {
    "virtual try on": "g4",
    "virtual try-on": "g4",
    "try-on": "g4",
    "body detection": "g3",
    "measurement": "g3",
    "measurements": "g3",
    "scrapping": "scraping",
    "data scraping": "scraping",
    "web scraping": "scraping",
    "data scrapping": "scraping",
    "qr code": "g8",
    "catalog": "catalogue",
    "design": "ui",
    "recommendations": "g5",
    "recommendation": "g5",
    "software": "desktop",
    "app": "mobile",
}


def load_rows():
    entries = json.loads((ROOT / "repositories.json").read_text(encoding="utf-8"))[
        "rows"
    ]
    guide = (ROOT / "REPOSITORIES.md").read_text(encoding="utf-8")
    lines = [line for line in guide.splitlines() if line.startswith("| [")]
    if len(lines) != len(entries):
        raise ValueError("Repository counts differ between the guide and the index")
    seen = set()
    for item, line in zip(entries, lines):
        repo = item["repo"]
        url = f"https://github.com/{repo}"
        expected = f"| [{repo}]({url}) · {item['source']} | {item['status']} | "
        if not line.startswith(expected) or len(line.split("|")) != 6:
            raise ValueError(f"Check the table row and index order for {repo}")
        if repo.lower() in seen or item["github"] != url or not item["tags"]:
            raise ValueError(f"Duplicate or incomplete entry for {repo}")
        if not item["readme"].startswith(url + "/blob/") or not re.fullmatch(
            "[a-f0-9]{40}", item["readme_blob_sha"]
        ):
            raise ValueError(f"Check README evidence for {repo}")
        seen.add(repo.lower())
    return list(zip(entries, lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", help="task tag, gap ID or repository name", nargs="?")
    parser.add_argument(
        "--check", action="store_true", help="verify guide and source index"
    )
    parser.add_argument(
        "--handoff",
        action="store_true",
        help="include the public repository map for an assigned coding task",
    )
    args = parser.parse_args()
    rows = load_rows()
    if args.check:
        print(
            f"Verified {len(rows)} unique rows, origins, statuses and README hash formats offline."
        )
    if args.handoff:
        print("Public references only. Check scope and status before use.")
        print("Use relevant available tools and report evidence or missing access.")
        for row, _ in rows:
            print(f"{row['repo']} [{row['status']}]")
        if not args.task:
            return
        print("Selected sources and limits")
    if not args.task:
        if not args.check:
            print(
                "Tags:",
                " ".join(sorted({tag for row, _ in rows for tag in row["tags"]})),
            )
        return
    query = re.sub(r"^gap\s*(\d+)$", r"g\1", args.task.strip().lower())
    query = ALIASES.get(query, query)
    if query in {"g1", "database"}:
        print("Start with database/README.md and PROJECT_MEMORY/FIRST_BUILD.md.")
        return
    matches = [(row, line) for row, line in rows if query in row["tags"]]
    if not matches and query:
        matches = [(row, line) for row, line in rows if query in row["repo"].lower()]
    if not matches:
        parser.error("No match. Run without arguments to list tags.")
    for row, line in matches:
        use, limit = line.replace("’", "'").split("|")[3:5]
        print(f"{row['repo']} [{row['status']}] {row['github']}")
        print(" ", use.strip())
        print(" ", limit.strip())


if __name__ == "__main__":
    main()
