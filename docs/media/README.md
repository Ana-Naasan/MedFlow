# MedFlow Media Assets

Visual assets and live demonstration video embedded in the repository README and integration docs:

| File | Description |
|---|---|
| [`n3-medflow-banner.gif`](n3-medflow-banner.gif) | Animated hero preview showing the copy-paste prompt → agentic DI flow upgrading two completely different interfaces (dark PulseRx pharmacy console + light CareBrief telehealth portal) with live semantic clinical search and PDF char-offset provenance. |
| [`n3-medflow-banner.svg`](n3-medflow-banner.svg) | Static vector hero banner. |
| [`demo.mp4`](demo.mp4) | Fast-paced 1280×720 H.264 walkthrough recorded live against the MedFlow FastAPI engine: copy-paste prompt → DI wiring → PulseRx dark console (`"bleeding risk"` semantic search + PDF Page 2 verbatim span + audited confirm) → CareBrief light portal (`"anticholinergic falls"` + AGS Beers 2023 + honest data gaps) → side-by-side finale with live `GET /audit` ticker. |
| [`demo-poster.jpg`](demo-poster.jpg) | High-resolution poster frame from the live side-by-side multi-interface finale. |
| [`architecture-di.svg`](architecture-di.svg) | Two-way Agentic Dependency Injection architecture diagram (`MEDFLOW_PROVIDER_MODULES` / `create_app(providers=...)` inbound + typed OpenAPI `ClinicalIntelligencePort` outbound). |

All patient records shown in the demo video and screenshots are **synthetic data only** (`DEMO-001` and `sample_clinical.pdf`).
