# 3.04 · AI garment trial

[Run result](image_trial_result.json) · [Gate](garment.py) · [Replay](image_trial.py) · [Tests](test_garment.py) · [Model review](MODEL_REVIEW.md)

From the project root with the existing measurement environment, Python 3.10, Pillow 12.3.0, NumPy 2.2.6 and OpenCV 4.12.0.

~~~powershell
& .\measurement\.venv\Scripts\python.exe -B preview_lab/image_trial.py
& .\measurement\.venv\Scripts\python.exe -B -m unittest discover -s preview_lab -v
~~~

## What actually ran

ImageGen created the [fictional model](../output/imagegen/part3-04/person.png), [product](../output/imagegen/part3-04/shirt.png), [edited illustration](../output/imagegen/part3-04/worn.png), [folded control](../output/imagegen/part3-04/folded.png) and [unbranded control](../output/imagegen/part3-04/plain.png). The trial replays those files. No customer data, external try-on endpoint, credentials, body measurements or real stock. The replay does not regenerate images.

Only prepared, opaque, single-frame RGB, front flat-lay dark short-sleeve tees on white are in scope. The lab simulates a trusted server selection and approved record. Require the same store, item, variant, revision and exact approved bytes. Category, rights, stock, visibility and unobstructed status come from that record. No inference of rights, size or identity. The OpenCV screen checks margins, foreground components, sleeve extensions and filled torso. White garments, complex patterns or lighting, folds and other silhouettes require separate evaluation. The check can miss obstructions and cannot classify arbitrary apparel. Never treat the shape result alone as permission.

| Case | Observed |
|---|---|
| Exact shirt | Accepted locally. Serialized the generated person and garment into all three 3.03 request formats in memory. No transmission. |
| Folded shirt | Insufficient sleeve evidence even with a matching test digest. |
| Similar shirt without embroidery | Shape plausible. Approved bytes differed, so admission failed. This rejects any unapproved new file including benign re-encodings. |
| Edited portrait | Yellow disc and two white strokes detected in both images using an example-specific region. Relative scale deserves review. |

The gold disc spans 40 px over 755 px of teal in the original and 32 over 401 in the portrait. The teal reference is the median coloured width in a band 57–61% down each image. 5.30% and 7.98% are visual ratios only. Different framing, drape and perspective prevent a physical conclusion. Approximate central fabric medians under assumed sRGB yield ΔE00 2.05. No calibrated correspondence, colour threshold, identity score or release verdict. The motif rule is specific to these images.

## Delivery boundary

3.01 defines the architecture. 3.02 exercises a simulated renderer and consent state. 3.03 compares offline contracts. 3.04 connects an isolated asset check to serialization. The [3.05–07 supervised service](../backend/PREVIEW.md) now shares these checks and exercises Flutter with simulated provider and reviewer responses. A production media source, independent quality evidence and real trials remain open.
