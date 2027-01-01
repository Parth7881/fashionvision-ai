"""Verify the frozen #759 snapshot offline, export study subsets and package it."""

import csv
import hashlib
import zipfile
from decimal import Decimal

from build import intake, jsonfile, reader, root, rows_to_csv
from fashion_api.contracts import Label
from fashion_api.fittings import candidates, trial_candidates


def read(name):
    with (root / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify():
    products = read("products.csv")
    rows = read("variants.csv")
    assert len(rows) == 3920 and len(products) == 441
    keys = {x["variant"] for x in rows}
    assert len(keys) == len(rows)
    assert len({p["sha256"] for p in products}) == 441
    assert len({p["source"] for p in products}) == 441
    for p in products:
        assert p["collection"] == "men" and p["colour"] and p["pattern"]
        assert len(p["sizes"].split(" | ")) >= 2
        assert (
            hashlib.sha256((root / p["photo"]).read_bytes()).hexdigest() == p["sha256"]
        )
        assert int(p["variant_count"]) == sum(x["style"] == p["style"] for x in rows)
    assert {
        x["variant"]
        for name in ("formal.csv", "western-casual.csv")
        for x in read(name)
    } == keys
    drafts = {}
    for file in (root / "import-review").glob("*.csv"):
        for x in reader.read("csv", file.read_bytes()):
            d = x["fields"]
            assert (
                d["supplier_key"] not in drafts
                and not intake.validate(d)[0]
                and d["basis"] in ("", "garment")
            )
            drafts[d["supplier_key"]] = d
    assert drafts.keys() == keys
    by_id = {x["variant"]: x for x in rows}
    assert by_id["V44742730416378"]["chart_chest_cm"] == "104.14"
    assert not by_id["V44742730416378"]["body_chest_cm"]
    trouser = by_id["V46184697200890"]
    assert trouser["body_waist_cm"] == "76.2" and trouser["garment_waist_cm"] == "81.28"
    assert by_id["V44742730416378"]["pattern"] == "solid"
    assert any(
        x["title"] == "Mandarin Collar Formal Shirt"
        and x["colour"] == "Light Grey"
        and x["pattern"] == "solid"
        for x in rows
    )
    for fit, body, garment in [("Slim", "101", "111"), ("Regular", "102", "112")]:
        x = next(
            r
            for r in rows
            if r["source"].endswith("/star-grey-shirt")
            and r["fit"] == fit
            and r["size"] == "M"
        )
        assert x["body_chest_cm"] == body and x["garment_chest_cm"] == garment
    assert all(
        not x["body_chest_cm"] and not x["body_waist_cm"]
        for x in rows
        if x["evidence"] in ("nominal", "label", "chart", "garment")
    )
    points = [x for x in rows if x["evidence"] == "body"]
    assert len(points) == 911
    rows_to_csv(root / "body-reference.csv", points)
    rows_to_csv(
        root / "occasion-review.csv",
        [x for x in products if x["occasion_review"] == "True"],
    )
    # Exercise actual application code with a published point and zero inferred tolerance.
    negative = 0
    for x in points:
        dim = {"shirt": "chest", "trousers": "waist"}.get(x["kind"])
        if not dim:
            continue
        val = x["body_" + dim + "_cm"]
        amount = Decimal(val)
        r = dict(
            drafts[x["variant"]],
            variant_id=x["variant"],
            min_cm=amount,
            max_cm=amount,
            source_ref=x["source"],
            source_value=val,
            source_unit="cm",
            dimension=dim,
            basis="body",
        )
        result = trial_candidates([r], dim, amount, "cm", error_mm=Decimal(10))
        assert result[x["kind"]][0][1:] == ("fit_unconfirmed", "measurement_uncertain")
        negative += 1
    assert negative == 546
    sizes = [
        dict(d, variant_id=k)
        for k, d in drafts.items()
        if d["style_id"] == trouser["style"]
    ]
    label = Label(
        dimension="waist", source="label", size_label="30", size_system="numeric"
    )
    hit = candidates(sizes, {"waist": label})["trousers"][0]
    assert hit[0]["variant_id"] == trouser["variant"] and hit[1] == "label_match"
    assert not candidates(
        sizes, {"waist": label.model_copy(update={"size_label": "99"})}
    )
    report = {
        "unique_product_files": len(products),
        "distinct_variant_ids": len(keys),
        "validated_review_rows": len(drafts),
        "body_points": len(points),
        "single_point_uncertainty_refusals": negative,
        "exact_label_positive": 1,
        "absent_label_rejection": 1,
        "stock_created": 0,
    }
    jsonfile("verification.json", report)
    print(report)
    if not (root / "README.md").exists():
        return
    archive = root.parent / "FashionVision-Mens-759.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                assert f.suffix in {
                    ".csv",
                    ".json",
                    ".jpg",
                    ".webp",
                    ".png",
                    ".html",
                    ".md",
                }
                z.write(f, f.relative_to(root))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert {p["photo"] for p in products} == {
            q for q in z.namelist() if q.startswith("photos/")
        }
        print(len(z.namelist()), archive.stat().st_size)


if __name__ == "__main__":
    verify()
