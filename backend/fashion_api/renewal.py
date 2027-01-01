"""Short device grants renewed by the same installation key, never extended.

The phone proves possession of its enrolled keystore key over a server-derived
challenge bound to the bearer being replaced. Rotation is atomic: the old
bearer dies as the new one is born, and the absolute deadline stamped at
enrolment is never moved. A staff credential is neither held nor required.
"""

import hmac
from base64 import b64encode, urlsafe_b64encode
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Annotated

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, Depends

from . import contracts as types
from . import staff
from .access import Bearer, Failure, Key, digest, transaction
from .enrolment import (
    Base64Key,
    Base64Signature,
    Challenge,
    DeviceGrant,
    _canonical_key,
    _decoded,
)

CHALLENGE_DOMAIN = b"fashion-vision/device-renewal-challenge/v1"
TOKEN_DOMAIN = b"fashion-vision/device-renewal-session/v1"
MAX_CHALLENGE = timedelta(minutes=2)
MAX_DEVICE = timedelta(minutes=15)


class RenewalKey(types.Model):
    public_key: Base64Key


class RenewalProof(RenewalKey):
    signature: Base64Signature


def _rejected():
    # One generic answer for every failed proof, with nothing echoed back.
    return Failure(401, "invalid_token")


def derive(issuer, domain, old_digest, key_hash, request_key):
    """Keyed material bound to the replaced bearer, the key and the retry.

    The bearer digest alone fixes the device and its branch, so no identifier
    from the request body could widen what this proof authorises.
    """
    mac = hmac.new(issuer.token_key, domain, sha256)
    for part in (
        issuer.issuer.encode("utf-8"),
        old_digest,
        key_hash,
        request_key.bytes,
    ):
        mac.update(len(part).to_bytes(4, "big") + part)
    return mac.digest()


def routes(database, issuer, responses):
    router = APIRouter(prefix="/v2/devices/renew", responses=responses)

    def presented(auth: Bearer) -> bytes:
        """Hash the device bearer only; the database decides what it is worth."""
        if issuer is None:
            raise Failure(503, "service_unavailable", True)
        if auth is None or not auth.credentials:
            raise Failure(401, "authentication_required")
        return digest(auth.credentials)

    Presented = Annotated[bytes, Depends(presented)]

    @router.post("/challenge")
    def open_challenge(body: RenewalKey, old: Presented, key: Key) -> Challenge:
        """Opaque bytes for the enrolled key to sign with SHA256withECDSA."""
        _, key_hash = _canonical_key(body.public_key)
        ends = datetime.now(staff.UTC) + MAX_CHALLENGE
        with transaction(database) as c:
            row = (
                staff.device_bootstrap(c)
                .execute(
                    "SELECT * FROM fv.open_device_renewal(%s,%s,%s,%s)",
                    (old, key_hash, key, ends),
                )
                .fetchone()
            )
            proof = derive(issuer, CHALLENGE_DOMAIN, old, key_hash, key)
            return Challenge(
                challenge=b64encode(proof).decode("ascii"),
                expires_at=row["attempt_expires"],
            )

    @router.post("")
    def renew(body: RenewalProof, old: Presented, key: Key) -> DeviceGrant:
        """Spend one live device bearer for its successor. Never an extension."""
        public_key, key_hash = _canonical_key(body.public_key)
        proof = derive(issuer, CHALLENGE_DOMAIN, old, key_hash, key)
        try:
            public_key.verify(
                _decoded(body.signature), proof, ec.ECDSA(hashes.SHA256())
            )
        except (InvalidSignature, ValueError):
            raise _rejected() from None
        ends = datetime.now(staff.UTC) + MAX_DEVICE
        # Derived from the attempt, not from the signature, so any fresh valid
        # signature recovers the same successor without comparing ECDSA bytes.
        token = (
            urlsafe_b64encode(derive(issuer, TOKEN_DOMAIN, old, key_hash, key))
            .decode("ascii")
            .rstrip("=")
        )
        with transaction(database) as c:
            row = (
                staff.device_bootstrap(c)
                .execute(
                    "SELECT * FROM fv.redeem_device_renewal(%s,%s,%s,%s,%s)",
                    (old, key_hash, key, digest(token), ends),
                )
                .fetchone()
            )
            return DeviceGrant(
                access_token=token,
                device_id=row["renewed_device"],
                store_id=row["renewed_store"],
                expires_at=row["device_expires"],
            )

    return router
