"""In-memory normalization for the supervised preview. No file/URL resolution."""

from io import BytesIO

from PIL import Image, ImageOps

from .preview_assets import decode

PNG = b"\x89PNG\r\n\x1a\n"
MAX_INPUT = 7_000_000
MAX_RESULT = 4_499_982  # base64 with data URI prefix must fit 6,000,000 chars


def _encode(image, limit):
    # Never forward the original container. Drop trailing data, text, EXIF,
    # arbitrary private chunks and encoder-specific metadata, even on RGB PNG.
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    out = BytesIO()
    clean.save(out, format="PNG", compress_level=3)
    if out.tell() > limit:
        raise ValueError("Preview image too large")
    return out.getvalue()


def prepare_still(raw: bytes) -> bytes:
    """Trusted intake only. Prepare *before* approval and grant fingerprinting."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_INPUT:
        raise ValueError("Invalid preview image")
    try:
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG")) as im:
            w, h = im.size
            if (
                im.mode != "RGB"
                or min(w, h) < 256
                or max(w, h) > 4096
                or w * h > 6_000_000
                or getattr(im, "n_frames", 1) != 1
                or "transparency" in im.info
                or "icc_profile" in im.info
            ):
                raise ValueError("Unsupported preview image")
            im.verify()
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG")) as im:
            if im.getexif().get(274, 1) not in range(1, 9):
                raise ValueError("Invalid orientation")
            return _encode(ImageOps.exif_transpose(im), MAX_INPUT)
    except (
        ValueError,
        TypeError,
        OSError,
        SyntaxError,
        Image.DecompressionBombError,
        RuntimeError,
    ):
        raise ValueError("Invalid preview image") from None


def clean_png(raw: bytes) -> bytes:
    """Only normalized RGB inputs. Repack the exact reviewed pixels."""
    if type(raw) is not bytes or not raw.startswith(PNG):
        raise ValueError("Expected preview PNG")
    rgb = decode(raw)
    if rgb is None:
        raise ValueError("Invalid preview PNG")
    return _encode(Image.fromarray(rgb), MAX_INPUT)


def result_png(rgb) -> bytes:
    return _encode(Image.fromarray(rgb), MAX_RESULT)
