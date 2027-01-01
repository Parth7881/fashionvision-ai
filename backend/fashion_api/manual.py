"""Device-only v2 manual fitting. No media or handoff routes in this slice."""

from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import Field, StrictBool

from . import camera, fittings, pairings
from . import contracts as t
from .access import Bearer, Failure, Key, digest, transaction


class DisplayChoice(t.Current):
    display_version: int = Field(strict=True, ge=0, le=2147483647)
    show_on_device: StrictBool


class DisplayResult(DisplayChoice):
    fitting_id: UUID


class Active(t.Fitting):
    display_version: int
    idle_expires_at: datetime
    expires_at: datetime


class DeviceState(t.Model):
    active: Active | None


class RankSummary(t.Ranked):
    revision: t.Revision
    look_count: int = Field(ge=0, le=10)
    empty_reason: str | None


class Displayed(t.Shortlist):
    revision: t.Revision
    display_version: int


@contextmanager
def device(database, auth):
    # transaction() already holds this device's advisory lock. Use database
    # time after waiting for that lock. No read or HTTP retry renews activity.
    with transaction(database, auth, ("device",)) as c:
        c.execute("SET LOCAL fv.fitting_api = '2'")
        c.execute(
            """SELECT fv.finish_fitting(id,revision) FROM fv.fitting
               WHERE last_activity_at + interval '2 minutes' <= clock_timestamp()
                  OR started_at + interval '15 minutes' <= clock_timestamp()"""
        )
        yield c


def active(c):
    row = c.execute(
        """SELECT id AS fitting_id,revision,display_version,
               least(last_activity_at + interval '2 minutes',
                     started_at + interval '15 minutes') AS idle_expires_at,
               started_at + interval '15 minutes' AS expires_at FROM fv.fitting"""
    ).fetchone()
    return Active(**row) if row else None


def touch(c, fid):
    c.execute(
        "UPDATE fv.fitting SET last_activity_at=clock_timestamp() WHERE id=%s", (fid,)
    )


