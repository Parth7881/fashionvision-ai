# Fashion Vision store catalogue upload pack

Use this catalogue as an external input for the store dashboard. Each page of the two import PDFs identifies one product and colour, shows a visually reviewed photograph, and lists the corresponding published sizes and measurements. Staff can set store quantities independently. The customer app and model weights do not contain this pack.

| Upload file | Market | Product / colour records | Published size records |
| --- | --- | ---: | ---: |
| [formal-shirts.pdf](formal-shirts.pdf) | India, Dennison | 5 | 20 |
| [formal-trousers.pdf](formal-trousers.pdf) | India, OWND! and The Pant Project | 13 | 89 |

**Sources and review date.** The linked brand listings and their published charts supply the records. The catalogue and image review took place on 11 December 2026. Listing a size means the brand published that option. Store stock, retail permissions and on-body fit require independent confirmation.

## What the primary photographs show

- Shirts are worn open to their natural shape, with the bottom hem outside the trousers. Here “open” describes the shape of the garment. Buttons can be fastened. The white shirt has two complementary photos because the front three-quarter view has rolled sleeves. The back view shows the extended sleeves and hem. Both photos belong to the same product.
- The trouser photos show the waistband area, both legs and their hems. Four OWND! styles have product-only front views. Other entries use model-worn views. Wider photographs can include the wearer's other clothes. The named item is the sole product record.
- The men's formal shirt set covers five solid colours: white, lavender, purple, maroon and beige. The trousers include check patterns. The UNIQLO reference also shows an opened striped shirt.
- A folded item, an isolated detail, a tucked-away hem, or an incomplete outline does not establish a primary product image. For future uploads, route such records to staff to request a matching unfolded photo. A close-up can be a separate supporting image after a suitable full view is accepted.
- Of the original eleven shirt records, three had suitable views in their galleries for this pack. The final five include two newly sourced records. No rejected photographs are packaged here.

## Machine-readable files

- [products.csv](products.csv) links each distinct style and colour to its main photograph and official listing.
- [variants.csv](variants.csv) connects the brand's size labels, variant IDs, available supplier SKUs and measurement fields to the product via `style_key`. Read identifiers as text. Empty measurements mean the corresponding source field was unavailable.
- [photo-sources.csv](photo-sources.csv) identifies the primary and additional views, their original image URLs, local paths, image dimensions and SHA-256 digests.
- [measurement-sources.json](measurement-sources.json) preserves the product-level sources, original tables where available, measurement notes and evidence for the default trouser outseam.
- [photos/](photos/) contains the 19 reviewed images. Each image has an associated source listing in the manifest. Open the official product page from its PDF page footer or open the source photograph by clicking the picture.

## Comparing measurements

Use the unit and measurement basis in the applicable column. Dennison publishes its graded shirt chest, shoulder and length chart in inches. The CSV and PDF show those values converted to centimetres. The brand leaves the exact shirt-length endpoints unspecified. OWND! supplies a body fit-to waist and separate garment inseam and outseam values in centimetres. The Pant Project supplies a nominal waist size in inches and a default outseam of 41 inches before hemming. This men's formal pack does not provide measured, finished waistband circumference for these trousers.

For example, the OWND! black carrot-fit trouser with style key `ownd-7756109873265` has a size 32 row with a fit-to waist of 81.5 cm, inseam of 80 cm and outseam of 108 cm. These refer to three distinct measurements.

## Additional supplier references

These are separate reference documents and are outside the 18 India-market records. They can be used to check other document layouts or the visibility of garment patterns. The UNIQLO long-sleeve chart groups several article numbers. Verify the exact article/colour combination before creating a stock variant.

- [UNIQLO Philippines, shirts and trousers excerpt](references/uniqlo-ph-shirts-trousers-excerpt.pdf). Two inspected spreads from the [full official bulk-order catalogue](https://image.uniqlo.com/UQ/ST3/ph/imagesother/2026_Website/BulkOrder/FY652H_PH_Bulk_Order_Catalog.pdf#page=7). Original PDF pages 7 and 8 show fully opened, product-only shirts, blouses and trousers alongside size charts.
- [Gildan 5000 T-shirt, original specification sheet](references/gildan-5000.pdf). Page 1 shows the opened T-shirt. Page 2 separates finished garment measurements from the general body-size guide. [Original distributor-hosted PDF](https://d1l2kcmc130e06.cloudfront.net/9/specs/gildan-5000.pdf).

## Production use

This is a local evaluation pack assembled from publicly accessible brand materials. An open licence for commercial image reuse or model training was not verified. For customer-facing operation, use store-owned photos and charts or supplier-authorized content. One store upload changes that store's catalogue. Routine additions require neither a training job nor access to model weights. A later evaluation of photo-quality automation should keep product styles and near-duplicate images separate across training and test splits.

