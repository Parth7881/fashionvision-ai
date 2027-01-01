"""Check the design against the local v1, v2 and v3 schemas. No app imports or network."""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def schema_name(node):
    schema = node.get("content", {}).get("application/json", {}).get("schema", {})
    if "anyOf" in schema:
        return " or ".join(item["$ref"].split("/")[-1] for item in schema["anyOf"])
    return schema["$ref"].split("/")[-1] if schema else "–"


def verify():
    schema = json.loads((ROOT / "backend/openapi.json").read_text(encoding="utf-8"))
    expected = {}
    for path, methods in schema["paths"].items():
        for method, op in methods.items():
            name = (method.upper(), path)
            success = [(k, v) for k, v in op["responses"].items() if k.startswith("2")]
            [(status, response)] = success
            key = [
                p
                for p in op.get("parameters", [])
                if p["in"] == "header" and p["name"] == "Idempotency-Key"
            ]
            if key and (not key[0]["required"] or key[0]["schema"]["format"] != "uuid"):
                raise ValueError(f"Key format changed for {name}")
            expected[name] = (
                schema_name(op.get("requestBody", {})),
                f"{status} {schema_name(response)}",
                "UUID" if key else "–",
                bool(op.get("security")),
            )

    actual = {}
    for row in (HERE / "06-contracts.md").read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\| (GET|POST) \| /v[123]/", row):
            continue
        verb, path, actor, body, success, key, retry = (
            cell.strip() for cell in row.strip("|").split("|")
        )
        name = (verb, path)
        if (
            name in actual
            or not retry
            or actor not in {"B", "S", "D", "S,D", "C+B", "C"}
        ):
            raise ValueError(f"Invalid contract row {row}")
        # OpenAPI currently exposes bearer presence, not all actor permissions.
        actual[name] = (body, success, key, actor != "B")
    if actual != expected or not expected:
        diff = {
            k
            for k in actual.keys() | expected.keys()
            if actual.get(k) != expected.get(k)
        }
        raise ValueError(f"Check documented operations {sorted(diff)}")

    overview = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    pages = 0
    for filename, pattern, count in (
        ("02-android.md", r"^\| (\d+) · ", 9),
        ("03-windows.md", r"\bS(\d\d)\b", 10),
        ("04-website.md", r"^\| W(\d\d) · ", 4),
    ):
        content = (HERE / filename).read_text(encoding="utf-8")
        group = {"02": "", "03": "S", "04": "W"}[filename[:2]]
        outline = re.findall(r"^\| " + group + r"(\d+) \|", overview, re.MULTILINE)
        detail = re.findall(pattern, content, re.MULTILINE)
        ids = set(range(1, count + 1))
        if set(map(int, outline)) != ids or set(map(int, detail)) != ids:
            raise ValueError(f"Page identifiers diverged for {filename}")
        pages += count

    print(f"Matched {len(expected)} local operations and {pages} page IDs.")
    print("Actor permissions and client behaviour need separate tests.")


if __name__ == "__main__":
    verify()
