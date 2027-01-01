"""One-use pairing, per-device locking and exact live stock resolution."""

import secrets
from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256

import cv2

from . import fittings, manual
from .access import Failure, digest, transaction
from .try_vault import candidate


def require(value):
    if not value:
        raise Failure(409, "preview_unavailable")


def encode(raw):
    return b64encode(raw).decode("ascii")


def qr(url):
    matrix = cv2.QRCodeEncoder_create().encode(url)
    matrix = cv2.copyMakeBorder(matrix, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    matrix = cv2.resize(matrix, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    ok, png = cv2.imencode(".png", matrix)
    if not ok:
        return None
    image = cv2.imdecode(png, cv2.IMREAD_GRAYSCALE)
    if image is None or cv2.QRCodeDetector().detectAndDecode(image)[0] != url:
        return None
    return encode(png.tobytes())


def pairing_code(origin):
    # Different payloads produce different masks. Never issue an unreadable secret.
    for _ in range(4):
        code = secrets.token_hex(32)
        try:
            png = qr(origin + "/try-on#" + code)
        except cv2.error:
            png = None
        if png:
            return code, png
    raise Failure(409, "preview_unavailable")


def fresh(c, t):
    require(
        c.execute(
            """SELECT 1 FROM fv.fitting WHERE id=%s AND revision=%s AND display_version=%s
        AND show_on_device=%s AND last_activity_at+interval '2 minutes'>clock_timestamp()
        AND started_at+interval '15 minutes'>clock_timestamp() AND fv.render_enabled()
        AND %s>clock_timestamp() AND fv.active_device()""",
            (
                t["fitting_id"],
                t["revision"],
                t["display_version"],
                t["shared"],
                t["expires"],
            ),
        ).fetchone()
    )


def choose(c, t, look=None):
    looks = fittings.read_shortlist(c, t["fitting_id"]).looks
    choices = []
    for look_row in looks:
        if (look and look_row.look_id != look) or (
            t["look_id"] and look_row.look_id != t["look_id"]
        ):
            continue
        items = [
            p
            for p in look_row.items
            if p.available and p.role == "requested" and p.garment_type == "shirt"
        ]
        if len(items) != 1:
            continue
        item = items[0]
        a = c.execute(
            """SELECT * FROM fv.try_asset WHERE store_id=%s AND variant_id=%s AND revision=%s
            AND colour=%s AND withdrawn_at IS NULL AND valid_until>clock_timestamp()""",
            (t["store_id"], item.variant_id, item.revision, item.colour),
        ).fetchone()
        if not a:
            continue
        if t.get("variant_id") and (item.variant_id, item.revision, a["digest"]) != (
            t["variant_id"],
            t["edition"],
            t["asset_digest"],
        ):
            continue
        choices.append((look_row.look_id, item, a))
    require(choices)
    return choices


@contextmanager
def viewer(db, token, *, claim=False, closing=False):
    require(token and len(token) == 64)
    h = digest(token)
    with transaction(db) as c:
        ref = c.execute("SELECT * FROM fv.try_lookup(%s,%s)", (h, claim)).fetchone()
        require(ref)
        c.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (str(ref["did"]),)
        )
        c.execute(
            """SELECT set_config('fv.store_id',%s,true),set_config('fv.actor_id',%s,true),
          set_config('fv.kind','device',true),set_config('fv.fitting_api','2',true),set_config('fv.paired','yes',true)""",
            (str(ref["sid"]), str(ref["did"])),
        )
        t = c.execute(
            "SELECT * FROM fv.try_visit WHERE id=%s FOR UPDATE", (ref["visit"],)
        ).fetchone()
        require(t and t["code" if claim else "viewer"] == h)
        if not closing:
            fresh(c, t)
        yield c, t


def remove(c, t):
    c.execute("DELETE FROM fv.try_visit WHERE id=%s", (t["id"],))


def deliver(c, t, runtime):
    require(t["stage"] == "ready" and t["output_reviewer"])
    choose(c, t, t["look_id"])
    data = candidate(runtime, t)
    fresh(c, t)
    return {"stage": "ready", "png": encode(data)}


def device_action(db, runtime, auth, fid, key, b):
    with manual.device(db, auth) as c:
        f = fittings.current(c, fid, b.revision)
        require(
            f["display_version"] == b.display_version
            and f["show_on_device"] == bool(b.look_id)
        )
        t = c.execute(
            "SELECT * FROM fv.try_visit WHERE fitting_id=%s FOR UPDATE", (fid,)
        ).fetchone()
        if b.action == "open":
            if t:
                require(
                    c.execute(
                        "SELECT %s<=clock_timestamp() AS expired", (t["expires"],)
                    ).fetchone()["expired"]
                )
                remove(c, t)
            code, png = pairing_code(runtime.origin)
            t = c.execute(
                """INSERT INTO fv.try_visit(id,fitting_id,revision,display_version,shared,look_id,code,expires)
              VALUES (%s,%s,%s,%s,%s,%s,%s,least(clock_timestamp()+interval '45 seconds',%s+interval '2 minutes',%s+interval '15 minutes')) RETURNING *""",
                (
                    key,
                    fid,
                    b.revision,
                    b.display_version,
                    bool(b.look_id),
                    b.look_id,
                    digest(code),
                    f["last_activity_at"],
                    f["started_at"],
                ),
            ).fetchone()
            fresh(c, t)
            choose(c, t)
            return {"stage": "issued", "qr": png}
        if b.action == "close":
            if t and t["id"] == key:
                remove(c, t)
            return {"stage": "closed"}
        require(t and t["id"] == key and (not t["shared"] or t["look_id"] == b.look_id))
        fresh(c, t)
        if b.action == "confirm":
            require(t["stage"] == "matched" and b.match == t["match_code"])
            c.execute(
                "UPDATE fv.try_visit SET stage='connected',match_code=NULL WHERE id=%s",
                (key,),
            )
            return {"stage": "connected"}
        if t["stage"] == "matched":
            return {"stage": "matched", "match": t["match_code"]}
        if t["stage"] == "issued":
            return {"stage": "issued"}
        if not t["shared"]:
            return {"stage": "connected"}
        if t["stage"] == "ready":
            return deliver(c, t, runtime)
        return {"stage": t["stage"]}


def claim(db, code):
    with viewer(db, code, claim=True) as (c, t):
        require(t["stage"] == "issued")
        token = secrets.token_hex(32)
        match = f"{secrets.randbelow(1000000):06}"
        c.execute(
            """UPDATE fv.try_visit SET code=NULL,viewer=%s,stage='matched',match_code=%s,
           expires=least(clock_timestamp()+interval '100 seconds',f.last_activity_at+interval '2 minutes',f.started_at+interval '15 minutes')
           FROM fv.fitting f WHERE fv.try_visit.fitting_id=f.id AND fv.try_visit.id=%s""",
            (digest(token), match, t["id"]),
        )
        return {"token": token, "match": match, "shared": t["shared"]}


def intake(c, t, runtime, look, shared, clean):
    require(t["stage"] == "connected" and t["shared"] == shared)
    _, item, a = choose(c, t, look)[0]
    blob = runtime.seal(f"person/{t['store_id']}/{t['id']}", clean)
    fresh(c, t)
    c.execute(
        """UPDATE fv.try_visit SET stage='intake',look_id=%s,person=%s,person_digest=%s,
         variant_id=%s,edition=%s,asset_digest=%s,consent_at=clock_timestamp() WHERE id=%s""",
        (
            look,
            blob,
            sha256(clean).digest(),
            item.variant_id,
            item.revision,
            a["digest"],
            t["id"],
        ),
    )
    return {"stage": "intake"}
