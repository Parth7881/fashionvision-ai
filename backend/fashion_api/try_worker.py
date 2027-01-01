"""Browser-driven dispatch. No database locks held across external I/O."""

from hashlib import sha256

from .access import transaction
from .try_sessions import choose, deliver, fresh, require, viewer
from .try_vault import approved, garment


def reject(c, t):
    c.execute(
        """UPDATE fv.try_visit SET stage='rejected',person=NULL,rendered=NULL,
              person_digest=NULL,output_digest=NULL WHERE id=%s""",
        (t["id"],),
    )
    c.execute(
        """UPDATE fv.preview_job SET state='blocked',binding=NULL,external_id=NULL
              WHERE request_key=%s""",
        (t["id"],),
    )
    return {"stage": "rejected"}


def advance(db, runtime, token):
    with viewer(db, token) as (c, t):
        stage = t["stage"]
        if stage == "connected":
            # Keep the response bounded. Only the eligible original is returned.
            return {
                "stage": stage,
                "looks": [
                    {
                        "look": str(look),
                        "brand": item.brand,
                        "colour": item.colour,
                        "code": item.display_code,
                    }
                    for look, item, _ in choose(c, t)
                ],
            }
        if stage == "ready":
            return deliver(c, t, runtime)
        if stage not in ("approved", "rendering"):
            return {"stage": stage}
        _, _, asset = choose(c, t)[0]
        submit = stage == "approved"
        key = t["id"]
        if not submit:
            job = c.execute(
                """SELECT external_id,binding,due<=clock_timestamp() AS due_now,deadline>clock_timestamp() AS live
                     FROM fv.preview_job WHERE request_key=%s FOR UPDATE""",
                (key,),
            ).fetchone()
            if not job or not job["live"]:
                return reject(c, t)
            if not job["due_now"]:
                return {"stage": "rendering"}
            if not job["external_id"]:
                return reject(c, t)
        engine, grant = approved(runtime, t, asset)
        if submit:
            ok = c.execute(
                """INSERT INTO fv.preview_job(fitting_id,revision,display_version,look_id,request_key,binding,state,deadline)
                VALUES (%s,%s,%s,%s,%s,%s,'queued',least(%s,clock_timestamp()+interval '60 seconds'))
                ON CONFLICT DO NOTHING RETURNING request_key""",
                (
                    t["fitting_id"],
                    t["revision"],
                    t["display_version"],
                    t["look_id"],
                    key,
                    grant.fingerprint(),
                    grant.expires,
                ),
            ).fetchone()
            if not ok:
                return reject(c, t)
        elif job["binding"] != grant.fingerprint():
            return reject(c, t)
        fresh(c, t)
        lease = c.execute(
            """UPDATE fv.preview_job SET state=%s,fence=fence+1,due=clock_timestamp()+interval '15 seconds'
            WHERE request_key=%s AND deadline>clock_timestamp() RETURNING ticket,fence,dispatch_until,deadline""",
            ("unknown" if submit else "poll", key),
        ).fetchone()
        if not lease or not lease["ticket"]:
            return reject(c, t)
        c.execute(
            "UPDATE fv.try_visit SET stage='rendering',expires=%s WHERE id=%s",
            (lease["deadline"], key),
        )
    raw = None
    ext = None
    try:
        if submit:

            def recheck():
                # Encoding takes time. Withdrawal during that window wins.
                with viewer(db, token) as (check, current):
                    require(
                        current["id"] == key
                        and current["stage"] == "rendering"
                        and current["person_digest"] == t["person_digest"]
                        and current["asset_digest"] == t["asset_digest"]
                    )
                    choose(check, current)

            ext = engine.submit(grant, lease["dispatch_until"], before_send=recheck)
            with transaction(db) as c:
                ok = c.execute(
                    "SELECT fv.acknowledge_preview(%s,%s) AS ok",
                    (lease["ticket"], sha256(ext.encode("ascii")).digest()),
                ).fetchone()["ok"]
            outcome = "poll" if ok else "blocked"
        else:
            ext = job["external_id"]
            outcome, raw = engine.quarantine(grant, ext)
    except (ValueError, TypeError, AttributeError, OSError, LookupError):
        outcome = "blocked"
    with viewer(db, token) as (c, t):
        require(t["stage"] == "rendering" and key == t["id"])
        choose(c, t)
        row = c.execute(
            """SELECT FROM fv.preview_job WHERE request_key=%s AND fence=%s AND binding=%s
                AND due>clock_timestamp() AND deadline>clock_timestamp() FOR UPDATE""",
            (key, lease["fence"], grant.fingerprint()),
        ).fetchone()
        require(row is not None)
        if outcome == "blocked":
            return reject(c, t)
        c.execute(
            """UPDATE fv.preview_job SET state='poll',external_id=%s,due=clock_timestamp()+interval '1 second'
              WHERE request_key=%s""",
            (ext, key),
        )
        if outcome == "review":
            blob = runtime.seal(f"result/{t['store_id']}/{key}", raw)
            c.execute(
                """UPDATE fv.try_visit SET stage='review',rendered=%s,output_digest=%s WHERE id=%s""",
                (blob, sha256(raw).digest(), key),
            )
            return {"stage": "review"}
        return {"stage": "rendering"}


def original(db, runtime, token, look):
    with viewer(db, token) as (c, t):
        require(t["stage"] == "connected")
        _, _, a = choose(c, t, look)[0]
        return garment(runtime, t, a)
