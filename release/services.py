"""Separate store and paired-photo listeners. Never extend the guest allowlist."""

import json
import re
from urllib.parse import urlsplit

import gateway
import native
from native import checked

# Closed list, reviewed against the desk, outfits, guest and try-on contracts.
STORE = """
GET /v1/catalogue
GET /v2/desk/history
GET /v2/desk/overview
GET /v2/desk/report
GET /v2/desk/stock-version
GET /v2/device/active-fitting
GET /v2/devices
GET /v2/fittings/{id}/shortlist
GET /v2/imports/queue
GET /v2/imports/review
GET /v2/memberships
GET /v2/receiving/differences
GET /v2/sessions/current
GET /v2/setup/inbox
GET /v2/setup/offers
GET /v3/capabilities
GET /v3/stock/changes
GET /v3/stock/snapshot
GET /v3/fittings/{id}/handoffs/{id}
POST /v2/counter/action
POST /v2/counter/basket
POST /v2/counter/view
POST /v2/desk/change
POST /v2/devices/challenge
POST /v2/devices/enrol
POST /v2/devices/renew
POST /v2/devices/renew/challenge
POST /v2/devices/{id}/owner-logout
POST /v2/devices/{id}/revoke
POST /v2/fittings
POST /v2/fittings/{id}/activity
POST /v2/fittings/{id}/display-choice
POST /v2/fittings/{id}/finish
POST /v2/fittings/{id}/recommendations
POST /v2/fittings/{id}/revise
POST /v2/imports/action
POST /v2/imports/upload
POST /v2/receiving/action
POST /v2/receiving/detail
POST /v2/receiving/label
POST /v2/receiving/search
POST /v2/sessions/end
POST /v2/sessions/select-store
POST /v2/setup/accept
POST /v2/setup/cancel
POST /v2/setup/end-access
POST /v2/setup/invite
POST /v3/fittings/{id}/handoffs
POST /v3/reservations/{id}/decision
""".splitlines()[1:]
PAIRED = [
    "POST /v2/fittings/{id}/pair",
    "POST /try-on/review/next",
    "POST /try-on/review/decision",
]
OUTFITS = [
    "POST /v2/outfit-pairs/inspect",
    "POST /v2/outfit-pairs/publish",
    "POST /v2/fittings/{id}/outfit-recommendations",
]
PREVIEW = """
GET /try-on
GET /try-on/client.js
GET /try-on/original/{id}
POST /try-on/claim
POST /try-on/upload/{id}
POST /try-on/advance
POST /try-on/visible
POST /try-on/withdraw
""".splitlines()[1:]


def allowed(plan):
    items = STORE.copy()
    if plan["paired"]:
        items.extend(PAIRED)
    if plan["outfits"]:
        items.extend(OUTFITS)
    if "station" in plan:
        items.append("POST /v2/fittings/{id}/camera-recommendations")
        if plan["outfits"]:
            items.append("POST /v2/fittings/{id}/camera-outfit-recommendations")
    return items


