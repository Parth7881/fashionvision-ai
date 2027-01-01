"""Versioned store reviews, authenticated publishing and fitting preferences."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from psycopg.rows import dict_row
from pydantic import Field, StrictBool, model_validator

from . import contracts as t
from .access import Bearer, Failure, transaction
from .camera import CameraAnalysis, DepthAnalysis


class EditionRef(t.Model):
    variant_id: UUID
    revision: t.Revision


class InspectPair(t.Model):
    shirt_code: t.Name
    trousers_code: t.Name


class PublishPair(InspectPair):
    shirt: EditionRef
    trousers: EditionRef
    decision: Literal["approved", "excluded", "neutral"]
    expected_version: str = Field(pattern="^(0|[1-9][0-9]{0,18})$")


class Item(EditionRef):
    brand: str
    colour: str
    size: str


class ReviewedPair(t.Model):
    shirt: Item
    trousers: Item
    collection: str
    category: str
    version: str
    decision: Literal["approved", "excluded", "neutral"]


def routes(db, responses):
    api = APIRouter(prefix="/v2/outfit-pairs", responses=responses)

    def review(auth, body):
        args = ("inspect", None, None, None, None, None)
        if isinstance(body, PublishPair):
            version = int(body.expected_version)
            if version > 2**63 - 1:
                raise Failure(422, "invalid_input")
            args = (
                body.decision,
                version,
                body.shirt.variant_id,
                body.shirt.revision,
                body.trousers.variant_id,
                body.trousers.revision,
            )
        with transaction(db, auth, ("staff",)) as c:
            result = c.execute(
                "SELECT fv.review_pair(%s,%s,%s,%s,%s,%s,%s,%s) AS pairs",
                (body.shirt_code, body.trousers_code, *args),
            ).fetchone()["pairs"]
            if result is None:
                raise Failure(409, "pair_changed")
            if len(result) > 40:
                raise Failure(409, "pair_too_broad")
            return [ReviewedPair.model_validate(row) for row in result]

    @api.post("/inspect")
    def inspect_pair(auth: Bearer, body: InspectPair) -> list[ReviewedPair]:
        return review(auth, body)

    @api.post("/publish")
    def publish_pair(auth: Bearer, body: PublishPair) -> ReviewedPair:
        return review(auth, body)[0]

    return api


class Preferences(t.Model):
    preferred: list[EditionRef] = Field(max_length=4)
    colours: list[t.Name] = Field(max_length=4)
    colour_opt_in: StrictBool

    @model_validator(mode="after")
    def validate_scope(self):
        if (
            self.colour_opt_in != bool(self.colours)
            or len(set(self.colours)) != len(self.colours)
            or len({p.variant_id for p in self.preferred}) != len(self.preferred)
        ):
            raise ValueError("Invalid preference selection")
        self.preferred.sort(key=lambda p: p.variant_id)
        self.colours.sort()
        return self


class OutfitAnalysis(t.Analysis):
    preferences: Preferences


class CameraOutfitAnalysis(CameraAnalysis):
    preferences: Preferences


class DepthOutfitAnalysis(DepthAnalysis):
    preferences: Preferences


def decide(conn, store, reviewer, shirt, trousers, decision, *, expected_version):
    """Authorized provisioning follows chart review. Compare-and-swap per edition pair."""
    from .chart_review import ReviewError, _reviewer

    if (
        decision not in ("approved", "excluded", "neutral")
        or type(expected_version) is not int
        or expected_version < 0
    ):
        raise ReviewError("invalid_decision")
    with conn.transaction(), conn.cursor(row_factory=dict_row) as c:
        _reviewer(c, store, reviewer)
        # Serialize publishers before assigning versions, including first review.
        c.execute("SELECT id FROM fv.store WHERE id=%s FOR UPDATE", (store,))
        row = c.execute(
            """SELECT s.collection,s.category FROM fv.edition s
               JOIN fv.edition p USING(store_id,collection,category)
               WHERE s.store_id=%s
                 AND (s.variant_id,s.revision,s.garment_type)=(%s,%s,'shirt')
                 AND (p.variant_id,p.revision,p.garment_type)=(%s,%s,'trousers')
                 AND s.published_at IS NOT NULL AND s.retired_at IS NULL
                 AND p.published_at IS NOT NULL AND p.retired_at IS NULL
               FOR SHARE OF s,p""",
            (store, *shirt, *trousers),
        ).fetchone()
        if not row:
            raise ReviewError("pair_unavailable")
        before = c.execute(
            """SELECT version,decision FROM fv.pairing_review
               WHERE (store_id,shirt,shirt_revision,trousers,trousers_revision)=(%s,%s,%s,%s,%s)
               ORDER BY version DESC LIMIT 1""",
            (store, *shirt, *trousers),
        ).fetchone()
        if (before["version"] if before else 0) != expected_version:
            raise ReviewError("stale_pair")
        if before and before["decision"] == decision:
            return before["version"]
        return c.execute(
            """INSERT INTO fv.pairing_review(store_id,collection,category,shirt,shirt_revision,
                 trousers,trousers_revision,decision,reviewer)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING version""",
            (
                store,
                row["collection"],
                row["category"],
                *shirt,
                *trousers,
                decision,
                reviewer,
            ),
        ).fetchone()["version"]


def resolve(c, fitting, stocked, preferences):
    from .outfit_ranking import Signals

    store = fitting["store_id"]
    rows = c.execute(
        """SELECT DISTINCT ON (shirt,shirt_revision,trousers,trousers_revision)
           version,shirt,shirt_revision,trousers,trousers_revision,decision
           FROM fv.pairing_review WHERE store_id=%s AND collection=%s AND category=%s
           ORDER BY shirt,shirt_revision,trousers,trousers_revision,version DESC""",
        (store, fitting["collection"], fitting["category"]),
    ).fetchall()
    epoch = max((r["version"] for r in rows), default=0)

    def pairs(value):
        return frozenset(
            ((r["shirt"], r["shirt_revision"]), (r["trousers"], r["trousers_revision"]))
            for r in rows
            if r["decision"] == value
        )

    if preferences is None:
        return epoch, Signals(store, excluded=pairs("excluded"))
    request = fitting["requested_type"]
    kinds = (
        {"shirt", "trousers"}
        if request in ("full_set", "shirt", "trousers")
        else {request}
    )
    pool = [row for row in stocked.values() if row["garment_type"] in kinds]
    fav = frozenset((p.variant_id, p.revision) for p in preferences.preferred)
    colours = frozenset(preferences.colours)
    if not fav.issubset(
        {(r["variant_id"], r["revision"]) for r in pool}
    ) or not colours.issubset({r["colour"] for r in pool}):
        raise Failure(409, "preference_unavailable")
    return epoch, Signals(
        store,
        fav,
        pairs("approved"),
        pairs("excluded"),
        colours,
        preferences.colour_opt_in,
    )
