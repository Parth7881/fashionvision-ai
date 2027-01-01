"""Android installation key enrolment for one store phone.

A provider token alone grants nothing here. Only a server-checked ECDSA
signature over the server's own challenge turns an owner's intent into a
short, device-kind bearer. Nothing private is returned to the phone.
"""

import hmac
from base64 import b64decode, b64encode, urlsafe_b64encode
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PublicFormat,
    load_der_public_key,
)
from fastapi import APIRouter, Depends
from pydantic import StringConstraints

from . import contracts as types
from . import staff
from .access import Bearer, Failure, Key, digest, transaction

CHALLENGE_DOMAIN = b"fashion-vision/device-challenge/v1"
TOKEN_DOMAIN = b"fashion-vision/device-session/v1"
MAX_CHALLENGE = timedelta(minutes=2)
MAX_DEVICE = timedelta(minutes=15)

# A P-256 SubjectPublicKeyInfo is 91 bytes; a DER ECDSA signature at most 72.
Base64Key = Annotated[
    str,
    StringConstraints(min_length=88, max_length=256, pattern=r"^[A-Za-z0-9+/]+={0,2}$"),
]
Base64Signature = Annotated[
    str,
    StringConstraints(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9+/]+={0,2}$"),
]


class KeyProof(types.Model):
    store_id: UUID
    public_key: Base64Key


class SignedProof(KeyProof):
    signature: Base64Signature


class Challenge(types.Model):
    challenge: str
    expires_at: datetime


class DeviceGrant(types.Model):
    access_token: str
    token_type: str = "bearer"
    device_id: UUID
    store_id: UUID
    expires_at: datetime


class OwnerLogout(types.Model):
    store_id: UUID


class LogoutReceipt(types.Model):
    store_id: UUID
    device_id: UUID
    revoked: bool = True


def _rejected():
    # One generic answer for every failed proof, with nothing echoed back.
    return Failure(401, "invalid_token")


def _decoded(encoded):
    """Standard Base64 in its single canonical encoding, or nothing."""
    try:
        raw = b64decode(encoded, validate=True)
    except ValueError:
        raise Failure(422, "invalid_input") from None
    if b64encode(raw).decode("ascii") != encoded:
        raise Failure(422, "invalid_input")
    return raw


def _canonical_key(encoded):
    """Accept one EC NIST P-256 X.509 SubjectPublicKeyInfo and hash it."""
    raw = _decoded(encoded)
    if len(raw) != 91:
        raise Failure(422, "invalid_input")
    try:
        key = load_der_public_key(raw)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise Failure(422, "invalid_input") from None
    if (
        not isinstance(key, ec.EllipticCurvePublicKey)
        or not isinstance(key.curve, ec.SECP256R1)
        or key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo) != raw
    ):
        raise Failure(422, "invalid_input")
    return key, sha256(raw).digest()


def derive(issuer, domain, who, store_id, key_hash, request_key):
    """Keyed, domain-separated material bound to every authority in play."""
    mac = hmac.new(issuer.token_key, domain, sha256)
    for part in (
        issuer.issuer.encode("utf-8"),
        who.subject.bytes,
        who.session.bytes,
        store_id.bytes,
        key_hash,
        request_key.bytes,
    ):
        mac.update(len(part).to_bytes(4, "big") + part)
    return mac.digest()


def routes(database, issuer, responses):
    router = APIRouter(prefix="/v2/devices", responses=responses)

    def signed_in(auth: Bearer) -> staff.Identity:
        if issuer is None:
            raise Failure(503, "service_unavailable", True)
        return staff.verify(issuer, auth)

    Verified = Annotated[staff.Identity, Depends(signed_in)]

    @router.post("/challenge")
    def open_challenge(body: KeyProof, who: Verified, key: Key) -> Challenge:
        """Owner only. Opaque bytes for the phone to sign with SHA256withECDSA."""
        _, key_hash = _canonical_key(body.public_key)
        now = datetime.now(staff.UTC)
        ends = min(who.expires_at, now + MAX_CHALLENGE)
        if ends <= now:
            raise _rejected()
        with transaction(database) as c:
            row = (
                staff.bootstrap(c, issuer, who)
                .execute(
                    "SELECT * FROM fv.open_device_enrolment(%s,%s,%s,%s,%s,%s,%s)",
                    (
                        issuer.issuer,
                        who.subject,
                        who.session,
                        body.store_id,
                        key_hash,
                        key,
                        ends,
                    ),
                )
                .fetchone()
            )
            proof = derive(issuer, CHALLENGE_DOMAIN, who, body.store_id, key_hash, key)
            return Challenge(
                challenge=b64encode(proof).decode("ascii"),
                expires_at=row["attempt_expires"],
            )

    @router.post("/enrol")
    def enrol(body: SignedProof, who: Verified, key: Key) -> DeviceGrant:
        """Redeem one signed challenge for one restricted device bearer."""
        public_key, key_hash = _canonical_key(body.public_key)
        proof = derive(issuer, CHALLENGE_DOMAIN, who, body.store_id, key_hash, key)
        try:
            public_key.verify(
                _decoded(body.signature), proof, ec.ECDSA(hashes.SHA256())
            )
        except (InvalidSignature, ValueError):
            raise _rejected() from None
        now = datetime.now(staff.UTC)
        ends = min(who.expires_at, now + MAX_DEVICE)
        if ends <= now:
            raise _rejected()
        token = (
            urlsafe_b64encode(
                derive(issuer, TOKEN_DOMAIN, who, body.store_id, key_hash, key)
            )
            .decode("ascii")
            .rstrip("=")
        )
        with transaction(database) as c:
            row = (
                staff.bootstrap(c, issuer, who)
                .execute(
                    "SELECT * FROM fv.enrol_device(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        issuer.issuer,
                        who.subject,
                        who.session,
                        body.store_id,
                        key_hash,
                        key,
                        digest(token),
                        ends,
                        who.expires_at,
                    ),
                )
                .fetchone()
            )
            return DeviceGrant(
                access_token=token,
                device_id=row["enrolled_device"],
                store_id=body.store_id,
                expires_at=row["device_expires"],
            )

    @router.post("/{device_id}/owner-logout")
    def owner_logout(
        device_id: UUID, body: OwnerLogout, who: Verified, key: Key
    ) -> LogoutReceipt:
        """Owner only. Ends one enrolled phone; no grant or secret comes back."""
        with transaction(database) as c:
            staff.bootstrap(c, issuer, who).execute(
                "SELECT fv.owner_logout(%s,%s,%s,%s,%s)",
                (issuer.issuer, who.subject, body.store_id, device_id, key),
            )
        return LogoutReceipt(store_id=body.store_id, device_id=device_id)

    return router
