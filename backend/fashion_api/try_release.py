"""Store-scoped release control. Only for the trusted operations process."""

from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)

Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    purpose: Literal["fv-try-on-026"]
    approval: UUID
    store: UUID
    origin: Annotated[
        str, StringConstraints(pattern=r"^https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?$")
    ]
    image: Digest
    apk: Digest
    p6_evidence: Digest
    rollback_evidence: Digest
    alert_evidence: Digest
    valid_from: AwareDatetime
    valid_until: AwareDatetime

    @model_validator(mode="after")
    def bounded(self):
        if not 0 < (self.valid_until - self.valid_from).total_seconds() <= 86400:
            raise ValueError("Approval window must be within one day")
        hashes = (
            self.image,
            self.apk,
            self.p6_evidence,
            self.rollback_evidence,
            self.alert_evidence,
        )
        if len(set(hashes)) != len(hashes) or any(not int(h, 16) for h in hashes):
            raise ValueError("Require distinct evidence")
        return self

    @property
    def build(self):
        return sha256((self.image + "|" + self.origin).encode()).digest()


def verify(raw, signature, public, image, origin, apk):
    if len(raw) > 4096 or len(signature) != 64:
        raise ValueError("Invalid approval size")
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(signature, raw)
    except InvalidSignature:
        raise ValueError("Invalid approval") from None
    approval = Approval.model_validate_json(raw)
    # Require one canonical encoding, including timestamps and each member exactly once.
    if raw != approval.model_dump_json().encode() or (
        approval.image,
        approval.origin,
        approval.apk,
    ) != (image, origin, apk):
        raise ValueError("Wrong build or noncanonical approval")
    return approval, sha256(raw).digest()


def serialize(c):
    c.execute("SET LOCAL lock_timeout='4s'")
    c.execute("SET LOCAL statement_timeout='15s'")
    c.execute("SELECT pg_advisory_xact_lock(172590,26)")


def blockers(c, store):
    flags = c.execute(
        """SELECT
        EXISTS(SELECT FROM fv.try_tick WHERE store_id=%(s)s AND last_ok>clock_timestamp()-interval '90 seconds') AS expiry_worker,
        EXISTS(SELECT FROM fv.try_reviewer r JOIN fv.membership m USING(store_id,account_id)
          WHERE r.store_id=%(s)s AND m.revoked_at IS NULL AND m.staff_role IN ('owner','catalogue_editor')) AS reviewer,
        EXISTS(SELECT FROM fv.try_asset a JOIN fv.edition e ON (e.store_id,e.variant_id,e.revision)=(a.store_id,a.variant_id,a.revision)
          WHERE a.store_id=%(s)s AND a.withdrawn_at IS NULL AND a.valid_until>clock_timestamp() AND e.retired_at IS NULL AND e.published_at IS NOT NULL) AS assets,
        EXISTS(SELECT FROM fv.preview_budget WHERE store_id=%(s)s AND retired_at IS NULL AND used<cap
          AND valid_from<=clock_timestamp() AND valid_until>clock_timestamp()) AS branch_budget,
        EXISTS(SELECT FROM fv.render_pool WHERE enabled AND remaining>0 AND until_at>clock_timestamp()) AS account_budget,
        NOT EXISTS(SELECT FROM fv.try_visit WHERE store_id=%(s)s AND expires<=clock_timestamp()) AS cleanup
        """,
        {"s": store},
    )
    return [
        column.name
        for column, ok in zip(flags.description, flags.fetchone(), strict=True)
        if not ok
    ]


def activate(c, approval, proof):
    from .try_ops import health

    serialize(c)
    s = approval.store
    if blockers(c, s) or health(c)["alerts"]:
        raise ValueError("Unhealthy installation")
    grant = c.execute(
        """INSERT INTO fv.try_release(approval,store_id,build,proof,until_at)
        SELECT %s,%s,%s,%s,%s WHERE %s<=clock_timestamp() AND clock_timestamp()<%s
         AND NOT EXISTS(SELECT FROM fv.try_visit WHERE store_id=%s)
         AND NOT EXISTS(SELECT FROM fv.try_release WHERE stopped_at IS NULL AND build<>%s)
         ON CONFLICT DO NOTHING RETURNING approval""",
        (
            approval.approval,
            s,
            approval.build,
            proof,
            approval.valid_until,
            approval.valid_from,
            approval.valid_until,
            s,
            approval.build,
        ),
    ).fetchone()
    if not grant:
        raise ValueError("Expired, replayed, undrained or incompatible release")
    return {"activated": True}


def status(c, store, build):
    row = c.execute(
        """SELECT until_at>clock_timestamp(),build=%s FROM fv.try_release
        WHERE store_id=%s AND stopped_at IS NULL""",
        (build, store),
    ).fetchone()
    problems = blockers(c, store)
    if not row or not row[0]:
        problems.append("no_active_release")
    elif not row[1]:
        problems.append("wrong_build")
    return {"alerts": problems}


def stop(c, store=None):
    """Commit the fence before cleanup. A blocked visit must not undo the stop."""
    serialize(c)
    c.execute(
        """UPDATE fv.try_release SET stopped_at=clock_timestamp()
        WHERE stopped_at IS NULL AND (%s::uuid IS NULL OR store_id=%s)""",
        (store, store),
    )
    if store is None:
        c.execute("UPDATE fv.render_pool SET enabled=false")
    c.commit()
    return drain(c, store)


def drain(c, store=None):
    serialize(c)
    args = (store, store)
    if c.execute(
        """SELECT 1 FROM fv.try_release WHERE stopped_at IS NULL
                    AND (%s::uuid IS NULL OR store_id=%s)""",
        args,
    ).fetchone():
        raise ValueError("Cannot drain an active rollout")
    dropped = c.execute(
        """DELETE FROM fv.try_visit WHERE id IN (
        SELECT id FROM fv.try_visit WHERE %s::uuid IS NULL OR store_id=%s
        ORDER BY expires LIMIT 100 FOR UPDATE SKIP LOCKED)""",
        args,
    ).rowcount
    left = c.execute(
        "SELECT count(*) FROM fv.try_visit WHERE %s::uuid IS NULL OR store_id=%s", args
    ).fetchone()[0]
    return {
        "disabled": True,
        "purged": dropped,
        "pending": left,
        "alerts": ["drain_pending"] if left else [],
    }
