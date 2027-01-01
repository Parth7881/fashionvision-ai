# Fashion Vision garment reference pack

Downloaded 11 December 2026. Page numbers below count PDF pages from 1. The five PDFs are unchanged downloads. The adidas PDF uses two printed pages per PDF page. Keep the source edition, market and measurement definitions when using these as import tests.

| File | What to test | Source |
| --- | --- | --- |
| port-authority-s608.pdf | Button-down shirt. Page 1 gives finished chest width laid flat, neck circumference and sleeve length from centre back. Each has its own definition. | [Supplier-hosted sheet](https://www.blankstyle.com/files/measurements/6221/S608_productmeasurement.pdf) and [SanMar style reference](https://www.sanmar.com/p/2716_WhtLtStn/specSheetMeasurements) |
| gildan-5000.pdf | T-shirt. Page 2 gives half chest, full chest, length and a separate general body-size chart. Finished dimensions are labelled in inches. | [Gildan-branded sheet on a distributor CDN](https://d1l2kcmc130e06.cloudfront.net/9/specs/gildan-5000.pdf) and [SanMar style reference](https://www.sanmar.com/p/625_OffWhite/specSheetMeasurements) |
| sport-tek-st257.pdf | Sweatpants. Page 1 has the product photo, page 2 the flat waistband, garment inseam and separate body-size chart, page 3 the colour choices. | [Supplier-hosted sheet](https://s3.us-east-2.amazonaws.com/huebsch-services-ordering/product_documents/061/5561/SpecSheetMeasurementsST257.pdf) and [brand product page](https://sporttekusa.com/p/4125_TrueNavy) |
| blaklader-size-guide.pdf | Blåkläder body-size reference including men's and women's size codes, circumference and leg-length groups. Page 1 explains how to measure and page 2 contains the charts. Treat as versioned reference data. | [Brand PDF](https://webfiles.blaklader.com/se/pdf/productinfo/size_guide_en_2021.pdf) |
| adidas-teamwear-2026-de-at.pdf | German-language 2026 football catalogue for Germany/Austria with product pictures and article codes. In the PDF viewer, see page 54 for a tee, page 55 for a pant, page 42 for a model photo alongside separate products, and page 108 for general size charts in centimetres. Keep product identities separate and scope the size chart to its audience and market. | [Brand PDF](https://clapp-v2.whs.adidas.com/service/azure-edge/EUROPE/EUROPE_BIZ/Europe-content/FW26/Teamwear%202026/Football/ADIDAS_TW26_DE_AT_LowRes.pdf) |

## Running a first check

Use `expected-measurements.csv` as a small human-checked answer key. Each row carries the document, page, table scope, size, measurement method, original value or range and source unit where it was evident. A blank unit requires review before conversion. The Gildan page makes inches explicit. The Port Authority and Sport-Tek measurement tables do not print a general unit next to the values. Do not fill that field from the size of the number. Bind an approved supplier unit declaration separately when available. Keep the original value even after normalization.

The full catalogues include historical product details. Local prices, stock, rights for image reuse or model training, and whether a chart represents an Indian-market fit still require separate evidence. A size guide alone creates zero sellable SKUs. No customer photos or store inventory are in this pack.
