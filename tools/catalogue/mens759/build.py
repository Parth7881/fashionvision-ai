"""Build the local, non-stock study pack from separately acquired public listings."""

import csv
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from collect import Image, Selector, cache, hosts, imgurl, pageurl, root

sys.path[:0] = ["backend", "backend/.deps"]
from fashion_api import imports as intake
from fashion_api import supplier_reader as reader

hosts.append("www.andamen.com")
brands = {
    0: "The Savile Row Company",
    1: "Dennis Lingo",
    2: "Indian Terrain",
    4: "Dennison",
    6: "Snitch",
    7: "Andamen",
}
bottom = {"chinos", "cargo", "trousers", "jeans", "jogger", "shorts"}


def tidy(s):
    return " ".join(str(s or "").split())


def first(s, expr):
    m = re.search(r"\b(?:" + expr + r")\b", s, re.IGNORECASE)
    return m[0].lower() if m else ""


def rows_to_csv(path, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "@", "-"))
                        else v
                    )
                    for k, v in row.items()
                }
            )


def jsonfile(name, payload):
    (root / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf8"
    )


def options(p, v):
    return {
        o["name"].lower(): tidy(v["option" + str(o["position"])]) for o in p["options"]
    }


def details(i, p):
    v = options(p, p["variants"][0])
    title = tidy(p["title"])
    col = v.get("color") or v.get("colour")
    if not col and i == 0:
        col = first(
            title,
            r"(?:light |dark |bright |mid-|petrol |sky |charcoal )?(?:grey|blue|navy|green|brown)|olive green|white|purple|red white|red|black|pink",
        ).title()
    assert col, (title, v)
    desc = Selector("<div>" + (p["body_html"] or "") + "</div>").get_all_text(
        strip=True, separator=" "
    )
    s = " ".join([title, p["product_type"], desc])
    occasion = re.search(r"\bOccasion (Formal|Casual|Party)\b", desc, re.IGNORECASE)
    # Ignore field labels and generic advice, rather than calling every specification a print.
    pat_source = re.sub(
        r"Print or Pattern Type|Print Type|Pattern Type",
        " ",
        s.split("Complete The Look")[0],
        flags=re.IGNORECASE,
    )
    pat = first(
        pat_source,
        r"pinstripes?|strip(?:ed|es?)|checks?|checkered|checked|gingham|plaid|tartan|jacquard|herringbone|houndstooth|paisley|floral|geometric|graphic|print(?:ed|s)?|solid|plain|colourblock|colorblock|embroidered|textured|polka dot|cable knit|argyle|camouflage|dobby",
    )
    pattern = next(
        (
            name
            for name, expr in [
                ("striped", "stripe"),
                ("checked", "check|plaid|gingham|tartan"),
                ("solid", "plain|solid"),
                ("printed", "print"),
            ]
            if re.search(expr, pat)
        ),
        pat or "unspecified",
    )
    fit = first(
        s,
        r"(?:extra |super |modern )?(?:slim|regular|relaxed|skinny|straight|oversized|loose|smart tapered|tapered|baggy|tailored|classic|boxy|comfort)(?:[- ]fit)?",
    )
    fab = v.get("material") or ", ".join(
        dict.fromkeys(
            re.findall(
                r"\b(?:linen|cotton|wool|lycra|polyester|polyamide|elastane|spandex|viscose|tencel|lyocell|modal|denim|nylon|acrylic|rayon|silk|leather)\b",
                s.lower(),
            )
        )
    )
    return {
        "colour": col,
        "source_occasion": occasion[1].lower() if occasion else "",
        "pattern": pattern,
        "pattern_keyword": pat,
        "material": fab,
        "fit_keyword": fit,
    }


