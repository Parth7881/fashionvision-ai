"""Render a narrow, first-hop guest HTTPS listener from non-secret settings."""

import argparse
import re
from pathlib import Path

IMAGE = "nginx@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce"
UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
GUEST = {
    "GET /claim": "page",
    "GET /visits/{visit_id}": "page",
    "GET /guest.js": "page",
    "GET /guest.css": "page",
    "GET /v3/guest/status": "read",
    "GET /v3/guest/visit": "read",
    "POST /v3/guest/reservations": "reserve",
}
ACCOUNT = {
    "GET /account": "page",
    "GET /account/access": "page",
    "GET /account/visits/{visit_id}": "page",
    "GET /v3/account/session": "read",
    "GET /v3/account/visits": "read",
    "GET /v3/account/visits/{visit_id}": "read",
    "GET /v3/account/visits/{visit_id}/deletions/{operation}": "read",
    "POST /v3/account/code": "code",
    "POST /v3/account/verify": "verify",
    "POST /v3/account/disable-auto-save": "write",
    "POST /v3/account/logout": "write",
    "POST /v3/account/visits/{visit_id}/edit": "write",
    "POST /v3/account/visits/{visit_id}/delete": "write",
    "POST /v3/reservations/{reservation_id}/save": "write",
}


def policy(accounts):
    lines = []
    for entry, group in (GUEST | (ACCOUNT if accounts else {})).items():
        method, path = entry.split()
        path = re.sub(r"\{[a-z_]+\}", UUID, path.replace(".", "[.]"))
        suffix = "([?].*)?" if group == "read" else ""
        lines.append(f'        "~^{method}:{path}{suffix}$" {group};')
    return "\n".join(lines)


def render(origin, mode, *, test_port=None):
    if mode not in {"guest", "account"}:
        raise ValueError("Choose guest or account explicitly")
    match = re.fullmatch(r"https://([a-z0-9.-]{1,112})(?::([1-9][0-9]{0,4}))?", origin)
    if (
        not match
        or not re.search("[a-z]", match[1].split(".")[-1])
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in match[1].split(".")
        )
        or (match[2] and (int(match[2]) > 65535 or match[2] == "443"))
    ):
        raise ValueError("Expected canonical HTTPS origin")
    upstream = "api:8080 resolve"
    if test_port is not None:
        if match[1] != "localhost" or not 0 < test_port <= 65535:
            raise ValueError("Local rehearsal only")
        upstream = f"host.docker.internal:{int(test_port)}"
    return (
        Path(__file__)
        .with_name("gateway.conf.in")
        .read_text(encoding="ascii")
        .replace("@HOST@", match[1])
        .replace("@AUTHORITY@", origin[8:])
        .replace("@UPSTREAM@", upstream)
        .replace("@POLICY@", policy(mode == "account"))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", required=True)
    parser.add_argument("--mode", choices=["guest", "account"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = render(args.origin, args.mode)
    with args.output.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(config)
