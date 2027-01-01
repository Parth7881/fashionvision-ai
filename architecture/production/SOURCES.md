# Research and selection · 25 December 2026
[Master](README.md) · [Full register](../../PROJECT_MEMORY/REPOSITORIES.md) · [README evidence](readmes.csv)

Every registered README was fetched by GitHub connector using its recorded path and ref. Scanned text for evaluation, deployment, rights and data keywords. Compared blob identities to the earlier review. These keywords only aid discovery. A README, repository popularity or matching hash does not grant product rights. No mass installation or full codebase audit. [Selection and drift report](EVIDENCE.md) includes every repository. Recheck pinned releases, transitive dependencies, model cards and weights before adoption.

30 December 2026. [Request 785](../../PROJECT_MEMORY/work/2026-12-30-785-quality.md) adds 13 missing README scans at the registered paths. All 13 matched their recorded blob IDs. The previous 73 rows and existing change flags were preserved. These rows are dated snapshots, not a refresh of the entire register.

## Selected GitHub paths
These are inspected source snapshots. Links can move. Blob identifiers record what was reviewed.

| Implementation | Blob | Application or limit |
|---|---|---|
| [GokuMohandas/Made-With-ML · evaluate.py](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py) | a450ba536bd70ed188a3686efc8ad288a02fa55a | Score slices and support separately from overall accuracy |
| [GokuMohandas/Made-With-ML · data.py](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/data.py) | 299dd74e58e8156ca7910b16ec84f59bff2427a7 | Stratification as a starting point. Add identity and family grouping |
| [frappe/erpnext · stock_ledger.py](https://github.com/frappe/erpnext/blob/develop/erpnext/stock/stock_ledger.py) | e45ec013793191260270e613119305210e4418e7 | Reconcile movements and bound replay work. Do not import the ERP service |
| [jsvine/pdfplumber · page.py](https://github.com/jsvine/pdfplumber/blob/stable/pdfplumber/page.py) | 286e7e158c12da8305520ecc1f550f3bd8f1a906 | Keep table coordinates and reviewer evidence. No automatic approval |
| [fastapi/fastapi · utils.py](https://github.com/fastapi/fastapi/blob/master/fastapi/dependencies/utils.py) | 9b363e2e4252a98bfd8c15dc9a66e1961a94362d | Centralize request dependencies. Recheck authorization inside transactions |
| [fashn-AI/fashn-vton-1.5 · pipeline.py](https://github.com/fashn-AI/fashn-vton-1.5/blob/main/src/fashn_vton/pipeline.py) | 16f69bafd24cd52c9e28d2a701a77b158a8b0108 | Person and garment adapter boundary. Parser and weights stay on hold |
| [opencv/opencv · calibrate.py](https://github.com/opencv/opencv/blob/5.x/samples/python/calibrate.py) | 9e1d6f1c3ba7d9276b4e9161b25986895fab9c2a | Camera reprojection residuals cannot prove physical subject depth |
| [nayuki/QR-Code-generator · qrcodegen.py](https://github.com/nayuki/QR-Code-generator/blob/master/python/qrcodegen.py) | f480934353d5aebaf4a09fc67fe68aa7cf89a21a | Encode the opaque payload only. A QR code has no authority |
| [flutter/samples · method_channel_demo.dart](https://github.com/flutter/samples/blob/main/platform_channels/lib/src/method_channel_demo.dart) | efe79d2469242876b7efebfe5c85b863e3d8f6ad | Keep per-view channel handling and cancellation |
| [mvasil/fashion-compatibility · main.py](https://github.com/mvasil/fashion-compatibility/blob/master/main.py) | dec5d354364a0458286aaad771456d172a3b2334 | Triplet training inspiration only after rights and held-out comparisons |
| [Shubhamsaboo/awesome-llm-apps · README.md](https://github.com/Shubhamsaboo/awesome-llm-apps/blob/main/starter_ai_agents/ai_data_analysis_agent/README.md) | 4c0194a405caedfb1b0030f95041580ef03d32e2 | Review the table analysis approach |
| [Shubhamsaboo/awesome-llm-apps · README.md](https://github.com/Shubhamsaboo/awesome-llm-apps/blob/main/starter_ai_agents/openai_research_agent/README.md) | a7c218209f5b8c5ab2faee020351845565b8587f | Plan fact collection with source attribution |
| [Shubhamsaboo/awesome-llm-apps · ai_data_analyst.py](https://github.com/Shubhamsaboo/awesome-llm-apps/blob/main/starter_ai_agents/ai_data_analysis_agent/ai_data_analyst.py) | 1b996def5075f21b02f8870c7d04713d38489885 | Use fixed local SQL over public metadata instead of executing generated SQL |
| [Shubhamsaboo/awesome-llm-apps · research_agent.py](https://github.com/Shubhamsaboo/awesome-llm-apps/blob/main/starter_ai_agents/openai_research_agent/research_agent.py) | 2c070be641b245d4bb0860485e1f9856c46f0b8b | Separate research questions, cited facts and decisions without agent delegation |

The research and data-analysis examples informed a local workflow of focused searches, source validation, read-only table analysis and grouped comparisons. Used Python standard SQLite instead of hosted tools or an agent executing arbitrary queries. Made With ML installed course and upstream source informed the split and metrics plan. No OpenAI or third-party inference credential used. Two deeper source paths for CameraXBasic and Hypothesis did not return content. Used the registered READMEs, official camera guidance and existing local tests instead. No new repository added.

## Primary comparisons

| Source | Decision informed | Rejected assumption and check |
|---|---|---|
| [Shopify inventory states](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states) | Physically present and available to sell can differ | A damaged return must stay out of recommendations |
| [Google Shopping try-on](https://blog.google/products-and-platforms/products/shopping/how-to-use-google-shopping-try-it-on/) | Separate image selection from preview | A plausible image cannot validate a size. Compare with actual wear |
| [CameraX analysis](https://developer.android.com/media/camera/camerax/analyze) and [OpenCV geometry](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html) | Frame lifetime and projection uncertainty | Stress late frames and depth mismatch |
| [FASHN](https://docs.fashn.ai/api-reference/tryon-max) and [Google VTO](https://docs.cloud.google.com/gemini/platform/models/capabilities/generate-virtual-try-on-images) | Candidate adapter inputs and paired evaluation | Neither provider selected. Check rights and deletion, then identical authorized pairs |
| [Google ML rules](https://developers.google.com/machine-learning/guides/rules-of-ml) | Retain measurable baseline and serving parity | Test learned ranking against the same eligible set |
| [Tauri capabilities](https://v2.tauri.app/security/capabilities/) and [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) | Narrow desktop permissions and quarantine | A file suffix is not a trust boundary. Test malformed files and unauthorized commands |
| [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [row locking](https://www.postgresql.org/docs/current/sql-select.html) and [recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) | Server role boundaries, leases and restoration | Never use skipping locks for final stock counts. Test a restore that predates erasure |

Initial generic Shopify and Google product URLs were inaccessible. The specific help pages above were located via public search. No private image or customer data used.
