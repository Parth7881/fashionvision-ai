"""A staff login must also be explicitly assigned to review at this branch."""

from hashlib import sha256

from .access import Failure, transaction
from .try_sessions import encode, require
from .try_vault import candidate, garment, person

INPUT = ("one_adult", "front_view", "fully_clothed", "unobstructed", "correct_item")
OUTPUT = (
    "identity",
    "limbs",
    "garment",
    "colour",
    "structure",
    "print_scale",
    "background",
)


def check(c):
    if not c.execute("SELECT fv.try_reviewer_here() AS ok").fetchone()["ok"]:
        raise Failure(403, "access_denied")


def item(c, key=None):
    return c.execute(
        """SELECT t.*,a.colour,a.sealed,a.digest,a.revision AS garment_revision
        FROM fv.try_visit t JOIN fv.try_asset a ON
        (t.store_id,t.variant_id,t.edition,t.asset_digest)=(a.store_id,a.variant_id,a.revision,a.digest)
        WHERE t.stage IN ('intake','review') AND t.expires>clock_timestamp() AND a.valid_until>clock_timestamp()
        AND a.withdrawn_at IS NULL AND fv.render_enabled() AND (%s::uuid IS NULL OR t.id=%s)
        ORDER BY t.expires LIMIT 1 FOR UPDATE OF t SKIP LOCKED""",
        (key, key),
    ).fetchone()


def binding(t):
    return sha256(
        t["id"].bytes
        + t["stage"].encode()
        + t["person_digest"]
        + t["asset_digest"]
        + (t["output_digest"] or b"")
    ).hexdigest()


def pending(db, runtime, auth, known=None):
    with transaction(db, auth, ("staff",)) as c:
        check(c)
        t = item(c)
        if not t:
            return {"stage": "idle"}
        if known == binding(t):
            return {"stage": "current", "binding": known}
        output = t["stage"] == "review"
        a = dict(t, revision=t["garment_revision"])
        return {
            "id": t["id"],
            "stage": t["stage"],
            "binding": binding(t),
            "checks": OUTPUT if output else INPUT,
            "still": encode(person(runtime, t)),
            "tee": encode(garment(runtime, t, a)),
            "candidate": encode(candidate(runtime, t)) if output else None,
            "expires": t["expires"],
        }


def decide(db, auth, b):
    with transaction(db, auth, ("staff",)) as c:
        check(c)
        t = item(c, b.id)
        require(t and b.binding == binding(t))
        output = t["stage"] == "review"
        require(set(b.checks) == set(OUTPUT if output else INPUT))
        if not all(b.checks.values()):
            c.execute(
                """UPDATE fv.try_visit SET stage='rejected',person=NULL,rendered=NULL,
                      person_digest=NULL,output_digest=NULL WHERE id=%s""",
                (b.id,),
            )
            return {"stage": "rejected"}
        row = c.execute(
            """UPDATE fv.try_visit SET stage=%s,
                input_reviewer=CASE WHEN stage='intake' THEN fv.actor_id() ELSE input_reviewer END,
                output_reviewer=CASE WHEN stage='review' THEN fv.actor_id() ELSE NULL END
                WHERE id=%s AND expires>clock_timestamp() RETURNING stage""",
            ("ready" if output else "approved", b.id),
        ).fetchone()
        require(row)
        return row
