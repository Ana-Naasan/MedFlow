# MedFlow Media Assets

This directory holds the visual assets and live demonstration video embedded in the repository README and architecture docs:

| File | Description |
|---|---|
| [`n3-medflow-banner.gif`](n3-medflow-banner.gif) | Animated hero preview cycling through MedFlow's live clinician UI, PDF char-offset provenance highlight, knowledge evidence cards, health/connector probes, and agentic DI flow. |
| [`n3-medflow-banner.svg`](n3-medflow-banner.svg) | Static vector hero banner in MedFlow's warm editorial clinical palette (`#f6f4ee` paper, `#2c2b27` ink, `#357688` slate-teal). |
| [`demo.mp4`](demo.mp4) | End-to-end 1280×720 H.264 walkthrough recorded against the live MedFlow FastAPI backend and Next.js clinician UI (multi-source PDF intake, verified `DecisionPacket`, PDF span highlight drawer, external knowledge card resolution, clinician acknowledgment, live connector health, and immutable audit log). |
| [`demo-poster.jpg`](demo-poster.jpg) | High-resolution poster frame from the Decision Packet + PDF provenance highlight view. |
| [`architecture-di.svg`](architecture-di.svg) | Two-way Agentic Dependency Injection architecture diagram (`MEDFLOW_PROVIDER_MODULES` / `create_app(providers=...)` inbound + typed OpenAPI `ClinicalDecisionSupportPort` outbound). |

All patient records shown in the demo video and screenshots are **synthetic data only** (`DEMO-001` and `sample_clinical.pdf`).
