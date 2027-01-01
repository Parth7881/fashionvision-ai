"""Offline admission of reviewed, contrasting short-sleeve flat lays."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class Key:
    store: str
    item: str
    variant: str
    revision: str


@dataclass(frozen=True)
class Asset:
    """Trusted catalogue snapshot only. Never derive these fields from the client."""

    key: Key
    digest: str
    category: str
    view: str
    listed: bool
    stock: bool
    rights: bool
    reviewed: bool
    unobstructed: bool


def decode(raw):
    """Restricted prepared PNG/JPEG inputs. Reject non-normalized media."""
    if type(raw) is not bytes or not 0 < len(raw) <= 7_000_000:
        return None
    try:
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG")) as im:
            w, h = im.size
            if (
                not 256 <= min(w, h)
                or w * h > 6_000_000
                or max(w, h) > 4096
                or im.mode != "RGB"
                or getattr(im, "n_frames", 1) != 1
                or any(
                    k in im.info for k in ("icc_profile", "exif", "transparency", "xmp")
                )
            ):
                return None
            im.verify()
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG")) as im:
            return np.asarray(im.convert("RGB"))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def flat_screen(rgb):
    """Conservative shape screen for dark on white only, never proves a SKU."""
    if rgb is None:
        return "invalid_media"
    h, w = rgb.shape[:2]
    mask = (rgb.min(axis=2) < 190).astype(np.uint8)
    pad = max(1, min(h, w) // 100)
    if any(
        a.mean() > 0.005
        for a in (mask[:pad], mask[-pad:], mask[:, :pad], mask[:, -pad:])
    ):
        return "edge_or_background"
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    large = [k for k in range(1, count) if stats[k, 4] > 0.01 * h * w]
    if len(large) != 1:
        return "ambiguous"
    k = large[0]
    x, y, bw, bh, area = stats[k]
    if not 0.20 <= area / (w * h) <= 0.85 or not 0.50 <= bh / h or not 0.45 <= bw / w:
        return "framing"
    m = labels[y : y + bh, x : x + bw] == k
    # Both sleeves must extend beyond the lower torso.
    torso = m[int(0.55 * bh) : int(0.92 * bh)]
    left = np.argmax(torso, axis=1)
    right = np.argmax(torso[:, ::-1], axis=1)
    if min(np.median(left), np.median(right)) < 0.075 * bw:
        return "sleeves_unclear"
    shoulder = m[int(0.12 * bh) : int(0.48 * bh)]
    margin = max(1, int(0.08 * bw))
    if min(shoulder[:, :margin].mean(), shoulder[:, -margin:].mean()) < 0.06:
        return "sleeves_unclear"
    core = m[int(0.2 * bh) : int(0.96 * bh), int(0.32 * bw) : int(0.68 * bw)]
    if core.mean() < 0.94 or np.min(core.mean(axis=1)) < 0.65:
        return "obstruction"
    return "plausible"


def admit(selected, asset, raw):
    if (
        not isinstance(asset, Asset)
        or not isinstance(selected, Key)
        or asset.key != selected
        or not all(
            type(v) is str and v.strip()
            for v in (
                selected.store,
                selected.item,
                selected.variant,
                selected.revision,
            )
        )
    ):
        return "selection_mismatch"
    if not all(
        x is True
        for x in (
            asset.listed,
            asset.stock,
            asset.rights,
            asset.reviewed,
            asset.unobstructed,
        )
    ):
        return "not_approved"
    if asset.category != "short_sleeve_tee" or asset.view != "flat_front":
        return "unsupported"
    if type(raw) is not bytes or not 0 < len(raw) <= 7_000_000:
        return "invalid_media"
    if sha256(raw).hexdigest() != asset.digest:
        return "asset_mismatch"
    result = flat_screen(decode(raw))
    return "eligible" if result == "plausible" else result
