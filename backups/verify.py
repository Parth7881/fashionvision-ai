"""Verify encrypted recovery volumes without decrypting them. Python 3.10+."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


def index(path):
    data = json.loads(path.read_bytes())
    result = {}
    for row in data["assets"]:
        name = row["asset"]
        if (
            not re.fullmatch(r"[0-9]{2}-[a-z]+-[0-9]{3}\.zip\.gpg", name)
            or name in result
            or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
            or any(
                type(row[k]) is not int or row[k] < 0
                for k in ("files", "source_bytes", "stored_bytes")
            )
        ):
            raise ValueError("Invalid or duplicate volume")
        result[name] = row
    if not result or len(result) != data["volumes"]:
        raise ValueError("Wrong volume count")
    for field in ("files", "source_bytes", "stored_bytes"):
        if sum(r[field] for r in result.values()) != data[field]:
            raise ValueError("Inconsistent totals")
    return data, result


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def local(folder, name):
    path = folder / name
    if path.is_symlink() or not path.is_file():
        return None
    return path.stat().st_size, digest(path)


def api(path):
    proc = subprocess.run(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "repos/Parth7881/fashionvision-ai" + path,
        ],
        check=True,
        stdout=subprocess.PIPE,
        timeout=90,
    )
    return json.loads(proc.stdout)


def remote(data, group=None):
    repo = api("")
    if repo["id"] != 1520232814 or repo["private"] is not True:
        raise ValueError("Expected the original private repository")
    release_id = int(data["release_id"])
    metadata = api(f"/releases/{release_id}")
    if metadata["tag_name"] != data["tag"]:
        raise ValueError("Release tag changed")
    print("Release state", "draft" if metadata["draft"] else "published")
    assets = {}
    for page in range(1, 12):
        batch = api(f"/releases/{release_id}/assets?per_page=100&page={page}")
        for item in batch:
            name = item["name"]
            if group is not None and not name.startswith(group + "-"):
                continue
            if name in assets or item["state"] != "uploaded":
                raise ValueError("Duplicate or unfinished remote asset")
            assets[name] = (
                item["size"],
                (item.get("digest") or "").removeprefix("sha256:"),
            )
        if len(batch) < 100:
            return assets
    raise ValueError("Too many assets")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--group", help="Two-digit group, such as 01 for history")
    target = cli.add_mutually_exclusive_group(required=True)
    target.add_argument("--directory", type=Path)
    target.add_argument(
        "--github", action="store_true", help="Read GitHub release metadata via gh"
    )
    args = cli.parse_args()
    data, expected = index(args.manifest)
    if args.group is not None:
        expected = {k: v for k, v in expected.items() if k[:2] == args.group}
        if not expected:
            cli.error("Unknown group")
    actual = remote(data, args.group) if args.github else {}
    failed = []
    for name, row in expected.items():
        got = actual.get(name) if args.github else local(args.directory, name)
        if got != (row["stored_bytes"], row["sha256"]):
            failed.append(name)
    if args.github and args.group is None and set(actual).difference(expected):
        raise SystemExit("Unexpected remote assets. Review the release.")
    print(f"Verified {len(expected) - len(failed)}/{len(expected)} volumes")
    if failed:
        raise SystemExit("Missing or mismatched volumes\n" + "\n".join(failed))


if __name__ == "__main__":
    main()
