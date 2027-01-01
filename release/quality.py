"""Mandatory backend regressions shared by local builds and managed approvals."""

import importlib
import re
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import catalogue as cat

ROOT = cat.ROOT
PYTHON = ROOT / "measurement/.venv/Scripts/python.exe"
CASES = Path(__file__).with_name("required-cases.txt")
COUNTS = {
    "test_registered": 19,
    "test_try_on": 23,
    "test_outfit_service": 15,
    "test_staff_setup": 7,
    "test_receiving": 11,
}


def manifest():
    names = CASES.read_text(encoding="ascii").splitlines()
    if (
        len(set(names)) != len(names)
        or Counter(n.partition(".")[0] for n in names) != COUNTS
        or not all(re.fullmatch(r"test_\w+\.\w+\.test_\w+", n) for n in names)
    ):
        raise ValueError("Review required test manifest")
    return {k: sorted(n for n in names if n.startswith(k + ".")) for k in COUNTS}


def inputs():
    files = [CASES, Path(__file__), ROOT / "database/test_database.py"]
    files.extend((ROOT / "backend").glob("test_*.py"))
    files.extend((ROOT / "backend/fashion_api").rglob("*.py"))
    files.extend((ROOT / "database/migrations").glob("*.sql"))
    return cat.digest(
        cat.encode({p.relative_to(ROOT).as_posix(): cat.sha(p) for p in files})
    )


def summary(ids):
    return {"passed": len(ids), "cases": cat.digest(cat.encode(sorted(ids)))}


def expected():
    return {name: summary(ids) for name, ids in manifest().items()}


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test.id()


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def execute(suite, required):
    if sorted(cases(suite)) != required:
        raise ValueError("Discovered tests differ from reviewed IDs")
    result = unittest.TextTestRunner(verbosity=2, resultclass=Results).run(suite)
    if (
        not result.wasSuccessful()
        or result.skipped
        or result.expectedFailures
        or result.testsRun != len(required)
        or sorted(result.passed) != required
    ):
        raise ValueError("Every required case must pass")
    return summary(result.passed)


def run():
    """Separate interpreters and disposable databases. Never parse console output."""
    before = inputs()
    results = expected()
    with TemporaryDirectory(dir=ROOT / "tmp") as tmp:
        for module, wanted in results.items():
            receipt = Path(tmp) / module
            subprocess.run(
                [PYTHON, "-B", __file__, module, receipt],
                cwd=ROOT,
                check=True,
                timeout=2700,
            )
            cat.regular(receipt)
            if receipt.read_bytes() != cat.encode(wanted):
                raise ValueError("Incomplete test receipt")
    if inputs() != before:
        raise ValueError("Regression inputs changed during tests")
    return results


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] not in COUNTS:
        raise SystemExit("Expected one approved test module and new receipt path")
    module = sys.argv[1]
    sys.path.insert(0, str(ROOT / "backend"))
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(importlib.import_module(module))
    if loader.errors:
        raise SystemExit("Test discovery failed")
    body = execute(suite, manifest()[module])
    with Path(sys.argv[2]).open("xb") as output:
        output.write(cat.encode(body))
