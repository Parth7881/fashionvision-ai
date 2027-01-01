"""Trusted offline provisioning only. No HTTP route or end-user DB privileges."""

from decimal import Decimal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .fittings import DIMENSIONS, body_range, trial_candidates


class ReviewError(ValueError):
    """Stable reasons without supplier records or user identifiers."""


def compare_columns(metric, imperial, amount_cm, *, error_mm):
    """Audit two transcriptions of one complete body chart offline.

    Compare the two trial results without choosing a preferred unit, exporting
    a size, publishing a review or inferring that every supplier row is present.
    """
    fields = (
        "brand",
        "style_id",
        "colour",
        "garment_type",
        "size_market",
        "size_system",
        "source_ref",
    )
    identity = None
    labels = None
    decisions = []
    for rows, unit in ((metric, "cm"), (imperial, "in")):
        if not isinstance(rows, (tuple, list)) or not rows:
            raise ReviewError("missing_column")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or any(
                not isinstance(row.get(k), str)
                or not row[k].strip()
                or row[k] != row[k].strip()
                or not row[k].isprintable()
                for k in (*fields, "size_label", "source_value")
            ):
                raise ReviewError("invalid_evidence")
            current = (*[row[k] for k in fields], row.get("landmark"))
            identity = identity or current
            garment = row["garment_type"]
            if (
                current != identity
                or garment not in DIMENSIONS
                or row.get("source_unit") != unit
                or row.get("basis", "body") != "body"
                or row.get("dimension", DIMENSIONS[garment]) != DIMENSIONS[garment]
                or (
                    "landmark" in row
                    and row["landmark"]
                    != {"shirt": "underarm", "trousers": "waistline"}[garment]
                )
            ):
                raise ReviewError("column_mismatch")
            if (
                any(
                    not isinstance(row.get(k), Decimal) or not row[k].is_finite()
                    for k in ("min_cm", "max_cm")
                )
                or body_range(row) is None
            ):
                raise ReviewError("invalid_range")
            if row["size_label"] in seen:
                raise ReviewError("duplicate_label")
            seen.add(row["size_label"])
        if labels is not None and labels != seen:
            raise ReviewError("label_mismatch")
        labels = seen
        # Use local labels as sort keys. This audit has no store variant IDs.
        options = trial_candidates(
            (dict(row, variant_id=row["size_label"]) for row in rows),
            DIMENSIONS[garment],
            amount_cm,
            "cm",
            error_mm=error_mm,
        )
        decisions.append(
            next(
                (
                    row["size_label"]
                    for row, status, _ in options.get(garment, ())
                    if status == "chart_match"
                ),
                None,
            )
        )
    if decisions[0] != decisions[1]:
        return "disagree"
    return "neither_unique" if decisions[0] is None else "same_unique"


def _reviewer(c, store, reviewer):
    # The provisioning operator authenticates the reviewer out of band.
    if not c.execute(
        """SELECT 1 FROM fv.membership
           WHERE store_id=%s AND account_id=%s AND revoked_at IS NULL
             AND staff_role IN ('owner','catalogue_editor') FOR SHARE""",
        (store, reviewer),
    ).fetchone():
        raise ReviewError("reviewer_unavailable")


def approve(conn, store, variant, revision, reviewer, expected):
    """Compare a separate supplier transcription against the staged edition."""
    if (
        not isinstance(expected, dict)
        or not expected
        or any(
            not isinstance(v, str)
            or not v.strip()
            or v != v.strip()
            or not v.isprintable()
            for v in expected.values()
        )
    ):
        raise ReviewError("invalid_evidence")
    with conn.transaction(), conn.cursor(row_factory=dict_row) as c:
        _reviewer(c, store, reviewer)
        row = c.execute(
            """SELECT * FROM fv.chart_candidate
               WHERE store_id=%s AND variant_id=%s AND revision=%s FOR SHARE""",
            (store, variant, revision),
        ).fetchone()
        if not row or row["evidence"] != expected:
            raise ReviewError("supplier_mismatch")
        if body_range(row) is None:
            raise ReviewError("invalid_range")
        result = c.execute(
            """INSERT INTO fv.chart_review
               (store_id,variant_id,revision,reviewed_by,evidence,min_cm,max_cm)
               VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (store_id,variant_id,revision) WHERE revoked_at IS NULL
               DO NOTHING RETURNING id""",
            (
                store,
                variant,
                revision,
                reviewer,
                Jsonb(row["evidence"]),
                row["min_cm"],
                row["max_cm"],
            ),
        ).fetchone()
        if not result:
            raise ReviewError("revoke_existing_review")
        return result["id"]


def revoke(conn, store, review_id, reviewer):
    """Withdraw only the specified approval. A stale retry cannot revoke a replacement."""
    with conn.transaction(), conn.cursor() as c:
        _reviewer(c, store, reviewer)
        c.execute(
            """UPDATE fv.chart_review SET revoked_at=clock_timestamp(),revoked_by=%s
               WHERE store_id=%s AND id=%s AND revoked_at IS NULL""",
            (reviewer, store, review_id),
        )
        return c.rowcount == 1
