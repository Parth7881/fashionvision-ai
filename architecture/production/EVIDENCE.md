# Architecture evidence · Baseline A
[Master](README.md) · [Sources](SOURCES.md)
Local API operations 35. Public README scans 86. Same blob 74. Changed 12.
A changed blob triggers review, never an automatic upgrade.
## Capacity sensitivity
Fixed illustrative inputs per store 1 fitting/min, 50% opt in, 12 s per job, 70% utilization. No retries. These are scenario assumptions, not observations.
| Stores | Jobs per opted-in visit | Jobs/min | Slots | Billable attempts per hour |
|---|---|---|---|---|
| 1 | 1 | 0.5 | 1 | 30 |
| 1 | 10 | 5 | 2 | 300 |
| 10 | 1 | 5 | 2 | 300 |
| 10 | 10 | 50 | 15 | 3000 |
| 50 | 1 | 25 | 8 | 1500 |
| 50 | 10 | 250 | 72 | 15000 |

At ten stores, speculative generation of ten looks multiplies attempted calls tenfold. Start with one. Multiply hourly attempts by the verified unit price plus any retries and storage. Simulate bursts before reserving capacity.
## Source coverage
| Area | Scanned | Different blob |
|---|---:|---:|
| API, store software and QR handoff | 20 | 2 |
| Android | 2 | 0 |
| Camera, measurements and ML evaluation | 8 | 0 |
| Catalogue intake and chart review | 4 | 1 |
| Engineering workflow and project context | 13 | 8 |
| Measurement tests and Android tooling | 14 | 0 |
| Ranking, complementary pieces and data | 3 | 0 |
| Release and operations | 1 | 0 |
| UI, product and design | 12 | 1 |
| Virtual try-on and garment isolation | 9 | 0 |

