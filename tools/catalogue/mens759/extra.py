import json
import re

import collect as mod
from collect import allowed, cache, get, hosts, products, vendor

hosts.append("www.andamen.com")
if __name__ == "__main__":
    h = hosts[7]
    address = "https://" + h + "/products.json?limit=250"
    allowed(h, address)
    get(address, h + ".products")
    mod.collect((7, "trousers-shorts"))
    out = {}
    for kind, num in {
        "Shirt": 36,
        "Polo": 10,
        "Hoodie": 5,
        "Jeans": 7,
        "Trouser": 18,
        "Jogger": 5,
        "Jacket": 4,
    }.items():
        for p in products(7, "trousers-shorts" if kind == "Trouser" else ""):
            if not num:
                break
            if (
                p["product_type"] != kind
                or len(p["variants"]) < 3
                or not p["images"]
                or len(p["options"][0]["values"]) != 1
                or re.search(
                    "women|kids|unisex|combo|pack of", p["title"], re.IGNORECASE
                )
            ):
                continue
            out[str(p["id"])] = [
                7,
                "trousers-shorts" if kind == "Trouser" else "",
                kind.lower() if kind != "Trouser" else "trousers",
                "casual_outing",
                p,
            ]
            num -= 1
    (cache / "queue_extra.json").write_text(json.dumps(out))
    mod.chosen = out
    print(len(out), flush=True)
    vendor(7)
