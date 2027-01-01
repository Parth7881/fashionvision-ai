import os
from uuid import UUID

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.conninfo import conninfo_to_dict
from starlette.exceptions import HTTPException

from . import contracts as types
from . import enrolment, fittings, manual, renewal, sharing, staff, station
from .access import Bearer, Failure, Key, link_sale, stock, transaction

STAFF = ("staff",)
DEVICE = ("device",)


def create_app(
    database,
    secret,
    staff_config=None,
    *,
    camera_station=None,
    preview_engine=None,
    try_on=None,
    outfits=False,
    staff_desktop=False,
    staff_setup=False,
    branch_desk=False,
    catalogue_import=False,
    receiving=False,
    counter=False,
    outfit_reviews=False,
    guest_origin=None,
    customer_provider=None,
):
    if len(secret) < 32:
        raise ValueError(
            "A server-only handoff secret of at least 32 bytes is required"
        )
    app = FastAPI(
        title="Fashion Vision", version="1.5.0", docs_url=None, redoc_url=None
    )
    if outfit_reviews and not (outfits and staff_desktop):
        raise ValueError("Pair reviews require desktop and ranking")
    if staff_setup and not (staff_desktop and staff_config):
        raise ValueError("Staff setup requires desktop access and a staff issuer")
    if branch_desk and not staff_desktop:
        raise ValueError("Branch desk requires staff desktop")
    if counter and not branch_desk:
        raise ValueError("Checkout requires branch desk")
    if receiving and not catalogue_import:
        raise ValueError("Receiving requires catalogue review")
    if catalogue_import and not branch_desk:
        raise ValueError("Catalogue import requires branch desk")
    if staff_desktop:
        app.add_middleware(
            staff.DesktopOrigins,
            outfits=outfit_reviews,
            setup=staff_setup,
            desk=branch_desk,
            imports=catalogue_import,
            receiving=receiving,
            counter=counter,
        )
    api = APIRouter(
        prefix="/v1",
        responses={
            s: {"model": types.Problem} for s in (401, 403, 404, 409, 422, 500, 503)
        },
    )

    @app.middleware("http")
    async def private(request: Request, call_next):
        if (
            guest_origin
            and request.url.path.startswith("/v3/")
            and request.method == "POST"
        ):
            n = request.headers.get("content-length", "")
            if (
                not n.isascii()
                or not n.isdigit()
                or len(n) > 5
                or not 0 < int(n) <= 2048
                or request.headers.get("transfer-encoding")
                or request.headers.get("content-encoding")
            ):
                return JSONResponse(
                    {"code": "request_limit", "retryable": False},
                    status_code=413,
                    headers={"Cache-Control": "no-store"},
                )
        counter_post = counter and request.url.path.startswith("/v2/counter/")
        if request.method == "POST" and (
            counter_post
            or (catalogue_import and request.url.path.startswith("/v2/imports/"))
        ):
            cap = (
                196608
                if counter_post
                else (5700000 if request.url.path == "/v2/imports/upload" else 16000)
            )
            size = request.headers.get("content-length", "")
            if (
                not (
                    size.isascii()
                    and size.isdigit()
                    and len(size) <= 8
                    and 0 < int(size) <= cap
                )
                or request.headers.get("transfer-encoding")
                or request.headers.get("content-encoding")
            ):
                return JSONResponse(
                    status_code=413,
                    content={
                        "code": "request_limit" if counter_post else "file_limit",
                        "retryable": False,
                    },
                    headers={"Cache-Control": "no-store"},
                )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(Failure)
    async def problem(request, exc):
        return JSONResponse(
            status_code=exc.status,
            content={"code": exc.code, "retryable": exc.retryable},
            headers={"WWW-Authenticate": "Bearer"} if exc.status == 401 else None,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return await problem(request, Failure(422, "invalid_input"))

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return await problem(request, Failure(exc.status_code, "http_error"))

    @api.post("/stock/receipts")
    def receive(body: types.Receipt, auth: Bearer, key: Key) -> types.Received:
        with transaction(database, auth, STAFF) as c:
            if (
                receiving
                and not c.execute(
                    "SELECT 1 FROM fv.stock_operation WHERE store_id=fv.store_id() AND actor_id=fv.actor_id() AND operation='receive' AND request_key=%s",
                    (key,),
                ).fetchone()
            ):
                raise Failure(409, "edition_required")
            if not c.execute(
                "SELECT 1 FROM fv.variant WHERE id=%s", (body.variant_id,)
            ).fetchone():
                raise Failure(404, "resource_unavailable")
            op = stock(c, key, "receive", [body.piece_tag], body.variant_id)
            piece = c.execute(
                "SELECT piece_id FROM fv.stock_event WHERE operation_id=%s", (op["id"],)
            ).fetchone()
            return types.Received(
                piece_id=piece["piece_id"], stock_revision=op["stock_revision"]
            )

    def legacy_counter(c, op, key):
        if (
            counter
            and not c.execute(
                "SELECT 1 FROM fv.stock_operation WHERE store_id=fv.store_id() AND actor_id=fv.actor_id() AND operation=%s AND request_key=%s",
                (op, key),
            ).fetchone()
        ):
            raise Failure(409, "counter_required")

    @api.post("/sales")
    def checkout(body: types.Sale, auth: Bearer, key: Key) -> types.Sold:
        with transaction(database, auth, STAFF) as c:
            legacy_counter(c, "sale", key)
            op = stock(c, key, "sale", body.piece_tags)
            link_sale(c, op["id"], body.fitting_id)
            return types.Sold(
                sale_id=op["id"],
                sold_pieces=sorted(body.piece_tags),
                stock_revision=op["stock_revision"],
            )

    @api.post("/returns")
    def return_inspected(body: types.Return, auth: Bearer, key: Key) -> types.Restocked:
        with transaction(database, auth, STAFF) as c:
            legacy_counter(c, "return", key)
            op = stock(c, key, "return", body.piece_tags, sale=body.sale_id)
            return types.Restocked(
                return_id=op["id"],
                restocked_pieces=sorted(body.piece_tags),
                stock_revision=op["stock_revision"],
            )

    @api.get("/catalogue")
    def catalogue(auth: Bearer) -> types.Catalogue:
        with transaction(database, auth, STAFF + DEVICE) as c:
            rows = c.execute("""SELECT s.stock_revision,e.variant_id,e.revision,e.collection,e.category,
                e.brand,e.colour,e.garment_type,e.display_code,e.size_label,e.size_system,a.quantity
                FROM fv.store s LEFT JOIN fv.available a ON s.id=a.store_id
                LEFT JOIN fv.edition e USING(store_id,variant_id,revision)
                ORDER BY e.variant_id""").fetchall()
            return types.Catalogue(
                stock_revision=rows[0]["stock_revision"],
                items=[
                    {k: v for k, v in r.items() if k != "stock_revision"}
                    for r in rows
                    if r["variant_id"]
                ],
            )

    @api.post("/fittings")
    def begin(body: types.Selection, auth: Bearer, key: Key) -> types.Fitting:
        with transaction(database, auth, DEVICE) as c:
            return fittings.start(c, key, body)

    @api.post("/fittings/{fitting_id}/revise")
    def revise(fitting_id: UUID, body: types.Change, auth: Bearer) -> types.Fitting:
        with transaction(database, auth, DEVICE) as c:
            fittings.current(c, fitting_id, body.revision)
            return types.Fitting(
                fitting_id=fitting_id, revision=fittings.revise(c, fitting_id, body)
            )

    @api.post("/fittings/{fitting_id}/recommendations")
    def recommend(fitting_id: UUID, body: types.Analysis, auth: Bearer) -> types.Ranked:
        with transaction(database, auth, DEVICE) as c:
            return fittings.rank(c, fitting_id, body)

    @api.get("/fittings/{fitting_id}/shortlist")
    def shortlist(fitting_id: UUID, auth: Bearer) -> types.Shortlist:
        with transaction(database, auth, DEVICE) as c:
            return fittings.read_shortlist(c, fitting_id)

    @api.post("/fittings/{fitting_id}/finish", status_code=204)
    def finish(fitting_id: UUID, body: types.Current, auth: Bearer):
        with transaction(database, auth, DEVICE) as c:
            fittings.finish(c, fitting_id, body.revision)

    devices = APIRouter(prefix="/v2/devices", responses=api.responses)

    @devices.get("")
    def list_devices(auth: Bearer) -> types.DeviceDirectory:
        """Only a current store owner can read this branch's device status."""
        with transaction(database, auth, STAFF) as c:
            rows = c.execute("SELECT * FROM fv.list_devices()").fetchall()
            return types.DeviceDirectory(devices=rows)

    @devices.post("/{device_id}/revoke", status_code=204)
    def revoke_device(device_id: UUID, body: types.Empty, auth: Bearer, key: Key):
        """Owner only. End device access and cancel unsaved claims. Retry with the same key."""
        with transaction(database, auth, STAFF) as c:
            c.execute("SELECT fv.revoke_device(%s,%s)", (device_id, key))

    app.include_router(devices)
    from . import sync

    app.include_router(
        sync.capabilities(
            database,
            api.responses,
            outfits,
            preview_engine is not None,
            try_on is not None,
            "registered"
            if isinstance(camera_station, station.Station)
            and camera_station.require_registered
            else "trial"
            if camera_station is not None
            else "off",
            guest_origin is not None,
        )
    )
    if branch_desk:
        app.include_router(
            sync.stock_routes(database, api.responses, secret, catalogue_import)
        )
    if counter:
        from . import counter as sales

        app.include_router(sales.routes(database, api.responses))
    if receiving:
        from . import receiving as intake

        app.include_router(intake.routes(database, api.responses))
    if catalogue_import:
        from . import imports

        app.include_router(imports.routes(database, api.responses))
    if branch_desk:
        from . import desk

        app.include_router(
            desk.routes(database, api.responses, imports=catalogue_import)
        )
    app.include_router(enrolment.routes(database, staff_config, api.responses))
    app.include_router(renewal.routes(database, staff_config, api.responses))
    app.include_router(
        staff.routes(database, staff_config, secret, api.responses, setup=staff_setup)
    )
    if outfit_reviews:
        from . import pairings

        app.include_router(pairings.routes(database, api.responses))
    if customer_provider is not None and not guest_origin:
        raise ValueError("Customer accounts require the guest origin")
    if guest_origin is None:
        sharing.routes(api, database, secret)
    else:
        from . import guest

        app.include_router(
            guest.routes(
                database, secret, guest_origin, api.responses, customer_provider
            )
        )
    app.include_router(api)
    app.include_router(
        manual.routes(database, api.responses, camera_station, outfits=outfits)
    )
    if try_on is not None:
        if preview_engine is not None:
            raise ValueError("Choose one preview runtime")
        from .try_on import routes as try_routes

        app.include_router(try_routes(database, try_on, api.responses))
    if preview_engine is not None:
        from . import preview

        app.include_router(preview.routes(database, preview_engine, api.responses))
    from . import health

    health.install(app, database, bytes.fromhex(try_on.build) if try_on else None)
    return app


def from_environment():
    from . import customer

    provider = customer.configure(os.environ)
    runtime = None
    database = conninfo_to_dict(os.environ["FV_DATABASE_URL"])
    if "FV_GUEST_ORIGIN" in os.environ:
        from . import guest

        guest.check_release(database, accounts=provider is not None)
    if os.environ.get("FV_TRY_ON") == "1":
        from .try_on import check_release_schema
        from .try_vault import configure

        runtime = configure(os.environ)
        check_release_schema(database)
    return create_app(
        database,
        bytes.fromhex(os.environ["FV_HANDOFF_KEY"]),
        staff.configure(os.environ),
        camera_station=station.configure(os.environ),
        outfits=os.environ.get("FV_OUTFIT_RANKING") == "1",
        staff_desktop=os.environ.get("FV_STAFF_DESKTOP") == "1",
        staff_setup=os.environ.get("FV_STAFF_SETUP") == "1",
        branch_desk=os.environ.get("FV_BRANCH_DESK") == "1",
        catalogue_import=os.environ.get("FV_CATALOGUE_IMPORT") == "1",
        receiving=os.environ.get("FV_RECEIVING") == "1",
        counter=os.environ.get("FV_COUNTER") == "1",
        outfit_reviews=os.environ.get("FV_OUTFIT_REVIEWS") == "1",
        try_on=runtime,
        guest_origin=os.environ.get("FV_GUEST_ORIGIN"),
        customer_provider=provider,
    )
