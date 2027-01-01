# Fashion Vision · Men’s catalogue lab

Open [browse.html](browse.html) after extracting the whole folder. Search, filter or open a photo to see the complete list of size and fit options for that product. On narrow screens swipe across the measurement table. The file works offline. Only the optional brand links need internet.

## Snapshot · 27 December 2026

| View | Products with photos | Published variants | Scope |
|---|---:|---:|---|
| [Formal](formal.csv) | 123 | 1,510 | 66 shirts, 35 trousers, 15 suit jackets and 7 blazers |
| [Western casual](western-casual.csv) | 318 | 2,410 | 94 shirts, 31 jeans, 28 polos, 26 cargos, 24 trousers, 24 chinos, 21 T-shirts, 20 hoodies, 13 jackets, 12 sweatshirts, 10 sweaters, 9 joggers and 6 shorts |
| Total | 441 | 3,920 | One product photo per listing. At least two base size labels each. |

Indian Terrain 115, Dennison 105, Andamen 85, Dennis Lingo 50, Snitch 43 and The Savile Row Company 43. IN and GB are storefront contexts. Variants can differ by sleeve, inseam, length or fit as well as base size. They may be sold out. No stock, prices or availability promises. This is a sample of men's ranges, not an exhaustive list of every size or category.

## Which data to use

- [Products](products.csv) has the source URL, image URL, local path, hash, image dimensions, listed sizes, tags and acquisition time. The 113 case-insensitive colour names include brand washes and shade names. The 344 pattern or texture keywords are text-derived candidates. 97 are unspecified. Images may include models, backgrounds, captions or other clothing. These are not independently verified pixel labels. Group related styles, colours and photographs before any evaluation split. Never split by size row.
- [Variants](variants.csv) has the supplier SKU, product and variant identifiers prefixed P and V for spreadsheet safety, size options and measurements. Treat identifiers and size labels as text. [Nested catalogue](catalogue.json) is the offline browser dataset. [Sources](sources.json) preserves source size tables, options and the product-page hash. Source wording and current inventory can change.
- Formal and Western casual are disjoint test views. Western casual maps to casual_outing. The selection uses men's collections, product types and titles. An explicit casual occasion moved entries out of formal unless the product title also said formal. Inspect [18 conflicting or mixed occasions](occasion-review.csv) before using those as classification targets.
- [Body reference subset](body-reference.csv) contains 911 size rows with an explicit body chest or waist point. Of these 340 shirt and 206 trouser options correspond to currently supported garment types. They are reference points for tests, not acceptance bands. Other garment types are useful for catalogue and image tests.
- [Supplier drafts](import-review/) contains 24 CSV files for isolated review. Each stays within 200 rows, with the supplier reader's 16 fields. These use a stable variant key instead of assuming supplier SKU uniqueness. Only explicitly identified garment chest or waist values are carried into measurement fields, in cm for 1,879 rows. Other rows carry labels only. No body landmarks, tolerance ranges, inventory or approvals were invented. Use the full CSV or JSON for all other dimensions. No production import was run.

## Measurements

Evidence is grouped by the strongest available field in a row. A body row can also contain garment measurements. Empty values are unknown. Decimal conversions retain the source calculation, not a claim of instrument precision.

| Evidence | Rows | Interpretation |
|---|---:|---|
| body | 911 | Published body point, including “to fit waist” |
| garment | 1,161 | Garment dimensions without a supported body point |
| chart | 267 | Explicit unit but unclear body versus garment basis |
| nominal | 1,173 | Label in inches converted using 2.54 cm per inch, not a measured circumference |
| label | 408 | No reliable unit, matching chart or size crosswalk |

For example, [Andamen Star Grey](https://www.andamen.com/products/star-grey-shirt) M Regular specifies 102 cm body chest and 112 cm garment chest. M Slim has 101 and 111 cm. The supplier uses the fullest chest. The software asks for an underarm reference. [Dennison navy trousers](https://dennison.in/products/navy-blue-tapered-fit-pleated-trousers) size 30 has 76.2 cm to fit and 81.28 cm garment waist. [Wine formal shirt](https://dennison.in/products/wine-cotton-formal-shirt) size 38 has a 41 inch chart chest or 104.14 cm with unspecified basis. Ambiguous fields such as a “Body Waist” row inside a garment table are preserved in source evidence only.

[Check results](verification.json) report local parser and fit-engine tests. With the backend's 10 mm trial margin, one point alone cannot confirm a fit. [Summary](summary.json) has all counts. The exact-label test uses the navy trousers. No camera, person, model training, store update, API write or release was involved. Images and charts remain the property of their respective owners. Keep this pack local for evaluation. Rights for training, commercial use or redistribution have not been established.