def prepare(i, d, html):
    tables = d["tables"]
    if i in [0, 6] or not tables:
        return []
    result = []
    if i == 7:
        for t in Selector(html).css("table"):
            cls = t.parent.attrib.get("class", "")
            if cls not in ["body_measurements", "garment_measurements"]:
                continue
            fits = set(t.css("th::attr(data-fit)").getall())
            if len(fits) != 1:
                continue
            labels = [tidy(c.attrib.get("data-size")) for c in t.css("th[data-size]")]
            rows = []
            for r in t.css("tr"):
                cells = r.css("td")
                if not cells:
                    continue
                points = {
                    c.attrib.get("data-size"): c.attrib.get("data-cm", "")
                    for c in cells
                    if "data-cm" in c.attrib
                }
                rows.append(
                    [tidy(cells[0].get_all_text(strip=True))]
                    + [points.get(s, "") for s in labels]
                )
            result.append(
                {
                    "unit": "cm",
                    "basis": cls.split("_")[0],
                    "fit": next(iter(fits)),
                    "data": [["Size"] + labels] + rows,
                    "transpose": True,
                }
            )
    else:
        t = tables[0]
        unit = (
            "cm"
            if i == 2 and b'id="table-cm"' in html
            else "in"
            if (i == 4 and (b"inches-table" in html or "(INCH)" in str(t[0])))
            or (i == 1 and b'data-matix="in"' in html)
            else ""
        )
        trans = t[0][0] == "POINT OF MEASURE"
        result.append(
            {
                "unit": unit,
                "basis": "garment" if i == 2 else "chart",
                "fit": "",
                "data": t[1:] if trans else t,
                "transpose": trans,
            }
        )
    return result


def number(s, unit):
    if not re.fullmatch(r"\d+(?:\.\d+)?", s):
        return ""
    x = Decimal(s) * (Decimal("2.54") if unit == "in" else 1)
    if not 0 < x < 300:
        return ""
    return format(x.normalize(), "f")


def measurements(i, kind, tables, v, z):
    if i == 0:
        names = {
            "shirt": ["collar", "sleeve"],
            "suit jacket": ["chest", "length"],
            "trousers": ["waist", "inseam"],
        }[kind]
        out = {}
        for j, n in enumerate(names, 1):
            m = re.search(r'(\d+\.?\d*)"$', v["option" + str(j)])
            if m:
                out["nominal_" + n + "_cm"] = number(m[1], "in")
        return out
    out = {}
    for t in tables:
        if not t["unit"] or t["fit"] and t["fit"].lower() != z.get("fit", "").lower():
            continue
        a = t["data"]
        if not a or not a[0]:
            continue
        if t["transpose"]:
            heads = [r[0] for r in a]
            lines = [
                [r[j] if j < len(r) else "" for r in a] for j in range(1, len(a[0]))
            ]
        else:
            heads = a[0]
            lines = a[1:]
        matches = [
            r
            for r in lines
            if r and z["size"].upper() in [s.strip().upper() for s in r[0].split("/")]
        ]
        if len(matches) != 1:
            continue
        for h, value in zip(heads[1:], matches[0][1:]):
            name = tidy(h).lower()
            basis = t["basis"]
            if name == "body waist" and basis == "body":
                name = "waist"
            if name in ("to fit waist", "garment waist"):
                basis = "body" if name == "to fit waist" else "garment"
                name = "waist"
            name = {
                "across shoulder": "shoulder",
                "shoulder width": "shoulder",
                "sleeves": "sleeve",
                "sleeve length": "sleeve",
                "inseam length": "inseam",
                "outseam length": "outseam",
                "hips": "hip",
            }.get(name, name)
            if name not in {
                "chest",
                "waist",
                "shoulder",
                "collar",
                "hip",
                "outseam",
                "inseam",
                "sleeve",
                "front length",
                "length",
                "rise",
                "thigh",
                "bottom opening",
                "full sleeve length",
                "half sleeve length",
            }:
                continue
            if kind in bottom and name in {
                "collar",
                "chest",
                "shoulder",
                "front length",
                "sleeve",
                "half sleeve length",
                "full sleeve length",
            }:
                continue
            if kind not in bottom and name in {
                "hip",
                "outseam",
                "inseam",
                "rise",
                "thigh",
            }:
                continue
            # The body reference columns needed here are chest and waist only.
            if basis == "body" and name not in ("waist", "chest"):
                continue
            n = number(value, t["unit"])
            if n:
                out[basis + "_" + name.replace(" ", "_") + "_cm"] = n
    return out


