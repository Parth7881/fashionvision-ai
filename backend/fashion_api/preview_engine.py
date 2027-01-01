"""Optional supervised provider boundary. No URL, media or approval from HTTP callers."""

import base64
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from uuid import UUID

import numpy as np

from .preview_assets import Asset, Key, admit, decode
from .preview_media import clean_png, result_png
from .preview_shapes import V16, request_shapes

UTC = timezone.utc  # noqa: UP017 - deployed Python 3.10 has no datetime.UTC


@dataclass(frozen=True)
class Scope:
    store: UUID
    fitting: UUID
    revision: int
    display: int
    look: UUID
    variant: UUID
    edition: int
    colour: str


@dataclass(frozen=True)
class Grant:
    scope: Scope
    epoch: UUID
    expires: datetime
    asset: Asset
    garment: bytes = field(repr=False)
    still: bytes = field(repr=False)
    consent: bool = False
    approved_person: bool = False
    processing_allowed: bool = False

    def fingerprint(self):
        return sha256(
            b"|".join(
                (
                    str(self.epoch).encode(),
                    self.asset.digest.encode(),
                    sha256(self.still).digest(),
                    V16.encode(),
                    b"balanced-1-tee-rgb-v2",
                )
            )
        ).digest()


@dataclass(frozen=True)
class Review:
    scope: Scope
    binding: bytes
    digest: bytes
    identity: bool
    garment: bool
    colour: bool
    structure: bool
    print_scale: bool
    background: bool


class Engine:
    """Callbacks must be server-owned. Resolve and review are local snapshot reads.
    Transport must enforce origin, bounded replies, timeouts and no automatic retries.
    No external transport is installed by default.
    """

    def __init__(self, resolve: Callable, review: Callable, transport: Callable):
        self.resolve = resolve
        self.review = review
        self.transport = transport

    def approved(self, scope):
        grant = self.resolve(scope)
        if (
            not isinstance(grant, Grant)
            or grant.scope != scope
            or grant.expires <= datetime.now(UTC)
        ):
            return None
        if not all(
            v is True
            for v in (grant.consent, grant.approved_person, grant.processing_allowed)
        ):
            return None
        key = Key(
            str(scope.store), str(scope.variant), scope.colour, str(scope.edition)
        )
        if (
            admit(key, grant.asset, grant.garment) != "eligible"
            or grant.garment == grant.still
            or decode(grant.still) is None
        ):
            return None
        if not all(
            x.startswith(b"\x89PNG\r\n\x1a\n") for x in (grant.still, grant.garment)
        ):
            return None
        return grant

    def submit(self, grant, dispatch_until, *, before_send=None):
        still = clean_png(grant.still)
        garment = clean_png(grant.garment)
        if still == garment:
            raise ValueError("Identical preview inputs")
        payload = request_shapes(still, garment)[V16]
        if before_send is not None:
            before_send()
        if min(grant.expires, dispatch_until) <= datetime.now(UTC):
            raise ValueError("expired")
        response = self.transport("POST", "/v1/run", payload)
        if response.get("error") or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,128}", response["id"]
        ):
            raise ValueError("unknown submission")
        return response["id"]

    def quarantine(self, grant, external_id):
        """Return sanitized candidate pixels to a trusted review queue only."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", external_id):
            return "blocked", None
        reply = self.transport("GET", "/v1/status/" + external_id, None)
        if reply.get("id") != external_id or reply.get("error"):
            return "blocked", None
        if reply.get("status") in ("starting", "in_queue", "processing"):
            return "poll", None
        output = reply.get("output")
        if (
            reply.get("status") != "completed"
            or type(output) is not list
            or len(output) != 1
        ):
            return "blocked", None
        uri = output[0]
        prefix = "data:image/png;base64,"
        if (
            not isinstance(uri, str)
            or not uri.startswith(prefix)
            or len(uri) > 6_000_000
        ):
            return "blocked", None
        raw = base64.b64decode(uri[len(prefix) :], validate=True)
        if raw in (grant.still, grant.garment) or not raw.startswith(
            b"\x89PNG\r\n\x1a\n"
        ):
            return "blocked", None
        image = decode(raw)
        source = decode(grant.still)
        if (
            image is None
            or source is None
            or np.array_equal(image, source)
            or np.array_equal(image, decode(grant.garment))
            or abs(
                image.shape[0] * source.shape[1] / (image.shape[1] * source.shape[0])
                - 1
            )
            > 0.05
        ):
            return "blocked", None
        # No unreviewed bytes cross the device boundary. A positive review
        # must be independent of the renderer and bound to this exact pair.
        return "review", result_png(image)

    def poll(self, grant, external_id):
        state, raw = self.quarantine(grant, external_id)
        if state != "review":
            return state, None
        digest = sha256(raw).digest()
        review = self.review(grant.scope, grant.fingerprint(), digest, raw)
        if not isinstance(review, Review) or (
            review.scope,
            review.binding,
            review.digest,
        ) != (grant.scope, grant.fingerprint(), digest):
            return "blocked", None
        if not all(
            v is True
            for v in (
                review.identity,
                review.garment,
                review.colour,
                review.structure,
                review.print_scale,
                review.background,
            )
        ):
            return "blocked", None
        return "ready", base64.b64encode(raw).decode("ascii")
