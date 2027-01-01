"""Synthetic-only, scheduled height and girth review. No identity or fit output."""

from dataclasses import dataclass

from . import girth_study as girth
from . import height_review as height


@dataclass(frozen=True)
class Plan:
    """Freeze before scoring. Each repeat schedules normal then dim light."""

    subjects: tuple[int, ...]
    sites: tuple[str, ...]
    repeats: int = 1

    def __post_init__(self):
        if (
            type(self.subjects) is not tuple
            or not self.subjects
            or any(type(s) is not int or s <= 0 for s in self.subjects)
            or len(set(self.subjects)) != len(self.subjects)
            or type(self.sites) is not tuple
            or not self.sites
            or any(type(s) is not str or s not in girth.SITES for s in self.sites)
            or len(set(self.sites)) != len(self.sites)
            or type(self.repeats) is not int
            or self.repeats < 1
        ):
            raise ValueError("Invalid paired plan")


def _light(attempt):
    return height.LIGHTING[(attempt - 1) % len(height.LIGHTING)]


def _joint(keys, rows, sites, repeats, allowance):
    metrics = {}
    for method, field in girth.METHODS.items():
        complete = 0
        passed = {}
        for key in keys:
            readings = [rows.get((key, site)) for site in sites]
            if any(r is None or getattr(r, field) is None for r in readings):
                continue
            complete += 1
            if all(girth._within(r, field, allowance) for r in readings):
                subject = key[0]
                passed[subject] = passed.get(subject, 0) + 1
        metrics[method] = {
            "complete_visits": complete,
            "within_all_sites_with_height": (
                sum(passed.values()) if allowance is not None else None
            ),
            "subjects_all_visits": (
                sum(count == repeats for count in passed.values())
                if allowance is not None
                else None
            ),
        }
    return metrics


def evaluate(plan, heights, girths, *, reference_bound_mm=None):
    """Score only held-out visits against an external plan.

    Height availability is required for a complete visit. Its error is scored
    separately, never compared to the girth tolerance. A missing record has
    no invented reference or prediction. An explicit null is a refusal.
    """
    if (
        not isinstance(plan, Plan)
        or type(heights) is not list
        or type(girths) is not list
    ):
        raise ValueError("Invalid paired input")
    subjects = set(plan.subjects)
    per_person = plan.repeats * len(height.LIGHTING)
    planned = len(subjects) * per_person
    allowance = girth._allowance(reference_bound_mm)
    try:
        height_stats = height.review(heights)["overall"] if heights else {}
    except height.ReviewError as exc:
        raise ValueError("Invalid height records") from exc
    reports = (
        girth.compare(girths, reference_bound_mm=reference_bound_mm) if girths else {}
    )
    accepted = set()
    for row in heights:
        key = row["subject"], row["attempt"]
        if (
            row["split"] != "heldout"
            or key[0] not in subjects
            or key[1] > per_person
            or row["lighting"] != _light(key[1])
        ):
            raise ValueError("Unplanned height record")
        if row["height_cm"] is not None:
            accepted.add(key)
    indexed = {}
    for r in girths:
        if (
            r.split != "heldout"
            or r.subject not in subjects
            or r.attempt > per_person
            or r.site not in plan.sites
        ):
            raise ValueError("Unplanned girth record")
        indexed[((r.subject, r.attempt), r.site)] = r

    sites = {}
    for site in plan.sites:
        report = reports.get(site) or girth._summary([], allowance)
        missing = planned - report["attempts"]
        sites[site] = {"missing": missing}
        for method in girth.METHODS:
            stats = report[method]
            sites[site][method] = {
                "refused": stats["refused"],
                "accepted": stats["accepted"],
                "coverage": stats["accepted"] / planned,
                "within_per_attempt": stats["within_10mm"] / planned
                if allowance is not None
                else None,
                "mae_mm": stats["mae_mm"],
            }
    return {
        "planned_subjects": len(subjects),
        "planned_visits": planned,
        "reference_bound_mm": reference_bound_mm,
        "height": {
            "missing": planned - len(heights),
            "refused": len(heights) - len(accepted),
            "coverage": len(accepted) / planned,
            "mae_cm": height_stats.get("mae_cm_per_attempt"),
        },
        "sites": sites,
        "joint": _joint(accepted, indexed, plan.sites, per_person, allowance),
        "planned_per_lighting": len(subjects) * plan.repeats,
        "by_lighting": {
            light: _joint(
                [k for k in accepted if _light(k[1]) == light],
                indexed,
                plan.sites,
                plan.repeats,
                allowance,
            )
            for light in height.LIGHTING
        },
        "sizing_enabled": False,
    }
