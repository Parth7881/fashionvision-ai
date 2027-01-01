# Catalogue HTML · Scrapling

For authorised HTML extraction use [D4Vinci/Scrapling](https://github.com/D4Vinci/Scrapling). The locally tested component is the core parser at 0.5.3. Its [dependencies](requirements.txt) live under `.deps/` beside this file, separate from the fitting API.

From the project root, verify the local installation with `python tools/catalogue/check_scrapling.py`. To recreate it in a fresh project copy use `python -m pip install --only-binary=:all: --target tools/catalogue/.deps -r tools/catalogue/requirements.txt`.

The offline check reads two synthetic HTML rows. It must preserve a leading-zero SKU, original units and measurement basis, with missing stock left unknown. No network, real customer, catalogue write or browser is involved. Live fetching, supplier-specific selectors and production publication have not been tested.

For each approved source, identify the permitted pages, retrieval date, source URL, brand, style, version, SKU and how a chart relates to that particular item. Distinguish body ranges from finished garment measurements. Preserve the original values and units before conversion. A folded garment or obscured design goes to review. Match only the named item in a multi-garment photo.

Record a draft and verify it against the source before approval. Keep availability separate from the product description. Do not bypass access controls or send private material to a third-party endpoint. For PDFs, scans and spreadsheets follow the [catalogue workflow](../../PROJECT_MEMORY/REPOSITORIES.md).