def draft(product, row):
    kind = product["kind"]
    dim = "waist" if kind in bottom else "chest"
    field = "garment_" + dim + "_cm"
    v = row.get(field)
    fields = ["", "", "", "", ""]
    if v:
        fields = ["garment", dim, "supplier_" + dim, "cm", v]
    style = product["style"] + (
        "_" + row["fit"].upper().replace(" ", "_") if row["fit"] else ""
    )
    vals = [
        row["variant"],
        row["variant"],
        product["brand"],
        style,
        "men",
        product["category"],
        kind,
        product["colour"],
        row["label"],
        row["size_system"],
        product["market"],
    ] + fields
    data = dict(zip(reader.FIELDS, vals, strict=True))
    assert not intake.validate(data)[0], data
    return data


def main():
    chosen = {}
    for f in ("queue.json", "queue_extra.json"):
        chosen.update(json.loads((cache / f).read_bytes()))
    items = []
    variants = []
    sources = {}
    full = []
    groups = defaultdict(list)
    digests = set()
    ids = set()
    for sub in ["photos", "import-review"]:
        (root / sub).mkdir(exist_ok=True)
    for k, (i, section, kind, cat, p) in chosen.items():
        if not (cache / (k + ".json")).exists():
            continue
        d = json.loads((cache / (k + ".json")).read_bytes())
        html = (cache / (k + ".html")).read_bytes()
        pic = cache / (k + ".img")
        assert (
            str(p["id"]) == k
            and pageurl(i, p).startswith("https://")
            and d["img"] == imgurl(p)
        )
        assert (
            hashlib.sha256(pic.read_bytes()).hexdigest() == d["sha"]
            and hashlib.sha256(html).hexdigest() == d["html"]
        )
        assert d["sha"] not in digests
        digests.add(d["sha"])
        name = "photos/" + k + "." + ("jpg" if d["format"] == "jpeg" else d["format"])
        with Image.open(pic) as im:
            im.load()
            assert im.size == (d["width"], d["height"])
        shutil.copyfile(pic, root / name)
        z = details(i, p)
        z["occasion_review"] = bool(
            z["source_occasion"]
            and z["source_occasion"] != ("formal" if cat == "formal" else "casual")
        )
        if z["source_occasion"] == "casual" and not re.search(
            r"\bformal\b", p["title"], re.IGNORECASE
        ):
            cat = "casual_outing"
        if kind == "trousers" and re.search(r"\bchinos?\b", p["title"], re.IGNORECASE):
            kind = "chinos"
        if i == 1 and "Joggers" in p["product_type"]:
            kind = "jogger"
        info = dict(
            style="P" + k,
            collection="men",
            category=cat,
            style_group="Formal" if cat == "formal" else "Western casual",
            kind=kind,
            brand=brands[i],
            market="GB" if not i else "IN",
            title=tidy(p["title"]),
            **z,
            photo=name,
            source=pageurl(i, p),
        )
        charts = prepare(i, d, html)
        subset = []
        compact = []
        labels = set()
        for v in p["variants"]:
            opt = options(p, v)
            size = opt.get("size", v["option1"])
            fit = opt.get("fit", "")
            label = size if i else v["title"]
            system = (
                (
                    "neck_inches"
                    if kind == "shirt"
                    else "chest_inches"
                    if kind == "suit jacket"
                    else "waist_inches"
                )
                if not i
                else ("numeric" if size[0].isdigit() else "alpha")
            )
            cm = measurements(i, kind, charts, v, {**opt, "size": size})
            status = next(
                (
                    a
                    for a in ["body", "garment", "chart", "nominal"]
                    if any(n.startswith(a + "_") for n in cm)
                ),
                "label",
            )
            row = dict(
                variant="V" + str(v["id"]),
                sku=tidy(v["sku"]),
                label=label,
                size=size,
                fit=fit,
                size_system=system,
                evidence=status,
                **cm,
            )
            assert row["variant"] not in ids and (size, fit, label) not in labels
            ids.add(row["variant"])
            labels.add((size, fit, label))
            subset.append(draft(info, row))
            compact.append(row)
            variants.append({**info, **row})
        assert len({r["size"] for r in compact}) >= 2
        sizes = list(dict.fromkeys(r["size"] for r in compact))
        info.update(
            sizes=" | ".join(sizes),
            variant_count=len(compact),
            cm_count=sum(x["evidence"] != "label" for x in compact),
            body_points=sum(x["evidence"] == "body" for x in compact),
        )
        items.append(
            {
                **info,
                "product_type": p["product_type"],
                "source_collection": section,
                "image_url": d["img"],
                "sha256": d["sha"],
                "width": d["width"],
                "height": d["height"],
                "fetched_utc": d["date"],
            }
        )
        full.append({**info, "options": compact})
        sources[info["style"]] = {
            "source": info["source"],
            "image": d["img"],
            "html_sha256": d["html"],
            "date": d["date"],
            "options": p["options"],
            "raw_tables": d["tables"],
            "used_tables": charts,
        }
        groups[(i, cat)].append(subset)
    nfiles = 0
    imported = set()
    for (i, cat), subsets in groups.items():
        batches = [[]]
        for sub in subsets:
            if len(batches[-1]) + len(sub) > reader.MAX_LINES:
                batches.append([])
            batches[-1].extend(sub)
        for j, batch in enumerate(batches, 1):
            path = root / "import-review" / f"{i}-{cat}-{j:02}.csv"
            rows_to_csv(path, batch)
            nfiles += 1
            check = [x["fields"] for x in reader.read("csv", path.read_bytes())]
            assert check == batch and all(not intake.validate(r)[0] for r in check)
            imported.update(r["supplier_key"] for r in check)
    assert imported == ids
    assert len(list((root / "import-review").glob("*.csv"))) == nfiles
    rows_to_csv(root / "products.csv", items)
    rows_to_csv(root / "variants.csv", variants)
    rows_to_csv(root / "formal.csv", [x for x in variants if x["category"] == "formal"])
    rows_to_csv(
        root / "western-casual.csv", [x for x in variants if x["category"] != "formal"]
    )
    jsonfile("sources.json", sources)
    jsonfile("catalogue.json", full)
    stats = {
        "products": len(items),
        "variants": len(variants),
        "import_batches": nfiles,
        "garment_drafts": sum(
            bool(x["basis"]) for g in groups.values() for sub in g for x in sub
        ),
        "colours": len({x["colour"].lower() for x in items}),
        "pattern": Counter(x["pattern"] for x in items),
        "brands": Counter(x["brand"] for x in items),
        "evidence": Counter(x["evidence"] for x in variants),
        "categories": {},
    }
    for cat in ["Formal", "Western casual"]:
        a = [x for x in items if x["style_group"] == cat]
        b = [x for x in variants if x["style_group"] == cat]
        stats["categories"][cat] = {
            "products": len(a),
            "variants": len(b),
            "kinds": Counter(x["kind"] for x in a),
            "evidence": Counter(x["evidence"] for x in b),
            "colour_count": len({x["colour"].lower() for x in a}),
        }
    jsonfile("summary.json", stats)
    print(stats)
    template = Path(__file__).with_name("gallery.html")
    if template.exists():
        (root / "browse.html").write_text(
            template.read_text(encoding="utf8").replace(
                "/*CATALOGUE*/", json.dumps(full).replace("<", r"\u003c")
            ),
            encoding="utf8",
        )


if __name__ == "__main__":
    main()
