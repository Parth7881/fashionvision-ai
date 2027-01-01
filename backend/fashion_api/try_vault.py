"""Private media keys stay server-side. No client paths, digests or URLs."""

import re
import secrets
from dataclasses import dataclass, field
from hashlib import sha256

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .access import Failure
from .preview_assets import Asset, Key, admit
from .preview_engine import Engine, Grant, Scope
from .preview_media import clean_png
from .preview_transport import FashnTransport


@dataclass(frozen=True)
class Runtime:
    origin: str
    cipher: AESGCM = field(repr=False)
    transport: FashnTransport = field(repr=False)
    image_digest: str

    @property
    def build(self):
        if not re.fullmatch("[0-9a-f]{64}", self.image_digest) or not int(
            self.image_digest, 16
        ):
            raise ValueError("Expected immutable API image digest")
        return sha256((self.image_digest + "|" + self.origin).encode()).hexdigest()

    def seal(self, context, raw):
        nonce = secrets.token_bytes(12)
        return nonce + self.cipher.encrypt(nonce, raw, context.encode())

    def open(self, context, blob, fingerprint):
        try:
            raw = self.cipher.decrypt(blob[:12], blob[12:], context.encode())
        except (InvalidTag, ValueError, TypeError):
            raise Failure(409, "preview_unavailable") from None
        if sha256(raw).digest() != fingerprint:
            raise Failure(409, "preview_unavailable")
        return raw


def configure(env):
    origin = env["FV_TRY_ORIGIN"]
    key = bytes.fromhex(env["FV_TRY_KEY"])
    limit = int(env["FV_TRY_MAX"])
    if (
        not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", origin)
        or len(key) != 32
        or key == bytes(32)
        or key == bytes.fromhex(env["FV_HANDOFF_KEY"])
        or limit <= 0
        or env.get("FV_TRY_PROFILE") != "tryon-v1.6"
    ):
        raise ValueError("Invalid preview configuration")
    runtime = Runtime(
        origin,
        AESGCM(key),
        FashnTransport(env["FV_TRY_PROVIDER_TOKEN"], max_submissions=limit),
        env["FV_TRY_IMAGE_SHA256"],
    )
    _ = runtime.build
    return runtime


def asset_key(store, variant, revision, colour):
    return f"tee/{store}/{variant}/{revision}/{colour}"


def asset_info(store, variant, revision, colour, fingerprint):
    return Asset(
        Key(str(store), str(variant), colour, str(revision)),
        fingerprint.hex(),
        "short_sleeve_tee",
        "flat_front",
        True,
        True,
        True,
        True,
        True,
    )


def publish(c, cipher, store, variant, revision, evidence, until, raw):
    """Owner-side ingestion of one independently reviewed, rights-cleared flat lay."""
    colour = c.execute(
        """SELECT colour FROM fv.edition WHERE store_id=%s AND variant_id=%s AND revision=%s
        AND garment_type='shirt' AND published_at IS NOT NULL AND retired_at IS NULL FOR SHARE""",
        (store, variant, revision),
    ).fetchone()
    if not colour:
        raise ValueError("Inactive edition")
    colour = colour[0]
    clean = clean_png(raw)
    digest = sha256(clean).digest()
    asset = asset_info(store, variant, revision, colour, digest)
    if admit(asset.key, asset, clean) != "eligible":
        raise ValueError("Unsupported garment")
    nonce = secrets.token_bytes(12)
    sealed = nonce + cipher.encrypt(
        nonce, clean, asset_key(store, variant, revision, colour).encode()
    )
    c.execute(
        """INSERT INTO fv.try_asset(store_id,variant_id,revision,colour,digest,sealed,evidence,valid_until)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (store, variant, revision, colour, digest, sealed, evidence, until),
    )


def garment(runtime, t, a):
    return runtime.open(
        asset_key(t["store_id"], a["variant_id"], a["revision"], a["colour"]),
        a["sealed"],
        a["digest"],
    )


def person(runtime, t):
    return runtime.open(
        f"person/{t['store_id']}/{t['id']}", t["person"], t["person_digest"]
    )


def candidate(runtime, t):
    return runtime.open(
        f"result/{t['store_id']}/{t['id']}", t["rendered"], t["output_digest"]
    )


def approved(runtime, t, a):
    s = Scope(
        t["store_id"],
        t["fitting_id"],
        t["revision"],
        t["display_version"],
        t["look_id"],
        t["variant_id"],
        t["edition"],
        a["colour"],
    )
    g = Grant(
        s,
        t["id"],
        min(t["expires"], a["valid_until"]),
        asset_info(s.store, s.variant, s.edition, s.colour, a["digest"]),
        garment(runtime, t, a),
        person(runtime, t),
        t["consent_at"] is not None,
        t["input_reviewer"] is not None,
        True,
    )
    engine = Engine(lambda scope: g, None, runtime.transport)
    if not engine.approved(s):
        raise Failure(409, "preview_unavailable")
    return engine, g
