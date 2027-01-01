"""Offline counterfactual only. Run from root with python -B -m measurement.chart_stress DIR."""

import json
import sys
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from measurement.span_benchmark import evaluate, survey


def audit_fixture():
    """Reuse the existing test-only public chart columns and actual offline matcher."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from test_api import PublishedChartChecks, chart_review, fittings

    fixtures = {
        "waist": ("trousers", PublishedChartChecks.india_columns("SP27")),
        "chest": ("shirt", PublishedChartChecks.india_columns("2714")),
    }

    @lru_cache(maxsize=4096)
    def lookup(site, mm):
        garment, columns = fixtures[site]
        cm = Decimal(mm) / 10
        if (
            chart_review.compare_columns(*columns, cm, error_mm=Decimal(10))
            != "same_unique"
        ):
            return None
        options = fittings.trial_candidates(
            columns[0], site, cm, "cm", error_mm=Decimal(10)
        )
        return next(
            row["size_label"]
            for row, status, _ in options[garment]
            if status == "chart_match"
        )

    return lookup


if __name__ == "__main__":
    print(json.dumps(evaluate(survey(Path(sys.argv[1])), audit_fixture()), indent=2))
