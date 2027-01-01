"""Supervised USB debug pilot host: disposable cluster, loopback TLS, 4h cert.

    python -B mobile/tool/usb_pilot.py

FV_STAFF_URL    bare https Supabase origin (the real staff issuer)
FV_PILOT_OWNER  auth subject uuid of the one manually authorised owner

Nothing here touches cloud data, customer data or production config. The API
runs against a throwaway PostgreSQL cluster built by the backend test fixture
and listens on this laptop's loopback alone: local tools such as curl reach it
directly, the phone only through `adb reverse tcp:8843 tcp:8843`.
"""

import base64
import ipaddress
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / ".deps")]

import psycopg
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from fashion_api import staff
from fashion_api.main import create_app
from test_api import ApiChecks

UTC = timezone.utc  # noqa: UP017
HOST = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$")
TMP = ROOT / "tmp" / "fv171"
STOP = TMP / "stop_pilot"
PUBLIC = TMP / "public.b64"
PORT = 8843
MAX_JWKS = 64 * 1024
MAX_RUN = 60 * 60


def _origin(raw):
    """One exact bare https origin, no port, path, query, userinfo or literal."""
    url = urllib.parse.urlsplit(raw.strip())
    host = url.hostname or ""
    if (
        url.scheme != "https"
        or url.netloc != host
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or not HOST.match(host)
    ):
        raise SystemExit("FV_STAFF_URL must be a bare https origin, e.g. https://x.supabase.co")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return "https://" + host
    raise SystemExit("FV_STAFF_URL must name the issuer host, not an address")


def _owner(raw):
    try:
        return UUID(raw.strip())
    except ValueError:
        raise SystemExit("FV_PILOT_OWNER must be the owner's auth subject uuid") from None


def _jwk(origin):
    """Fetch the published signing keys and accept exactly one ES256 P-256 key."""
    request = urllib.request.Request(origin + "/auth/v1/.well-known/jwks.json")
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise SystemExit("The issuer did not publish a JWKS document")
        body = response.read(MAX_JWKS + 1)
    if len(body) > MAX_JWKS:
        raise SystemExit("The JWKS document is implausibly large")
    keys = json.loads(body.decode("utf-8")).get("keys")
    if not isinstance(keys, list):
        raise SystemExit("The JWKS document has no key list")
    usable = [
        k
        for k in keys
        if isinstance(k, dict)
        and k.get("kty") == "EC"
        and k.get("crv") == "P-256"
        and k.get("alg") == "ES256"
        and k.get("use") in (None, "sig")
        and isinstance(k.get("kid"), str)
        and k["kid"].split() == [k["kid"]]
    ]
    if len(usable) != 1:
        raise SystemExit(f"Expected one ES256 P-256 signing key, found {len(usable)}")
    return usable[0]


def _pem(jwk):
    def coordinate(name):
        raw = jwk.get(name)
        if not isinstance(raw, str):
            raise SystemExit("The signing key is missing a coordinate")
        value = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
        if len(value) != 32:
            raise SystemExit("The signing key is not a P-256 point")
        return int.from_bytes(value, "big")

    numbers = ec.EllipticCurvePublicNumbers(
        coordinate("x"), coordinate("y"), ec.SECP256R1()
    )
    return (
        numbers.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )


def _issuer(origin):
    """Build the live staff configuration through the production validator."""
    jwk = _jwk(origin)
    return staff.configure(
        {
            "FV_STAFF_ISSUER": origin + "/auth/v1",
            "FV_STAFF_JWT_KID": jwk["kid"],
            "FV_STAFF_JWT_PUBLIC_KEY": _pem(jwk),
            "FV_STAFF_TOKEN_KEY": secrets.token_bytes(32).hex(),
        }
    )


def _certificate(folder):
    """One ephemeral loopback certificate. The key never leaves this folder.

    The leaf is also its own anchor, so it carries basicConstraints CA with a
    zero path length: an isolated BoringSSL context has no other root to build
    a chain from.
    """
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(UTC)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "fv-usb-pilot")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(hours=4))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    public = certificate.public_bytes(serialization.Encoding.PEM)
    cert_path = folder / "cert.pem"
    cert_path.write_bytes(public)
    key_path = folder / "key.pem"
    descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    return cert_path, key_path, public


def _fixture(owner, issuer):
    """Disposable database with dummy stock and one bound owner, nothing else.

    Stock is received over the fixture's own application, because the pilot
    application that replaces it accepts staff tokens from the live issuer
    only. Every fixture session is then destroyed so no pre-made bearer can
    reach the phone or the pilot host.
    """
    case = ApiChecks("setUp")
    case.setUp()
    case.receive("top", case.shirt)
    case.receive("bottom", case.pant)
    account = uuid4()
    with psycopg.connect(**case.admin, autocommit=True) as c:
        c.execute("DELETE FROM fv.api_session")
        c.execute(
            "INSERT INTO fv.membership(store_id,account_id,staff_role) VALUES (%s,%s,'owner')",
            (case.shop, account),
        )
        c.execute(
            "INSERT INTO fv.staff_link(issuer,subject,account_id) VALUES (%s,%s,%s)",
            (issuer.issuer, owner, account),
        )
    case.pilot_owner = account
    case.tokens.clear()
    case.cookies.clear()
    case.app = create_app(case.db, secrets.token_bytes(32), issuer)
    return case


def _watch(server, deadline):
    while not server.should_exit:
        if time.monotonic() >= deadline or STOP.exists():
            server.should_exit = True
            return
        time.sleep(1)


def main():
    origin = _origin(os.environ.get("FV_STAFF_URL", ""))
    owner = _owner(os.environ.get("FV_PILOT_OWNER", ""))
    issuer = _issuer(origin)
    if issuer is None:
        raise SystemExit("The staff issuer configuration is incomplete")
    folder = Path(tempfile.mkdtemp(prefix="fv-usb-pilot-"))
    try:
        os.chmod(folder, 0o700)
        cert_path, key_path, public = _certificate(folder)
        TMP.mkdir(parents=True, exist_ok=True)
        PUBLIC.write_text(base64.b64encode(public).decode("ascii"), encoding="ascii")
        STOP.unlink(missing_ok=True)
        ApiChecks.setUpClass()
        case = _fixture(owner, issuer)
        app = case.app
        if os.environ.get("FV_USB_TRIAL") == "1":
            import usb_trial

            app = usb_trial.wrap(
                app, case.db, case.shop, case.pilot_owner, observer=case.admin
            )
            print(f"trial armed by {usb_trial.ARM}, evidence in {usb_trial.EVENTS}")
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=PORT,
                log_level="warning",
                access_log=False,
                proxy_headers=False,
                forwarded_allow_ips=[],
                ssl_certfile=str(cert_path),
                ssl_keyfile=str(key_path),
            )
        )
        threading.Thread(
            target=_watch, args=(server, time.monotonic() + MAX_RUN), daemon=True
        ).start()
        print(f"pilot https://127.0.0.1:{PORT} issuer {issuer.issuer} store {case.shop}")
        print(f"adb reverse tcp:{PORT} tcp:{PORT}; trust bytes in {PUBLIC}")
        print(f"stops after 60 minutes or when {STOP} appears")
        server.run()
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        STOP.unlink(missing_ok=True)
        ApiChecks.doClassCleanups()


if __name__ == "__main__":
    main()
