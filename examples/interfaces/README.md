# Two Different Interfaces, One Copy-Paste Prompt

MedFlow is **not** an EHR or clinic management system — it is an **embeddable clinical intelligence layer** that upgrades existing interfaces with **semantic clinical search**, **zero-fabrication polypharmacy reasoning**, **PDF char-offset provenance**, and **immutable audit trails**.

This directory contains two deliberately different host interfaces that talk live to the same MedFlow API after wiring via the copy-paste prompt in [`docs/AGENTIC_INTEGRATION.md`](../../docs/AGENTIC_INTEGRATION.md):

| Interface | Aesthetic & Workflow | Before MedFlow | After 1 Copy-Paste Prompt |
|---|---|---|---|
| [`pulserx-workbench.html`](pulserx-workbench.html) | Dark, high-density pharmacy dispensing console | Plain Rx keyword filter (`"bleeding risk"` → 0 matches) | Live semantic search (`POST /patients/{id}/search`), PDF p.2 verbatim span highlights, DDInter card, audited confirm |
| [`carebrief-triage.html`](carebrief-triage.html) | Light, editorial telehealth pre-visit triage portal | Plain visit notes (`"anticholinergic falls"` → 0 matches) | Live semantic search (`Amitriptyline` + `AGS Beers 2023` + `ACB Score 3`), honest data-gap banner, verified citations |
| [`split-showcase.html`](split-showcase.html) | Side-by-side split view | — | Both interfaces running concurrently over one MedFlow engine with a live `GET /audit` event ticker |

## Try it live in 10 seconds

```bash
# 1. Start MedFlow backend (zero Docker, SQLite)
DEV_TOKEN=medflow-demo-token .venv/bin/uvicorn backend.app.main:app --port 8000

# 2. Serve the two interfaces on localhost:3000 (allowed by CORS by default)
python3 -m http.server 3000 --directory examples/interfaces
```

Then open:
- `http://localhost:3000/pulserx-workbench.html`
- `http://localhost:3000/carebrief-triage.html`
- `http://localhost:3000/split-showcase.html`

Toggle **Before MedFlow** ↔ **+ MedFlow Injected** in the top bar to compare plain keyword filtering against live semantic search and verified provenance.