class Command:
    """Bind an operation key to one payload and its resulting state, never a cached grant."""

    def __init__(self, c, operation, fid, key, body):
        self.c = c
        self.fid = fid
        self.key = key
        self.operation = operation
        self.fingerprint = digest(body.model_dump_json())
        self.prior = c.execute(
            """SELECT fitting_id,fingerprint,revision,display_version FROM fv.fitting_command
               WHERE operation=%s AND request_key=%s""",
            (operation, key),
        ).fetchone()
        if self.prior and self.prior["fingerprint"] is None:
            # An expired rank key remains spent. Return the same error for
            # every payload, without comparing a former shopper's inputs.
            if self.prior["fitting_id"] == fid:
                fittings.current(c, fid)  # closed visits still return 404
                if self.prior["revision"] == body.revision:
                    raise Failure(409, "stale_revision")
            raise Failure(409, "request_key_reused")
        if self.prior and (
            self.prior["fitting_id"] != fid
            or self.prior["fingerprint"] != self.fingerprint
        ):
            raise Failure(409, "request_key_reused")

    def current(self, expected):
        row = fittings.current(self.c, self.fid)
        revision = self.prior["revision"] if self.prior else expected
        if row["revision"] != revision:
            raise Failure(409, "stale_revision")
        if (
            self.operation == "display"
            and self.prior
            and (self.prior["display_version"] != row["display_version"])
        ):
            raise Failure(409, "stale_display")
        return row

    def record(self, revision, version=0):
        self.c.execute(
            """INSERT INTO fv.fitting_command
            (fitting_id,operation,request_key,fingerprint,revision,display_version)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (self.fid, self.operation, self.key, self.fingerprint, revision, version),
        )


def routes(database, responses, camera_station=None, *, outfits=False):
    api = APIRouter(prefix="/v2", responses=responses, tags=["Manual fitting"])

    @api.get("/device/active-fitting")
    def recover(auth: Bearer) -> DeviceState:
        with device(database, auth) as c:
            return DeviceState(active=active(c))

    @api.post("/fittings")
    def begin(body: t.Selection, auth: Bearer, key: Key) -> Active:
        with device(database, auth) as c:
            fittings.start(c, key, body)
            return active(c)

    @api.post("/fittings/{fitting_id}/revise")
    def revise(fitting_id: UUID, body: t.Change, auth: Bearer, key: Key) -> Active:
        with device(database, auth) as c:
            cmd = Command(c, "revise", fitting_id, key, body)
            cmd.current(body.revision)
            if not cmd.prior:
                revision = fittings.revise(c, fitting_id, body)
                cmd.record(revision)
            return active(c)

    @api.post("/fittings/{fitting_id}/activity")
    def activity(fitting_id: UUID, body: t.Current, auth: Bearer, key: Key) -> Active:
        with device(database, auth) as c:
            cmd = Command(c, "activity", fitting_id, key, body)
            cmd.current(body.revision)
            if not cmd.prior:
                touch(c, fitting_id)
                cmd.record(body.revision)
            return active(c)

    @api.post("/fittings/{fitting_id}/recommendations")
    def recommend(
        fitting_id: UUID, body: t.Analysis, auth: Bearer, key: Key
    ) -> RankSummary:
        body.observations.sort(key=lambda item: item.dimension)
        return rank_visit(fitting_id, body, auth, key)

    @api.post("/fittings/{fitting_id}/camera-recommendations")
    def camera_recommend(
        fitting_id: UUID,
        body: camera.CameraAnalysis | camera.DepthAnalysis,
        auth: Bearer,
        key: Key,
    ) -> RankSummary:
        return rank_visit(fitting_id, body, auth, key)

    if outfits:

        @api.post("/fittings/{fitting_id}/outfit-recommendations")
        def recommend_outfit(
            fitting_id: UUID, body: pairings.OutfitAnalysis, auth: Bearer, key: Key
        ) -> RankSummary:
            body.observations.sort(key=lambda item: item.dimension)
            return rank_visit(fitting_id, body, auth, key)

        @api.post("/fittings/{fitting_id}/camera-outfit-recommendations")
        def recommend_camera_outfit(
            fitting_id: UUID,
            body: pairings.CameraOutfitAnalysis | pairings.DepthOutfitAnalysis,
            auth: Bearer,
            key: Key,
        ) -> RankSummary:
            return rank_visit(fitting_id, body, auth, key)

    def rank_visit(fitting_id, body, auth, key):
        with device(database, auth) as c:
            cmd = Command(c, "rank", fitting_id, key, body)
            cmd.current(body.revision)
            result = fittings.rank(c, fitting_id, body, camera_station=camera_station)
            # Read just the summary from the immutable snapshot. Replaying a
            # rank cannot grant display, rerank silently or extend the lease.
            summary = c.execute(
                """SELECT jsonb_array_length(presentation->'looks') AS look_count,
                          presentation->>'reason' AS empty_reason
                     FROM fv.shortlist WHERE id=%s""",
                (result.shortlist_id,),
            ).fetchone()
            if not cmd.prior:
                cmd.record(body.revision)
            return RankSummary(**result.model_dump(), revision=body.revision, **summary)

    @api.post("/fittings/{fitting_id}/display-choice")
    def choose(
        fitting_id: UUID, body: DisplayChoice, auth: Bearer, key: Key
    ) -> DisplayResult:
        with device(database, auth) as c:
            cmd = Command(c, "display", fitting_id, key, body)
            row = cmd.current(body.revision)
            if not cmd.prior:
                if not c.execute(
                    """SELECT 1 FROM fv.shortlist WHERE fitting_id=%s AND revision=%s
                       AND jsonb_array_length(presentation->'looks')>0""",
                    (fitting_id, body.revision),
                ).fetchone():
                    raise Failure(409, "no_displayable_looks")
                row = c.execute(
                    """UPDATE fv.fitting SET show_on_device=%s,display_version=display_version+1,
                              last_activity_at=clock_timestamp()
                       WHERE id=%s AND revision=%s AND display_version=%s
                       RETURNING show_on_device, display_version""",
                    (
                        body.show_on_device,
                        fitting_id,
                        body.revision,
                        body.display_version,
                    ),
                ).fetchone()
                if not row:
                    raise Failure(409, "stale_display")
                cmd.record(body.revision, row["display_version"])
            return DisplayResult(
                fitting_id=fitting_id,
                revision=body.revision,
                display_version=row["display_version"],
                show_on_device=row["show_on_device"],
            )

    @api.get("/fittings/{fitting_id}/shortlist")
    def shortlist(
        fitting_id: UUID,
        auth: Bearer,
        revision: int = Query(ge=1, le=2147483647),
        display_version: int = Query(ge=0, le=2147483647),
    ) -> Displayed:
        with device(database, auth) as c:
            row = fittings.current(c, fitting_id, revision)
            if display_version != row["display_version"]:
                raise Failure(409, "stale_display")
            if not row["show_on_device"]:
                raise Failure(403, "display_not_allowed")
            details = fittings.read_shortlist(c, fitting_id)
            return Displayed(
                **details.model_dump(),
                revision=revision,
                display_version=display_version,
            )

    @api.post("/fittings/{fitting_id}/finish", status_code=204)
    def finish(fitting_id: UUID, body: t.Current, auth: Bearer, key: Key):
        with device(database, auth) as c:
            cmd = Command(c, "finish", fitting_id, key, body)
            if not cmd.prior:
                fittings.finish(c, fitting_id, body.revision)
                cmd.record(body.revision)

    return api