def listener(name, port, origin, items, upstream):
    native.origin(origin)
    host = origin[8:]
    rows = []
    for item in items:
        method, path = item.split()
        expr = re.escape(path).replace(re.escape("{id}"), gateway.UUID)
        if method == "GET" and name == "store":
            expr += "([?].*)?"
        if path.startswith("/v2/counter/"):
            group = "counter"
        elif path == "/v2/imports/upload":
            group = "catalogue"
        elif path.startswith("/v2/imports/") and method == "POST":
            group = "import_action"
        else:
            group = "upload" if "/upload" in path else "small"
        rows.append(f'        "~^{method}:{expr}$" {group};')
        if name == "store" and path.startswith(
            (
                "/v2/memberships",
                "/v2/sessions/",
                "/v2/setup/",
                "/v2/desk/",
                "/v2/counter/",
                "/v2/receiving/",
                "/v2/imports/",
                "/v2/outfit-pairs/",
                "/v3/stock/",
            )
        ):
            rows.append(f'        "~^OPTIONS:{expr}$" desktop;')
    limit = 7000000 if name == "preview" else 5700000
    # Browser POST actions like withdraw may have a zero-length body.
    return (
        """
    map "$request_method:$request_uri" $@NAME@_route {
        default denied;
@ROWS@
    }
    map "$@NAME@_route:$request_method:$content_length" $@NAME@_length {
        default 0;
        "~^small:GET:(0)?$" 1;
        "~^desktop:OPTIONS:(0)?$" 1;
        "~^small:POST:[0-9]{1,5}$" 1;
        "~^upload:POST:[1-9][0-9]{0,6}$" 1;
        "~^catalogue:POST:[1-9][0-9]{0,6}$" 1;
        # Counter accepts 1..196608 and import actions 1..16000.
        "~^counter:POST:([1-9][0-9]{0,4}|1[0-8][0-9]{4}|19[0-5][0-9]{3}|196[0-5][0-9]{2}|19660[0-8])$" 1;
        "~^import_action:POST:([1-9][0-9]{0,3}|1[0-5][0-9]{3}|16000)$" 1;
    }
    server {
        listen @PORT@ ssl default_server;
        ssl_reject_handshake on;
        return 421;
    }
    server {
        listen @PORT@ ssl;
        server_name @HOST@;
        ssl_certificate /run/secrets/@NAME@_chain;
        ssl_certificate_key /run/secrets/@NAME@_key;
        if ($http_host != "@HOST@") { return 421; }
        if ($ssl_server_name != "@HOST@") { return 421; }
        if ($@NAME@_route = denied) { return 404; }
        if ($@NAME@_length = 0) { return 413; }
        if ($http_transfer_encoding != "") { return 413; }
        if ($http_content_encoding != "") { return 413; }
        add_header Strict-Transport-Security "max-age=31536000" always;
        add_header Cache-Control "no-store" always;
        add_header Referrer-Policy "no-referrer" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "DENY" always;
        client_max_body_size @LIMIT@;
        client_body_buffer_size 7m;
        location / {
            limit_conn_status 429;
            limit_conn clients 4;
            limit_conn total 8;
            limit_req_status 429;
            limit_req zone=reads burst=32 nodelay;
            limit_req zone=writes burst=16 nodelay;
            proxy_pass http://@UPSTREAM@;
            proxy_http_version 1.1;
            proxy_pass_request_headers off;
            proxy_set_header Host "@HOST@";
            proxy_set_header Connection close;
            proxy_set_header Content-Type $http_content_type;
            proxy_set_header Authorization $http_authorization;
            proxy_set_header Origin $http_origin;
            proxy_set_header Sec-Fetch-Site $http_sec_fetch_site;
            @HEADERS@
            proxy_hide_header Cache-Control;
            proxy_hide_header Set-Cookie;
            proxy_hide_header Server;
            proxy_hide_header X-Powered-By;
            proxy_pass_header Date;
            proxy_ignore_headers X-Accel-Redirect;
            proxy_redirect off;
            proxy_cache off;
            proxy_max_temp_file_size 0;
            proxy_request_buffering on;
            proxy_next_upstream off;
            proxy_connect_timeout 3s;
            proxy_send_timeout 10s;
            proxy_read_timeout 30s;
        }
    }
""".replace("@NAME@", name)
        .replace("@PORT@", str(port))
        .replace("@HOST@", host)
        .replace("@UPSTREAM@", upstream)
        .replace("@ROWS@", "\n".join(rows))
        .replace("@LIMIT@", str(limit))
        .replace(
            "@HEADERS@",
            "proxy_set_header X-Preview-Consent $http_x_preview_consent;"
            if name == "preview"
            else """proxy_set_header Idempotency-Key $http_idempotency_key;
            proxy_set_header Access-Control-Request-Method $http_access_control_request_method;
            proxy_set_header Access-Control-Request-Headers $http_access_control_request_headers;""",
        )
    )


def render(plan, customer, upstream):
    if not plan or "services" not in plan:
        return ""
    spec = plan["services"]
    checked(
        urlsplit(customer).hostname
        not in (plan["api"][8:], spec.get("preview", "")[8:], plan["identity"][8:]),
        "Dedicated origins required",
    )
    body = listener("store", 8444, plan["api"], allowed(plan), upstream)
    if plan["paired"]:
        body += listener("preview", 8445, spec["preview"], PREVIEW, upstream)
    return body


DIRECTORY = "/run/fv-station"
RIG = DIRECTORY + "/rig.json"

# Only selected public feature settings and a success marker leave the container.
PREFLIGHT = """
import hashlib, os, pathlib, sys
env=os.environ
def need(ok):
    if not ok: raise ValueError("Runtime profile mismatch")
digest,preview,image,outfits,survey,identity=sys.argv[1:]
need('FV_TRIAL_STATION' not in env and 'FV_DEPTH_SOCKET' not in env)
need((env.get('FV_TRY_ON')=='1')==bool(preview))
need((env.get('FV_OUTFIT_RANKING')=='1')==(outfits=='1'))
need(env.get('FV_STAFF_DESKTOP')=='1')
from fashion_api.staff import configure
issuer=configure(env)
need(issuer is not None and issuer.issuer==identity+'/auth/v1')
if preview:
    need(env.get('FV_TRY_ORIGIN')==preview and env.get('FV_TRY_IMAGE_SHA256')==image)
if digest:
    from fashion_api import registered
    path='/run/fv-station/rig.json'
    need(env.get('FV_DEPTH_RIG')==path)
    need(hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()==digest)
    need(env.get('FV_RIG_SHA256')==digest and env.get('FV_STATION_SURVEY')==survey)
    registered.installed(path,expected=digest)
    a,b=[registered._endpoint('/run/fv-station/'+n+'.sock') for n in ('front','back')]
    need(a!=b)
else:
    need('FV_DEPTH_RIG' not in env)
print("verified")
"""


def verify(driver, container, route, plan):
    station = plan.get("station", {})
    if station:
        mounts = json.loads(
            driver.docker("inspect", "--format", "{{json .Mounts}}", container)
        )
        checked(
            len(mounts) == 1
            and mounts[0].get("Type") == "volume"
            and mounts[0].get("Name") == "fv-station-" + station["rigSha256"]
            and mounts[0].get("Destination") == DIRECTORY
            and mounts[0].get("RW") is False
            and mounts[0].get("Driver") == "local",
            "Unexpected station mount",
        )
    result = driver.docker(
        "exec",
        container,
        "python",
        "-B",
        "-c",
        PREFLIGHT,
        station.get("rigSha256", ""),
        plan["services"].get("preview", ""),
        route.state["image"],
        "1" if plan["outfits"] else "0",
        station.get("survey", ""),
        plan["identity"],
    )
    checked(result == "verified", "Service preflight failed")
