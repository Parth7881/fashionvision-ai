"""Isolated supplier reader. Reads bytes only. No service or database imports."""

import base64
import csv
import io
import json
import re
import sys
import zipfile

FIELDS = ["supplier_key", "display_code", "brand", "style_id", "collection", "category", "garment_type", "colour", "size_label", "size_system", "size_market", "basis", "dimension", "landmark", "source_unit", "source_value"]
VERSION = "supplier-1"
MAX_LINES = 200


class Refused(Exception):
    pass


def cell(value):
    s = "" if value is None else str(value)
    if (
        len(s) > 128
        or not s.isprintable()
        or s.lstrip().startswith(("=", "+", "@", "-"))
    ):
        raise Refused("unsafe_cell")
    return s


def table(rows, label):
    header = None
    for n, row in enumerate(rows, 1):
        if n > MAX_LINES + 1:
            raise Refused("too_many_rows")
        if not any(x is not None and str(x).strip() for x in row):
            continue
        cells = [cell(x) for x in row]
        if header is None:
            header = [x.strip().lower() for x in cells]
            if len(set(header)) != len(header) or set(header) != set(FIELDS):
                raise Refused("header_mismatch")
            continue
        if len(cells) != len(header):
            raise Refused("row_width")
        yield {
            "location": f"{label} · row {n}",
            "fields": dict(zip(header, cells, strict=True)),
            "excerpt": "",
            "preview": None,
        }


def sheet(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        if (
            len(infos) > 150
            or sum(x.file_size for x in infos) > 12_000_000
            or len({i.filename for i in infos}) != len(infos)
        ):
            raise Refused("workbook_limit")
        from defusedxml.ElementTree import fromstring

        for entry in infos:
            name = entry.filename.lower()
            if not name.endswith((".xml", ".rels")) or any(
                k in name
                for k in (
                    "externallinks",
                    "connections",
                    "macrosheet",
                    "activex",
                    "embeddings",
                )
            ):
                raise Refused("unsafe_workbook")
            root = fromstring(z.read(entry))
            for node in root.iter():
                if (
                    node.tag.split("}")[-1] in ("f", "mergeCell", "definedName")
                    or node.get("TargetMode") == "External"
                    or node.get("hidden") in ("1", "true")
                ):
                    raise Refused("unsafe_workbook")
    import openpyxl

    book = openpyxl.load_workbook(
        io.BytesIO(data), read_only=True, data_only=False, keep_links=False
    )
    try:
        if len(book.sheetnames) != 1 or book.active.sheet_state != "visible":
            raise Refused("single_sheet_required")
        ws = book.active
        ws.reset_dimensions()

        def values():
            for row in ws.rows:
                if len(row) > len(FIELDS) or any(
                    c.data_type in ("f", "e", "d", "b") for c in row
                ):
                    raise Refused("unsafe_cell")
                yield [c.value for c in row] + [None] * (len(FIELDS) - len(row))

        yield from table(values(), cell(ws.title))
    finally:
        book.close()


def recognize(image):
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR

    reader = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    result, _ = reader(np.asarray(image.convert("RGB")), use_cls=False)
    if not result:
        raise Refused("text_unreadable")
    return "\n".join(x[1] for x in result)


def document(text, image, location):
    method = "text"
    if not text.strip():
        if image is None:
            raise Refused("text_unreadable")
        text = recognize(image)
        method = "OCR"
    excerpt = "".join(x if x.isprintable() or x == "\n" else " " for x in text).strip()
    if not excerpt or len(excerpt) > 4096:
        raise Refused("page_limit")
    fields = dict.fromkeys(FIELDS, "")
    found = set()
    for line in excerpt.splitlines():
        match = re.fullmatch(r"([\w ]{1,32})\s*[:=]\s*(.+)", line.strip())
        if match:
            k = match[1].strip().lower().replace(" ", "_")
            if k in fields:
                if k in found:
                    raise Refused("ambiguous_page")
                found.add(k)
                fields[k] = cell(match[2])
    preview = None
    if image is not None:
        image.thumbnail((1200, 1400))
        output = io.BytesIO()
        image.convert("RGB").save(output, format="JPEG", quality=80)
        preview = base64.b64encode(output.getvalue()).decode("ascii")
    return {
        "location": location + " · " + method,
        "fields": fields,
        "excerpt": excerpt,
        "preview": preview,
    }


def read(kind, data):
    if kind == "csv":
        csv.field_size_limit(256)
        yield from table(
            csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True),
            "CSV",
        )
    elif kind == "xlsx":
        yield from sheet(data)
    elif kind == "pdf":
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if len(pdf.pages) > 12:
                raise Refused("page_limit")
            for index, page in enumerate(pdf.pages, 1):
                if not (0 < page.width <= 1500 and 0 < page.height <= 1800):
                    raise Refused("page_limit")
                text = page.extract_text() or ""
                image = page.to_image(resolution=120).original
                yield document(text, image, f"PDF · page {index}")
    elif kind in ("png", "jpg", "jpeg"):
        from PIL import Image, ImageOps

        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as im:
            if (
                im.width * im.height > 10_000_000
                or getattr(im, "n_frames", 1) != 1
                or im.format != ("PNG" if kind == "png" else "JPEG")
            ):
                raise Refused("image_limit")
            yield document("", ImageOps.exif_transpose(im), "Image 1")
    else:
        raise Refused("format")


def parse(kind, data):
    result = []
    budget = 0
    for row in read(kind, data):
        budget += len(json.dumps(row))
        if budget > 5_000_000 or len(result) >= MAX_LINES:
            raise Refused("batch_limit")
        result.append(row)
    if not result:
        raise Refused("no_rows")
    return result


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
        resource.setrlimit(resource.RLIMIT_AS, (2048 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    if len(sys.argv) > 2:
        sys.path.insert(0, sys.argv[2])
    try:
        payload = {"rows": parse(sys.argv[1], sys.stdin.buffer.read(4194305))}
    except Refused as e:
        payload = {"error": str(e)}
    except ImportError:
        payload = {"error": "reader_unavailable"}
    except Exception:  # noqa: BLE001 - process boundary, never disclose supplier text
        payload = {"error": "invalid_document"}
    print(json.dumps(payload, ensure_ascii=True))