## Register detail
| Repository | Existing use policy | README |
|---|---|---|
| adrianhajdin/ghost-ai | Historical | Matched |
| anchore/syft | Local build | Matched |
| android/camera-samples | Android reference | Matched |
| android/skills | Optional later | Matched |
| androidx/androidx | CameraX reference | Matched |
| aosp-mirror/platform_frameworks_base | Android reference | Matched |
| brechtsanders/winlibs_mingw | Local build tool | Matched |
| CMU-Perceptual-Computing-Lab/openpose | Study only | Matched |
| D4Vinci/Scrapling | Default tool | Review change |
| DavidBoja/SMPL-Anthropometry | Research | Matched |
| davidpagnon/Sports2D | Study only | Matched |
| DeusData/codebase-memory-mcp | Later | Review change |
| docling-project/docling | Fallback | Matched |
| dyad-sh/dyad | Optional | Matched |
| elayadesign/ai-design-skills | Reference | Matched |
| every-app/open-seo | Later | Matched |
| facebookresearch/pifuhd | Study only | Matched |
| facebookresearch/sam2 | Candidate | Matched |
| fashn-AI/fashn-human-parser | Production hold | Matched |
| fashn-AI/fashn-vton-1.5 | Production hold | Matched |
| fastapi/fastapi | In local backend | Review change |
| FlorindoDev/OutfitTransformer | Candidate | Matched |
| flutter/flutter | Installed framework | Matched |
| flutter/packages | Android video playback | Matched |
| flutter/samples | Flutter reference | Matched |
| frappe/erpnext | Reference | Matched |
| github/github-mcp-server | Connector reference | Review change |
| GokuMohandas/Made-With-ML | Available skill | Matched |
| google-ai-edge/mediapipe | First candidate | Matched |
| google-ai-edge/mediapipe-samples | Android reference | Matched |
| google-ar/arcore-android-sdk | Device experiment only | Matched |
| google/fonts | UI font source | Matched |
| Graphify-Labs/graphify | Alternative | Review change |
| HarryWang355/FIT-VTO | Research only | Matched |
| hex1n/cc-plugin-codex | Windows write unsupported | Review change |
| HypothesisWorks/hypothesis | Development tests | Matched |
| IDEA-Research/Grounded-SAM-2 | Escalation option | Matched |
| in-toto/attestation | Reference | Matched |
| IndoFashion/IndoFashion | Dataset lead | Matched |
| jpadilla/pyjwt | In local backend | Matched |
| jsvine/pdfplumber | First candidate | Matched |
| Kludex/uvicorn | In local backend | Matched |
| makehumancommunity/makehuman | Synthetic geometry | Matched |
| mattpocock/skills | Reference | Review change |
| microsoft/fluentui | Reference | Matched |
| microsoft/playwright | Local tests | Matched |
| morluto/rea | Special case | Review change |
| msitarzewski/agency-agents | Reference | Review change |
| mstorsjo/llvm-mingw | Local build tool | Matched |
| muelea/shapy | Production hold | Matched |
| multica-ai/andrej-karpathy-skills | Guidance | Matched |
| mvasil/fashion-compatibility | Baseline reference | Matched |
| nayuki/QR-Code-generator | Reference | Matched |
| nextlevelbuilder/ui-ux-pro-max-skill | Second opinion | Matched |
| nginx/nginx | Reference | Matched |
| NVlabs/SegFormer | Production hold | Matched |
| nWave-ai/nWave | Guidance only | Matched |
| obra/superpowers | Available plugin | Matched |
| open-mmlab/mmpose | Study only | Matched |
| openai/codex-plugin-cc | Reverse direction | Matched |
| opencv/opencv | Running locally | Matched |
| opencv/opencv_extra | Study only | Matched |
| oraios/serena | Backend lookup verified locally | Matched |
| pbakaus/impeccable | Default guide | Review change |
| pgbackrest/pgbackrest | Local staging | Matched |
| postgres/postgres | Reference | Matched |
| prometheus/alertmanager | Local staging | Matched |
| prometheus/prometheus | Reference | Matched |
| pyca/cryptography | In local backend | Matched |
| pydantic/pydantic | In local backend | Review change |
| Satya141/ai-trial-room | Study only | Matched |
| seamstars/ss-sizer-api-exp2 | Compare only | Matched |
| senihberkay/US-Army-ANSUR-II | Offline comparison | Matched |
| shadcn-ui/ui | Candidate | Matched |
| Shopify/polaris-react-archive | Historical | Matched |
| Shubhamsaboo/awesome-llm-apps | Later | Review change |
| supabase/auth | Provider contract reference | Matched |
| TaobaoTmall-AlgorithmProducts/wearact | Production hold | Matched |
| tauri-apps/binary-releases | Local desktop | Matched |
| tauri-apps/tauri | Local desktop | Matched |
| tesseract-ocr/tesseract | Fallback | Matched |
| TheUnknown550/MediaPipe-Jumping-Jack-Pi-friendly | Study only | Matched |
| wide-trace/open-higgsfield | Optional | Matched |
| xiaozai/Anthropometric-clothing-measurements-from-3D-body-scans | Access review | Matched |
| yisol/IDM-VTON | Production hold | Matched |
| zxing-js/browser | Optional | Matched |

## Frozen local surface
Changes require reviewing client compatibility before refreshing this snapshot.
```
GET /v1/catalogue
GET /v1/fittings/{fitting_id}/shortlist
GET /v1/me/shortlists
GET /v1/me/shortlists/{shortlist_id}
GET /v2/device/active-fitting
GET /v2/devices
GET /v2/fittings/{fitting_id}/shortlist
GET /v2/memberships
GET /v2/sessions/current
GET /v3/capabilities
POST /v1/claims
POST /v1/claims/complete
POST /v1/fittings
POST /v1/fittings/{fitting_id}/finish
POST /v1/fittings/{fitting_id}/recommendations
POST /v1/fittings/{fitting_id}/revise
POST /v1/returns
POST /v1/sales
POST /v1/shortlists/{shortlist_id}/handoff
POST /v1/stock/receipts
POST /v2/devices/challenge
POST /v2/devices/enrol
POST /v2/devices/renew
POST /v2/devices/renew/challenge
POST /v2/devices/{device_id}/owner-logout
POST /v2/devices/{device_id}/revoke
POST /v2/fittings
POST /v2/fittings/{fitting_id}/activity
POST /v2/fittings/{fitting_id}/camera-recommendations
POST /v2/fittings/{fitting_id}/display-choice
POST /v2/fittings/{fitting_id}/finish
POST /v2/fittings/{fitting_id}/recommendations
POST /v2/fittings/{fitting_id}/revise
POST /v2/sessions/end
POST /v2/sessions/select-store
```
