import concurrent.futures as cf
import hashlib
import io
import json
import re
import sys
import time
import urllib.request as u
import urllib.robotparser as robot
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path("tools/catalogue/.deps").resolve()))
from PIL import Image
from scrapling.parser import Selector

root = Path("output/data/mens-lab-759")
cache = Path("tmp/catalogue759")
cache.mkdir(exist_ok=True, parents=True)
root.mkdir(exist_ok=True, parents=True)
hosts = [
    "savilerowco.com",
    "www.dennislingo.com",
    "www.indianterrain.com",
    "www.beyours.in",
    "dennison.in",
    "pantproject.com",
    "www.snitch.co.in",
]


def get(address, save, limit=22000000):
    p = cache / save
    if p.exists():
        return p.read_bytes()
    with u.urlopen(
        u.Request(
            address, headers={"User-Agent": "FashionVisionCatalog/1.0 (local research)"}
        ),
        timeout=23,
    ) as f:
        data = f.read(limit + 1)
        if len(data) > limit:
            raise ValueError("too large")
        if not f.url.startswith("https://"):
            raise ValueError("url")
    p.write_bytes(data)
    return data


def run(fn, items, workers=4):
    with cf.ThreadPoolExecutor(workers) as ex:
        list(ex.map(fn, items))


def allowed(h, address):
    rules = robot.RobotFileParser()
    rules.parse(
        get("https://" + h + "/robots.txt", h + ".robots").decode().splitlines()
    )
    if not rules.can_fetch("FashionVisionCatalog", address):
        raise ValueError("Excluded")


def products(i, section=""):
    return json.loads((cache / (hosts[i] + "." + section + "products")).read_bytes())[
        "products"
    ]


def collect(n):
    i, c = n
    h = hosts[i]
    for handle in c.split():
        try:
            address = (
                "https://" + h + "/collections/" + handle + "/products.json?limit=250"
            )
            allowed(h, address)
            get(address, h + "." + handle + "products")
            pp = products(i, handle)
            print(i, handle, len(pp), sum(bool(p["images"]) for p in pp))
            if pp:
                addr = "https://" + h + "/products/" + pp[0]["handle"]
                allowed(h, addr)
                get(addr, str(i) + handle + ".html")
        except (OSError, ValueError, KeyError, IndexError) as e:
            print(i, handle, e)
        time.sleep(1.1)


def make():
    selected = {}

    def add(i, sect, kind, num, pat="", exclude="", occasion="casual_outing"):
        candidates = []
        for p in products(i, sect):
            key = str(p["id"])
            name = p["title"] + " " + p["product_type"]
            if (
                key in selected
                or not p["images"]
                or len(p["variants"]) < 3
                or re.search(
                    r"(?i)women|girls|boys|kids|unisex|ladies|gift card|pack of|combo|harry potter|disney|marvel",
                    name,
                )
            ):
                continue
            if pat and not re.search(pat, name, re.IGNORECASE):
                continue
            if exclude and re.search(exclude, name, re.IGNORECASE):
                continue
            options = {f["name"].lower(): f["values"] for f in p["options"]}
            if any(len(options.get(k, [])) > 1 for k in ("color", "colour")):
                continue
            col = options.get("color", options.get("colour", [name]))[0]
            if i == 1 and not re.search(
                r"\bmen\b|mens|men_", name + " " + " ".join(p["tags"]), re.IGNORECASE
            ):
                continue
            candidates.append((key, p, col))
        counts = Counter()
        for k in range(min(num, len(candidates))):
            x = min(candidates, key=lambda e: counts[e[2]])
            candidates.remove(x)
            key, p, col = x
            counts[col] += 1
            selected[key] = [i, sect, kind, occasion, p]

    add(4, "formal-shirts-for-men", "shirt", 52, "formal", "casual", "formal")
    add(
        4,
        "formal-trousers-for-men",
        "trousers",
        34,
        "trouser|pant",
        "casual|cargo|jogger",
        "formal",
    )
    add(4, "mens-blazer", "blazer", 8, "blazer", "", "formal")
    add(4, "chinos", "chinos", 12, "chino|trouser", "formal|cargo")
    add(2, "shirts", "shirt", 32, "shirt", "formal")
    add(2, "jeans", "jeans", 24, "jeans")
    add(2, "shorts", "shorts", 6)
    add(2, "sweatshirts-sweaters", "sweatshirt", 12, "sweatshirt")
    add(2, "sweatshirts-sweaters", "sweater", 10, "sweater", "sweatshirt")
    add(2, "aw26-polos-t-shirts", "polo", 18, "polo")
    add(2, "aw26-polos-t-shirts", "t-shirt", 18, "t-shirt", "polo")
    add(2, "", "jacket", 9, "jacket")
    add(2, "", "t-shirt", 5, "crew neck", "polo")
    add(1, "cargo", "cargo", 18, "cargo")
    add(1, "chino", "chinos", 8, "chino", "cargo")
    add(1, "casual-shirt-checks", "shirt", 16, "shirt", "formal")
    add(1, "printed-pattern-shirt-men", "shirt", 10, "shirt", "formal")
    add(1, "printed-tshirts", "t-shirt", 1)
    add(6, "", "hoodie", 15, "hoodie")
    add(6, "basic-t-shirts", "t-shirt", 16, "t-shirt")
    add(6, "cargo", "cargo", 12, "cargo")
    add(0, "mens-suit-trousers", "trousers", 14, "suit trousers", "", "formal")
    add(0, "mens-blazers-and-jackets", "suit jacket", 15, "suit jacket", "", "formal")
    add(0, "mens-formal-shirts", "shirt", 14, "formal shirt", "", "formal")
    return selected


def pageurl(i, p):
    return "https://" + hosts[i] + "/products/" + p["handle"]


def imgurl(p):
    img = p["images"][0]["src"]
    if not img.startswith("https://cdn.shopify.com/"):
        raise ValueError("unknown image domain")
    return img + ("&" if "?" in img else "?") + "width=720"


def visit(k, entry):
    i, _sect, _kind, _occ, p = entry
    path = cache / (k + ".json")
    if path.exists():
        return
    addr = pageurl(i, p)
    allowed(hosts[i], addr)
    html = get(addr, k + ".html", 6000000)
    sel = Selector(html)
    if len(html) < 5000 or not sel.css("title"):
        raise ValueError("product page")
    if p["handle"] not in str(
        sel.css('link[rel="canonical"]::attr(href)').get() or ""
    ) and str(p["id"]) not in html.decode(errors="ignore"):
        raise ValueError("identity mismatch")
    tables = []
    for t in sel.css("table")[:5]:
        rows = [
            [
                " ".join(c.get_all_text(separator=" ", strip=True).split())
                for c in row.css("th,td")
            ]
            for row in t.css("tr")
        ]
        tables.append([r for r in rows if r])
    addr2 = imgurl(p)
    pic = get(addr2, k + ".img", 12000000)
    with Image.open(io.BytesIO(pic)) as im:
        w, h = im.size
        ext = im.format.lower()
        if min(w, h) < 250 or ext not in ("jpeg", "webp", "png"):
            raise ValueError("image size/format")
        im.load()
    record = {
        "date": datetime.now(timezone.utc).isoformat(),  # noqa: UP017 - local Python 3.10
        "tables": tables,
        "img": addr2,
        "sha": hashlib.sha256(pic).hexdigest(),
        "width": w,
        "height": h,
        "format": ext,
        "html": hashlib.sha256(html).hexdigest(),
    }
    path.write_text(json.dumps(record), encoding="utf8")


def vendor(i):
    errors = Counter()
    for k, x in chosen.items():
        if i != x[0]:
            continue
        if (cache / (k + ".json")).exists():
            continue
        try:
            visit(k, x)
        except (OSError, ValueError, KeyError, IndexError) as e:
            errors[str(e)[:80]] += 1
            if getattr(e, "code", 0) in (429, 403) or sum(errors.values()) > 12:
                break
        time.sleep(0.7)
    print(i, errors, flush=True)


def queue():
    file = cache / "queue.json"
    if not file.exists():
        feeds = {
            0: "mens-suit-trousers mens-blazers-and-jackets mens-formal-shirts",
            1: "cargo chino casual-shirt-checks printed-pattern-shirt-men printed-tshirts",
            2: "shirts jeans shorts sweatshirts-sweaters aw26-polos-t-shirts",
            4: "formal-shirts-for-men formal-trousers-for-men mens-blazer chinos",
            6: "basic-t-shirts cargo",
        }
        for i in (2, 6):
            h = hosts[i]
            addr = "https://" + h + "/products.json?limit=250"
            allowed(h, addr)
            get(addr, h + ".products")
        run(collect, feeds.items())
        file.write_text(json.dumps(make()))
    return json.loads(file.read_bytes())


if __name__ == "__main__":
    chosen = queue()
    run(vendor, [0, 1, 2, 4, 6], 5)
